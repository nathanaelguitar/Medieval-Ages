#!/usr/bin/env python3
"""Bake real Western-Europe geodata into the lightweight bundled overworld map.

Inputs  (art/source/world, not committed):
    ne/<layer>/*.shp   Natural Earth 10m (public domain)
    dem/*.tif          Copernicus GLO-90 1-degree tiles (free, attribution required)
Outputs (art/source/world_out, committed, a few hundred KB): see docs/OPEN_WORLD_DATA.md

Deterministic: fixed seed, sorted globs, fixed zlib level, sorted JSON keys, no timestamps.
Needs: numpy scipy pyshp shapely rasterio (venv ~/world_venv on the Spark).
"""
import argparse, base64, glob, hashlib, heapq, json, math, os, re, sys, unicodedata, zlib

import numpy as np
import shapefile
import shapely
from affine import Affine
from rasterio import features, open as rio_open
from scipy import ndimage as ndi
from shapely.geometry import LineString, shape as shp_shape

SEED = 1415  # Agincourt
FORMAT_VERSION = 1
BAKE_REVISION = 2  # 1: Western Europe 615x687; 2: extended east to 756x687, no void, east frontier

# ----------------------------------------------------------------------------- projection
R_EARTH = 6371.0088  # km, spherical
LCC = dict(lat0=48.0, lon0=3.0, lat1=42.0, lat2=56.0)
# Playable window for settlements (lon/lat). The east edge is the grid itself (see GRID below).
LON_MIN, LON_MAX, LAT_MIN, LAT_MAX = -11.0, 40.0, 36.0, 60.0
# Everything inside this lon/lat box is read from Natural Earth / the DEM; it contains the whole grid rectangle,
# so no cell is ever void (the old bake cut the data at lon 16 E and left a diagonal void wedge).
DATA_BOX = (-25.0, 30.0, 40.0, 66.0)  # lon min, lat min, lon max, lat max
# Fixed grid rectangle (Lambert km). The north-west corner is unchanged since the first bake, so every earlier cell
# coordinate stays valid; the grid only grew to the east (615 -> 756 columns, lon ~25-33 E at the edge).
GRID = dict(x0=-1276.0, ytop=1408.0, W=756, H=687)
OLD_W = 615  # width of the first bake (the random fields below keep their old draws for x < OLD_W)
# East frontier: land fades into impassable wilderness over this many cells; the other edges get a thin rim.
FRONTIER_EAST = 36
FRONTIER_RIM = 10
FRONTIER_WALL_E = 10      # fully blocked band at the east edge (cells)
FRONTIER_WALL_RIM = 3     # fully blocked band at the north/south/west edges
NODE_MARGIN = 36          # no settlements closer than this to the east edge


class Lcc:
    def __init__(self, lat0, lon0, lat1, lat2, R=R_EARTH):
        r = math.radians
        self.R, self.lon0 = R, r(lon0)
        p1, p2 = r(lat1), r(lat2)
        t = lambda p: math.tan(math.pi / 4 + p / 2)
        self.n = math.log(math.cos(p1) / math.cos(p2)) / math.log(t(p2) / t(p1))
        self.F = math.cos(p1) * t(p1) ** self.n / self.n
        self.rho0 = R * self.F / t(r(lat0)) ** self.n

    def fwd(self, lon, lat):
        lon = np.asarray(lon, dtype=np.float64)
        lat = np.asarray(lat, dtype=np.float64)
        rho = self.R * self.F / np.tan(np.pi / 4 + np.radians(lat) / 2) ** self.n
        th = self.n * (np.radians(lon) - self.lon0)
        return rho * np.sin(th), self.rho0 - rho * np.cos(th)

    def inv(self, x, y):
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        dy = self.rho0 - y
        rho = np.hypot(x, dy)
        th = np.arctan2(x, dy)
        lat = 2 * np.arctan((self.R * self.F / rho) ** (1 / self.n)) - np.pi / 2
        return np.degrees(self.lon0 + th / self.n), np.degrees(lat)


# ----------------------------------------------------------------------------- classes
SEA, COAST, LAKE, PLAINS, FOREST, HILLS, MOUNTAIN, SNOW, VOID = 0, 1, 2, 3, 4, 5, 6, 7, 255
CLASS_TABLE = [
    dict(id=0, name="sea", note="open sea, ships only"),
    dict(id=1, name="coast", note="shallows within 2 cells of land, ships only"),
    dict(id=2, name="lake", note="impassable to land units and to ships"),
    dict(id=3, name="plains", note="open farmland, fast"),
    dict(id=4, name="forest", note="forest-prone lowland, slow, cover"),
    dict(id=5, name="hills", note="rolling hills, slower"),
    dict(id=6, name="mountains", note="walkable, slowest"),
    dict(id=7, name="snow", note="high mountains, impassable except carved passes"),
    dict(id=255, name="void", note="outside the data rectangle (fog)"),
]
NAV_WALK, NAV_SAIL, NAV_PASS, NAV_COASTAL = 1, 2, 4, 8
RIV_ANY, RIV_MAJOR, RIV_MOUTH = 1, 2, 4

# ----------------------------------------------------------------------------- kingdoms
REGIONS = [
    (0, "None", "-", "#00000000"),
    (1, "England", "ENG", "#b3262e"),
    (2, "Wales", "WAL", "#2f8f4e"),
    (3, "Scotland", "SCO", "#2457a6"),
    (4, "Ireland", "IRE", "#3aa57a"),
    (5, "France", "FRA", "#2b4fa8"),
    (6, "Normandy", "NOR", "#c9902a"),
    (7, "Brittany", "BRE", "#444444"),
    (8, "Aquitaine", "AQU", "#d0a02c"),
    (9, "Burgundy", "BUR", "#7b3a8c"),
    (10, "Burgundian Low Countries", "LOW", "#a35a2a"),
    (11, "Languedoc and Provence", "LAN", "#c25a3a"),
    (12, "Castile", "CAS", "#a8322a"),
    (13, "Aragon", "ARA", "#d6a21e"),
    (14, "Navarre", "NAV", "#8c2438"),
    (15, "Portugal", "POR", "#1f7a4a"),
    (16, "Holy Roman Empire", "HRE", "#6b6b6b"),
    (17, "Italian States", "ITA", "#4a8f8f"),
    (18, "Other Lands", "OTH", "#8a8a7a"),
    (19, "Savoy", "SAV", "#b0443f"),
    (20, "Bohemia", "BOH", "#8e5aa8"),
    (21, "Poland", "POL", "#c8323c"),
    (22, "Hungary", "HUN", "#3f8a4f"),
    (23, "Teutonic Order and Livonia", "TEU", "#5b5b5b"),
    (24, "Lithuania and the Eastern Lands", "LIT", "#6d8f3a"),
    (25, "Balkans", "BAL", "#b9772e"),
    (26, "Scandinavia", "SCA", "#3a78b5"),
]
ADM0_KING = {
    "GBR": 1, "IRL": 4, "FRA": 5, "ESP": 12, "PRT": 15, "DEU": 16, "AUT": 16, "CHE": 16, "LIE": 16,
    "ITA": 17, "SMR": 17, "VAT": 17, "MLT": 17, "BEL": 10, "NLD": 10, "LUX": 10, "AND": 13, "MCO": 11,
    "JEY": 6, "GGY": 6, "IMN": 1, "GIB": 12, "SGS": 0,
    # east extension (stylized c. 1415, from modern borders)
    "CZE": 20, "POL": 21, "HUN": 22, "SVK": 22, "HRV": 22, "EST": 23, "LVA": 23, "LTU": 24, "BLR": 24, "UKR": 24,
    "RUS": 24, "MDA": 24, "SRB": 25, "BIH": 25, "MNE": 25, "ALB": 25, "MKD": 25, "BGR": 25, "GRC": 25, "ROU": 25,
    "KOS": 25, "SVN": 16, "DNK": 26, "SWE": 26, "NOR": 26, "FIN": 26,
}
FR_NORMANDY = {"Normandie"}
FR_BRITTANY_DEPT = {"Loire-Atlantique"}
FR_AQUITAINE_REG = {"Nouvelle-Aquitaine"}
FR_AQUITAINE_DEPT = {"Gers", "Hautes-Pyrenees", "Vendee"}
FR_ARAGON_DEPT = {"Pyrenees-Orientales"}
FR_SAVOY_DEPT = {"Savoie", "Haute-Savoie"}
FR_HRE_DEPT = {"Bas-Rhin", "Haute-Rhin", "Moselle", "Meurthe-et-Moselle", "Meuse", "Vosges"}
FR_SOUTH_REG = {"Occitanie", "Provence-Alpes-Cote-d'Azur"}
IT_SAVOY_REG = {"Piemonte", "Valle d'Aosta"}
ES_ARAGON = {"Aragon", "Cataluna", "Valenciana", "Islas Baleares"}


def ascii_fold(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")


def admin1_kingdom(rec, used):
    iso = rec["adm0_a3"]
    name = ascii_fold(rec["name"] or "")
    region = ascii_fold(rec["region"] or "")
    if iso == "GBR":
        gu = rec["geonunit"]
        return {"England": 1, "Wales": 2, "Scotland": 3, "Northern Ireland": 4}.get(gu, 1)
    if iso == "FRA":
        if rec["geonunit"] != "France":
            return 0  # overseas departments
        if region in FR_NORMANDY:
            return 6
        if name in FR_BRITTANY_DEPT or region == "Bretagne":
            used.add(name); return 7
        if name in FR_ARAGON_DEPT:
            used.add(name); return 13
        if name in FR_SAVOY_DEPT:
            used.add(name); return 19
        if name in FR_HRE_DEPT:
            used.add(name); return 16
        if name in FR_AQUITAINE_DEPT or region in FR_AQUITAINE_REG:
            used.add(name); return 8
        if region in {"Bourgogne-Franche-Comte"}:
            return 9
        if region in FR_SOUTH_REG:
            return 11
        if region == "Corse":
            return 17
        return 5
    if iso == "ESP":
        if region in ES_ARAGON:
            return 13
        if region == "Foral de Navarra":
            return 14
        if region in ("Ceuta", "Melilla"):
            return 18
        if region == "Canary Is.":
            return 0
        return 12
    if iso == "ITA":
        return 19 if region in IT_SAVOY_REG else 17
    if iso == "PRT":
        return 15 if rec["geonunit"] in ("Portugal", "") else 0
    return ADM0_KING.get(iso, 18)


PREFIX_BY_KING = {1: "en", 2: "wl", 3: "sc", 4: "ni"}
PREFIX_A3 = {"FRA": "fr", "ESP": "es", "PRT": "pt", "DEU": "de", "ITA": "it", "IRL": "ie", "BEL": "be", "NLD": "nl",
             "LUX": "lu", "CHE": "ch", "AUT": "at", "CZE": "cz", "DNK": "dk", "POL": "pl", "AND": "ad", "MCO": "mc",
             "GBR": "en", "JEY": "je", "GGY": "gg", "IMN": "im", "DZA": "dz", "TUN": "tn", "MAR": "ma", "SVN": "si",
             "SVK": "sk", "HUN": "hu", "HRV": "hr", "LIE": "li", "SWE": "se", "NOR": "no", "SGP": "xx",
             "BLR": "by", "LTU": "lt", "LVA": "lv", "EST": "ee", "UKR": "ua", "ROU": "ro", "SRB": "rs", "BIH": "ba",
             "MNE": "me", "ALB": "al", "MKD": "mk", "BGR": "bg", "GRC": "gr", "MDA": "md", "RUS": "ru", "FIN": "fi"}

# ----------------------------------------------------------------------------- hand-authored data
# Mountain passes kept open through the SNOW class. Each is a polyline of (lat, lon) from one valley to the other.
PASSES = {
    "Roncesvalles": [(43.163, -1.237), (43.009, -1.319), (42.8125, -1.6458)],
    "Somport": [(43.19, -0.61), (42.789, -0.528), (42.57, -0.55)],
    "Perthus": [(42.70, 2.90), (42.40, 2.87), (42.27, 2.96)],
    "Bielsa-Aragnouet": [(42.84, 0.12), (42.70, 0.17), (42.60, 0.20)],
    "Port-de-Venasque-Aran": [(42.90, 0.55), (42.70, 0.80), (42.60, 0.90)],
    "Puymorens": [(42.64, 1.85), (42.55, 1.82), (42.40, 1.80)],
    "Brenner": [(47.26, 11.39), (47.0, 11.507), (46.50, 11.35)],
    "Reschen": [(47.00, 10.45), (46.83, 10.51), (46.65, 10.70)],
    "Mont Cenis": [(45.27, 6.35), (45.25, 6.90), (45.14, 7.05)],
    "Montgenevre": [(44.90, 6.64), (44.934, 6.724), (45.14, 7.05)],
    "Great St Bernard": [(46.10, 7.07), (45.869, 7.171), (45.737, 7.32)],
    "Little St Bernard": [(45.62, 6.77), (45.68, 6.88), (45.737, 7.32)],
    "Simplon": [(46.32, 7.99), (46.25, 8.03), (46.116, 8.29)],
    "St Gotthard": [(46.88, 8.64), (46.56, 8.57), (46.19, 9.02)],
    "Splugen": [(46.85, 9.53), (46.50, 9.33), (46.32, 9.40)],
    "Col de Tende": [(44.30, 7.60), (44.148, 7.56), (44.08, 7.55)],
    "Arlberg": [(47.13, 9.95), (47.13, 10.20), (47.10, 10.60)],
    "Tauern": [(47.28, 13.25), (47.16, 13.17), (46.98, 13.20)],
    "Somosierra": [(41.30, -3.60), (41.15, -3.58), (41.00, -3.62)],
}

# Curated settlements (medieval importance, Hundred Years' War flavour) that Natural Earth lacks or
# mislabels. (name, lat, lon, tier, kind). Coordinates are approximate (a few km), good for a 4 km map.
CURATED = [
    ("London", 51.5074, -0.1278, 1), ("York", 53.9600, -1.0873, 2), ("Winchester", 51.0632, -1.3081, 3),
    ("Canterbury", 51.2802, 1.0789, 3), ("Dover", 51.1279, 1.3134, 3), ("Southampton", 50.9097, -1.4044, 3),
    ("Portsmouth", 50.8198, -1.0880, 3), ("Plymouth", 50.3755, -4.1427, 3), ("Bristol", 51.4545, -2.5879, 2),
    ("Gloucester", 51.8642, -2.2382, 3), ("Oxford", 51.7520, -1.2577, 3), ("Cambridge", 52.2053, 0.1218, 3),
    ("Norwich", 52.6309, 1.2974, 3), ("Lincoln", 53.2307, -0.5406, 3), ("Exeter", 50.7184, -3.5339, 3),
    ("Salisbury", 51.0688, -1.7945, 3), ("Carlisle", 54.8925, -2.9329, 3), ("Durham", 54.7761, -1.5733, 3),
    ("Chester", 53.1905, -2.8908, 3), ("Hastings", 50.8543, 0.5735, 4), ("Rochester", 51.3880, 0.5043, 4),
    ("Colchester", 51.8959, 0.8919, 4), ("Ipswich", 52.0567, 1.1482, 4), ("Hull", 53.7457, -0.3367, 3),
    ("Shrewsbury", 52.7073, -2.7553, 4), ("Worcester", 52.1920, -2.2200, 4), ("Hereford", 52.0565, -2.7160, 4),
    ("Bath", 51.3811, -2.3590, 4), ("Lancaster", 54.0466, -2.8007, 4), ("Newcastle upon Tyne", 54.9784, -1.6174, 3),
    ("Leicester", 52.6369, -1.1398, 3), ("Nottingham", 52.9548, -1.1581, 3), ("Coventry", 52.4068, -1.5197, 3),
    ("Edinburgh", 55.9533, -3.1883, 2), ("Stirling", 56.1165, -3.9369, 4), ("Perth", 56.3950, -3.4308, 4),
    ("Berwick", 55.7706, -2.0069, 4), ("Glasgow", 55.8642, -4.2518, 3), ("Aberdeen", 57.1497, -2.0943, 3),
    ("Inverness", 57.4778, -4.2247, 4),
    ("Cardiff", 51.4816, -3.1791, 4), ("Caernarfon", 53.1393, -4.2765, 4), ("Pembroke", 51.6760, -4.9140, 4),
    ("Harlech", 52.8600, -4.1090, 4),
    ("Paris", 48.8566, 2.3522, 1), ("Rouen", 49.4432, 1.0993, 2), ("Caen", 49.1829, -0.3707, 3),
    ("Bayeux", 49.2764, -0.7024, 4), ("Cherbourg", 49.6337, -1.6221, 4), ("Harfleur", 49.5072, 0.1989, 3),
    ("Dieppe", 49.9229, 1.0770, 4), ("Abbeville", 50.1058, 1.8350, 4), ("Crecy-en-Ponthieu", 50.2528, 1.8806, 4),
    ("Azincourt", 50.4600, 2.1347, 4), ("Calais", 50.9513, 1.8587, 3), ("Boulogne-sur-Mer", 50.7264, 1.6147, 4),
    ("Amiens", 49.8941, 2.2958, 3), ("Arras", 50.2910, 2.7775, 3), ("Reims", 49.2583, 4.0317, 3),
    ("Troyes", 48.2973, 4.0744, 3), ("Orleans", 47.9029, 1.9093, 2), ("Tours", 47.3941, 0.6848, 3),
    ("Poitiers", 46.5802, 0.3404, 3), ("Bordeaux", 44.8378, -0.5792, 2), ("Bayonne", 43.4929, -1.4748, 3),
    ("Castillon", 44.8514, -0.0378, 4), ("Bergerac", 44.8506, 0.4829, 4), ("Perigueux", 45.1840, 0.7214, 4),
    ("Limoges", 45.8336, 1.2611, 3), ("Angers", 47.4784, -0.5632, 3), ("Rennes", 48.1173, -1.6778, 3),
    ("Saint-Malo", 48.6493, -2.0257, 4), ("Brest", 48.3904, -4.4861, 4), ("Vannes", 47.6559, -2.7603, 4),
    ("Le Mans", 48.0061, 0.1996, 3), ("Chartres", 48.4469, 1.4892, 4), ("Beauvais", 49.4295, 2.0807, 4),
    ("Compiegne", 49.4178, 2.8261, 4), ("Soissons", 49.3817, 3.3236, 4), ("Dijon", 47.3220, 5.0415, 3),
    ("Avignon", 43.9493, 4.8055, 3), ("Narbonne", 43.1843, 3.0033, 4), ("Carcassonne", 43.2130, 2.3491, 4),
    ("Bourges", 47.0810, 2.3988, 4), ("Sens", 48.1972, 3.2830, 4), ("Metz", 49.1193, 6.1757, 3),
    ("Verdun", 49.1599, 5.3875, 4), ("Chinon", 47.1672, 0.2400, 4), ("Formigny", 49.3358, -0.8939, 4),
    ("Mont-Saint-Michel", 48.6361, -1.5115, 4), ("La Rochelle", 46.1591, -1.1520, 3), ("Agen", 44.2000, 0.6167, 4),
    ("Domremy", 48.4408, 5.6667, 4), ("Calais-Pale", 50.9100, 1.8000, 9),
    ("Bruges", 51.2093, 3.2247, 3), ("Ghent", 51.0543, 3.7174, 3), ("Ypres", 50.8503, 2.8860, 4),
    ("Pamplona", 42.8125, -1.6458, 3), ("Burgos", 42.3439, -3.6970, 3), ("Toledo", 39.8628, -4.0273, 3),
    ("Santiago de Compostela", 42.8805, -8.5457, 3), ("Leon", 42.5987, -5.5671, 4), ("Salamanca", 40.9701, -5.6635, 3),
    ("Granada", 37.1773, -3.5986, 3), ("Cordoba", 37.8882, -4.7794, 3), ("Coimbra", 40.2033, -8.4103, 3),
    ("Valladolid", 41.6523, -4.7245, 3), ("Aachen", 50.7753, 6.0839, 3), ("Trier", 49.7499, 6.6371, 4),
    ("Mainz", 49.9929, 8.2473, 3), ("Augsburg", 48.3705, 10.8978, 3), ("Regensburg", 49.0134, 12.1016, 3),
    ("Innsbruck", 47.2692, 11.4041, 4), ("Aosta", 45.7370, 7.3200, 4), ("Susa", 45.1360, 7.0500, 4),
]
CURATED = [c for c in CURATED if c[3] != 9]  # drop placeholder

# East extension (lon >= 16 E, plus a few eastern places the first bake lacked): medieval towns and sites of Poland,
# Bohemia, Hungary, the Adriatic, the Baltic and Sweden. (name, lat, lon, tier, id prefix). Names are English forms.
EAST_CURATED = [
    ("Warsaw", 52.2297, 21.0122, 1, "pl"), ("Krakow", 50.0647, 19.9450, 2, "pl"), ("Gdansk", 54.3520, 18.6466, 3, "pl"),
    ("Poznan", 52.4064, 16.9252, 3, "pl"), ("Wroclaw", 51.1079, 17.0385, 3, "pl"), ("Torun", 53.0138, 18.5984, 4, "pl"),
    ("Gniezno", 52.5348, 17.5826, 4, "pl"), ("Lublin", 51.2465, 22.5684, 3, "pl"), ("Malbork", 54.0356, 19.0283, 4, "pl"),
    ("Grunwald", 53.4833, 20.1167, 4, "pl"), ("Plock", 52.5463, 19.7065, 4, "pl"), ("Sandomierz", 50.6826, 21.7489, 4, "pl"),
    ("Elblag", 54.1522, 19.4088, 4, "pl"), ("Konigsberg", 54.7104, 20.4522, 3, "ru"), ("Lviv", 49.8397, 24.0297, 3, "ua"),
    ("Kutna Hora", 49.9484, 15.2681, 4, "cz"), ("Brno", 49.1951, 16.6068, 3, "cz"), ("Olomouc", 49.5938, 17.2509, 4, "cz"),
    ("Vienna", 48.2082, 16.3738, 2, "at"), ("Bratislava", 48.1486, 17.1077, 3, "sk"), ("Kosice", 48.7164, 21.2611, 4, "sk"),
    ("Budapest", 47.4979, 19.0402, 2, "hu"), ("Esztergom", 47.7928, 18.7406, 4, "hu"), ("Szekesfehervar", 47.1860, 18.4221, 4, "hu"),
    ("Pecs", 46.0727, 18.2323, 4, "hu"), ("Debrecen", 47.5316, 21.6273, 3, "hu"), ("Szeged", 46.2530, 20.1414, 4, "hu"),
    ("Mohacs", 45.9930, 18.6828, 4, "hu"), ("Gyor", 47.6875, 17.6504, 4, "hu"),
    ("Split", 43.5081, 16.4402, 4, "hr"), ("Dubrovnik", 42.6507, 18.0944, 4, "hr"), ("Kotor", 42.4247, 18.7712, 4, "me"),
    ("Belgrade", 44.7866, 20.4489, 2, "rs"), ("Novi Sad", 45.2671, 19.8335, 4, "rs"), ("Sarajevo", 43.8563, 18.4131, 4, "ba"),
    ("Durres", 41.3231, 19.4414, 4, "al"), ("Shkoder", 42.0683, 19.5126, 4, "al"),
    ("Bari", 41.1171, 16.8719, 3, "it"), ("Brindisi", 40.6327, 17.9418, 4, "it"), ("Taranto", 40.4644, 17.2470, 4, "it"),
    ("Lecce", 40.3515, 18.1750, 4, "it"), ("Otranto", 40.1476, 18.4903, 4, "it"),
    ("Riga", 56.9496, 24.1052, 3, "lv"),
    ("Vilnius", 54.6872, 25.2797, 3, "lt"), ("Kaunas", 54.8985, 23.9036, 4, "lt"), ("Klaipeda", 55.7033, 21.1443, 4, "lt"),
    ("Trakai", 54.6378, 24.9343, 4, "lt"),
    ("Stockholm", 59.3293, 18.0686, 2, "se"), ("Visby", 57.6348, 18.2948, 4, "se"), ("Kalmar", 56.6634, 16.3568, 4, "se"),
    ("Uppsala", 59.8586, 17.6389, 3, "se"),
]

# Named forests / open plains used to bias the forest-prone class: (lat, lon, radius km, bias)
FOREST_BIAS = [
    (49.9, 5.3, 60, 1.6), (48.1, 8.2, 50, 1.6), (44.2, -1.0, 70, 1.4), (53.2, -1.1, 25, 1.4),
    (50.88, -1.6, 18, 1.4), (51.05, 0.3, 45, 1.2), (51.8, -2.55, 15, 1.4), (48.4, 2.65, 18, 1.4),
    (48.0, 2.2, 30, 1.2), (49.3, 5.0, 25, 1.4), (49.35, 2.9, 20, 1.4), (47.5, 2.0, 40, 1.2),
    (48.0, -2.2, 25, 1.4), (49.0, 13.2, 50, 1.4), (49.9, 9.3, 40, 1.4), (52.1, 8.7, 35, 1.2),
    (52.3, -1.7, 25, 1.2), (51.7, -0.8, 25, 1.2), (51.65, 0.05, 12, 1.4), (51.4, -1.7, 12, 1.2),
    (55.1, -4.3, 40, 1.0), (57.2, -4.3, 40, 0.8), (50.2, 11.5, 50, 1.2), (51.9, 10.5, 40, 1.0),
    # open ground
    (48.3, 1.8, 50, -1.4), (49.0, 4.2, 50, -1.0), (50.5, 2.8, 60, -1.0), (52.6, 0.2, 50, -1.0),
    (45.2, 9.5, 100, -1.2), (39.5, -3.5, 150, -1.6), (41.8, -4.5, 120, -1.4), (41.6, -0.9, 100, -1.6),
    (37.6, -5.0, 150, -1.6), (48.9, 2.4, 40, -1.0), (52.0, -1.5, 50, -0.6),
]

BIG_RIVERS = {"seine", "loire", "garonne", "rhone", "rhin", "rhein", "rhine", "thames", "severn", "tajo", "tejo",
              "ebro", "elbe", "donau", "maas", "mosel", "duero", "guadalquivir", "main", "weser", "po", "dordogne",
              "saone", "sane", "marne", "schelde", "trent", "guadiana", "inn", "oder", "adour", "charente", "vilaine",
              "somme", "great ouse", "tay", "tweed", "shannon", "neckar", "aare", "durance", "lot", "tarn", "allier",
              "cher", "vienne", "creuse", "oise", "yonne", "aube", "eure", "mayenne", "sarthe", "waal", "lek",
              "ijssel", "nederrijn", "tagus", "douro", "minho", "mondego", "jucar", "segura", "adige", "tevere"}
BIG_RIVER_RANK = 8
SPACING_KM = 45.0       # minimum distance between non-curated settlements (~28 km 'radius')
SPACING_BIG_KM = 12.0   # for cities >= 1M
# towns whose medieval harbour the 4 km grid cannot resolve: allowed a dock up to 8 cells (32 km) away
PORT_HINT = {"London", "Southampton", "Portsmouth", "Plymouth", "Hull", "Bristol", "Rouen", "Bordeaux", "Lisbon",
             "Nantes", "Boulogne-sur-Mer", "Dieppe", "Harfleur", "Caen", "Ipswich", "Newcastle upon Tyne", "Santander",
             "Sevilla", "Seville", "Gloucester", "Chester", "Lancaster", "Berwick", "Aberdeen", "Glasgow", "Norwich",
             "Cardiff", "Stockholm", "Konigsberg", "Antwerpen", "Rotterdam", "Hamburg", "Bremen", "Bruges", "Ghent", "Lubeck"}


# ----------------------------------------------------------------------------- helpers
def nearest_idx(mask):
    """(rows, cols) index arrays of the nearest True cell for every cell."""
    ind = ndi.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return ind[0], ind[1]


def slug(s):
    s = ascii_fold(s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "x"


def zbytes(b):
    return zlib.compress(bytes(b), 9)


def read_shp(src, layer):
    path = os.path.join(src, "ne", "ne_10m_" + layer, "ne_10m_" + layer + ".shp")
    return shapefile.Reader(path, encoding="utf-8")


def bbox_hits(b, pad=0.5):
    return b[2] > DATA_BOX[0] - pad and b[0] < DATA_BOX[2] + pad and b[3] > DATA_BOX[1] - pad and b[1] < DATA_BOX[3] + pad


def project_geom(g, proj):
    return shapely.transform(g, lambda a: np.column_stack(proj.fwd(a[:, 0], a[:, 1])))


def clip_project(geom, proj, seg=0.05, pad=1.0):
    g = shapely.clip_by_rect(geom, DATA_BOX[0] - pad, DATA_BOX[1] - pad, DATA_BOX[2] + pad, DATA_BOX[3] + pad)
    if g.is_empty:
        return None
    g = shapely.segmentize(g, seg)
    g = project_geom(g, proj)
    # keep only what touches the grid (plus a margin): the lon/lat clip box is larger than the grid rectangle
    x1, ymin = GRID["x0"] + GRID["W"] * 4.0, GRID["ytop"] - GRID["H"] * 4.0
    g = shapely.clip_by_rect(g, GRID["x0"] - 8, ymin - 8, x1 + 8, GRID["ytop"] + 8)
    return None if g.is_empty else g


class Grid:
    def __init__(self, proj, cs):
        self.proj, self.cs = proj, cs
        self.x0, self.ytop = GRID["x0"], GRID["ytop"]
        self.W, self.H = GRID["W"], GRID["H"]
        ii, jj = np.meshgrid(np.arange(self.W), np.arange(self.H))
        self.cx = self.x0 + (ii + 0.5) * cs
        self.cy = self.ytop - (jj + 0.5) * cs
        self.lon, self.lat = proj.inv(self.cx, self.cy)
        self.void = np.zeros((self.H, self.W), bool)   # kept for the pipeline; the grid is a clean rectangle of real data
        self.outrect = np.zeros((self.H, self.W), bool)

    def cell_of(self, lon, lat):
        x, y = self.proj.fwd(lon, lat)
        return (x - self.x0) / self.cs, (self.ytop - y) / self.cs  # float cell coords (cell centre = i+0.5)

    def raster(self, shapes, S=1, dtype="uint8", all_touched=False, fill=0):
        shapes = list(shapes)
        if not shapes:
            return np.full((self.H * S, self.W * S), fill, dtype=dtype)
        tr = Affine(self.cs / S, 0, self.x0, 0, -self.cs / S, self.ytop)
        return features.rasterize(shapes, out_shape=(self.H * S, self.W * S), transform=tr, fill=fill,
                                  dtype=dtype, all_touched=all_touched)

    def frac(self, shapes, S=4):
        a = self.raster(shapes, S).astype(np.float32)
        return a.reshape(self.H, S, self.W, S).mean(axis=(1, 3))


# ----------------------------------------------------------------------------- DEM
def tile_ll(path):
    m = re.search(r"_([NS])(\d+)_00_([EW])(\d+)_00_DEM", os.path.basename(path))
    lat = int(m.group(2)) * (1 if m.group(1) == "N" else -1)
    lon = int(m.group(4)) * (1 if m.group(3) == "E" else -1)
    return lat, lon


def dem_stats(src, grid):
    """Aggregate every DEM tile into per-cell mean/max/min elevation (metres) and a sample count."""
    H, W = grid.H, grid.W
    ssum = np.zeros(H * W); cnt = np.zeros(H * W)
    smax = np.full(H * W, -1e9, dtype=np.float32); smin = np.full(H * W, 1e9, dtype=np.float32)
    files = sorted(glob.glob(os.path.join(src, "dem", "Copernicus_DSM_COG_30_*_DEM.tif")))
    # east/north/south extension tiles live in their own directory (same product, fetched later); same tile name never twice
    seen = {os.path.basename(f) for f in files}
    files += [f for f in sorted(glob.glob(os.path.join(src, "dem_east", "Copernicus_DSM_COG_30_*_DEM.tif"))) if os.path.basename(f) not in seen]
    have = set()
    for f in files:
        have.add(tile_ll(f))
        with rio_open(f) as r:
            a = np.nan_to_num(r.read(1).astype(np.float32), nan=0.0)
            tf = r.transform
        a = np.clip(a, 0, None)
        R_, C_ = a.shape
        latc = tf.f + tf.e * R_ / 2
        bc = max(1, int(round(8 * C_ / (R_ * max(0.2, math.cos(math.radians(latc)))))))
        nr, nc = R_ // 8, max(1, C_ // bc)
        re_ = np.linspace(0, R_, nr + 1).astype(int); ce_ = np.linspace(0, C_, nc + 1).astype(int)
        sm = np.add.reduceat(np.add.reduceat(a, re_[:-1], axis=0), ce_[:-1], axis=1)
        sz = np.outer(np.diff(re_), np.diff(ce_)).astype(np.float32)
        mean = sm / sz
        mx = np.maximum.reduceat(np.maximum.reduceat(a, re_[:-1], axis=0), ce_[:-1], axis=1)
        mn = np.minimum.reduceat(np.minimum.reduceat(a, re_[:-1], axis=0), ce_[:-1], axis=1)
        rc = (re_[:-1] + re_[1:]) / 2.0; cc = (ce_[:-1] + ce_[1:]) / 2.0
        lat = tf.f + tf.e * rc; lon = tf.c + tf.a * cc
        LL, LA = np.meshgrid(lon, lat)
        gx, gy = grid.cell_of(LL, LA)
        ci = np.floor(gx).astype(np.int64); cj = np.floor(gy).astype(np.int64)
        ok = (ci >= 0) & (ci < W) & (cj >= 0) & (cj < H)
        idx = (cj * W + ci)[ok]
        ssum += np.bincount(idx, weights=mean[ok], minlength=H * W)
        cnt += np.bincount(idx, minlength=H * W)
        np.maximum.at(smax, idx, mean[ok]); np.minimum.at(smin, idx, mean[ok])  # block means: robust to DSM spikes
    have_n = cnt > 0
    emean = np.where(have_n, ssum / np.maximum(cnt, 1), 0).reshape(H, W).astype(np.float32)
    emax = np.where(have_n, smax, 0).reshape(H, W).astype(np.float32)
    emin = np.where(have_n, smin, 0).reshape(H, W).astype(np.float32)
    return emean, emax, emin, have_n.reshape(H, W), have, len(files)


# ----------------------------------------------------------------------------- lanes / LOS
def los(sail, a, b):
    """True if the segment between cell centres a=(x,y), b=(x,y) stays on sailable cells (step 0.25 cell)."""
    (x1, y1), (x2, y2) = a, b
    d = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(math.ceil(d * 4)))
    H, W = sail.shape
    for k in range(n + 1):
        t = k / n
        x = x1 + (x2 - x1) * t + 0.5
        y = y1 + (y2 - y1) * t + 0.5
        ix, iy = int(math.floor(x)), int(math.floor(y))
        if ix < 0 or iy < 0 or ix >= W or iy >= H or not sail[iy, ix]:
            return False
    return True


def grid_dijkstra_to(sail, start, targets, maxcost, need_max=3):
    """Shortest 8-neighbour sailable path from start; stops at the first len(targets) reached. Returns {t: path}."""
    H, W = sail.shape
    dist = {start: 0.0}; par = {start: None}
    pq = [(0.0, start)]
    found = {}
    want = set(targets)
    need = min(need_max, len(want))
    nb = [(-1, -1, 1.4142), (0, -1, 1.0), (1, -1, 1.4142), (-1, 0, 1.0), (1, 0, 1.0), (-1, 1, 1.4142), (0, 1, 1.0), (1, 1, 1.4142)]
    while pq and len(found) < need:
        d, c = heapq.heappop(pq)
        if d > dist.get(c, 1e18):
            continue
        if c in want and c not in found:
            p = []; q = c
            while q is not None:
                p.append(q); q = par[q]
            found[c] = p[::-1]
            if len(found) >= need:
                break
        if d > maxcost:
            continue
        x, y = c
        for dx, dy, w in nb:
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and sail[ny, nx]:
                if dx and dy and not (sail[y, nx] and sail[ny, x]):
                    continue
                nd = d + w
                if nd < dist.get((nx, ny), 1e18):
                    dist[(nx, ny)] = nd; par[(nx, ny)] = c
                    heapq.heappush(pq, (nd, (nx, ny)))
    return found


def string_pull(sail, path):
    out = [path[0]]; i = 0
    while i < len(path) - 1:
        j = len(path) - 1
        while j > i + 1 and not los(sail, path[i], path[j]):
            j -= 1
        out.append(path[j]); i = j
    return out


def build_lanes(sail, ports, B=8, min_clear=1.5):
    """ports: list of (name, dock_cell). Returns vertices [(x,y)], edges [(a,b)], dock vertex indices."""
    H, W = sail.shape
    clear = ndi.distance_transform_edt(sail)
    verts = []; vidx = {}

    def vert(c):
        if c not in vidx:
            vidx[c] = len(verts); verts.append(c)
        return vidx[c]

    wp = {}
    for by in range(0, H, B):
        for bx in range(0, W, B):
            sub = clear[by:by + B, bx:bx + B]
            k = int(np.argmax(sub))
            if sub.flat[k] >= min_clear:
                y, x = divmod(k, sub.shape[1])
                wp[(bx // B, by // B)] = (bx + x, by + y)
    for key in sorted(wp, key=lambda k: (k[1], k[0])):
        vert(wp[key])
    edges = set()

    def edge(a, b):
        if a != b:
            edges.add((min(a, b), max(a, b)))

    for (bx, by), c in sorted(wp.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1)):
            o = wp.get((bx + dx, by + dy))
            if o and los(sail, c, o):
                edge(vidx[c], vidx[o])
    # merge disconnected waypoint components with the shortest LOS links
    nwp = len(verts)

    def comps(n):
        par = list(range(n))
        def f(a):
            while par[a] != a:
                par[a] = par[par[a]]; a = par[a]
            return a
        for a, b in sorted(edges):
            if a < n and b < n:
                par[f(a)] = f(b)
        return [f(i) for i in range(n)], f
    root, f = comps(nwp)
    cand = []
    for i in range(nwp):
        for j in range(i + 1, nwp):
            d = math.hypot(verts[i][0] - verts[j][0], verts[i][1] - verts[j][1])
            if d <= B * 3.6:
                cand.append((d, i, j))
    cand.sort()
    par = {i: root[i] for i in range(nwp)}
    def g(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for a, b in sorted(edges):
        par[g(a)] = g(b)
    for d, i, j in cand:
        if g(i) != g(j) and los(sail, verts[i], verts[j]):
            edge(i, j); par[g(i)] = g(j)
    # bridge remaining waypoint components (straits too narrow for the waypoint lattice, e.g. Gibraltar)
    skipped = set()
    for _ in range(40):
        par = list(range(len(verts)))
        def fr(a):
            while par[a] != a:
                par[a] = par[par[a]]; a = par[a]
            return a
        for a, b in sorted(edges):
            par[fr(a)] = fr(b)
        groups = {}
        for i in range(nwp):
            groups.setdefault(fr(i), []).append(i)
        if len(groups) < 2:
            break
        main = max(groups, key=lambda r: (len(groups[r]), -r))
        others = [r for r in sorted(groups, key=lambda r: (-len(groups[r]), r)) if r != main and r not in skipped and len(groups[r]) >= 2]
        if not others:
            break
        r = others[0]
        tcells = {verts[i] for i in groups[main]}
        start = min((verts[i] for i in groups[r]), key=lambda c: min(math.hypot(c[0] - t[0], c[1] - t[1]) for t in tcells))
        res = grid_dijkstra_to(sail, start, tcells, 400, need_max=1)
        if not res:
            skipped.add(r); continue
        path = string_pull(sail, next(iter(res.values())))
        prev = vidx[start]
        for p_ in path[1:]:
            v = vert(p_); edge(prev, v); prev = v
    wpset = {verts[i]: i for i in range(nwp)}
    docks = []
    for name, dock in ports:
        dv = vert(dock); docks.append(dv)
        if dock in wpset:
            continue
        # nearest few waypoints by euclid -> targets for the local Dijkstra
        near = sorted(wpset, key=lambda c: (math.hypot(c[0] - dock[0], c[1] - dock[1]), c))[:6]
        # direct visible waypoints first
        linked = 0
        for c in near:
            if los(sail, dock, c):
                edge(dv, wpset[c]); linked += 1
                if linked >= 3:
                    break
        if linked == 0:
            res = grid_dijkstra_to(sail, dock, set(wpset), 150)
            for c, path in sorted(res.items()):
                pulled = string_pull(sail, path)
                prev = dv
                for p in pulled[1:]:
                    v = vert(p); edge(prev, v); prev = v
    for i in range(len(ports)):
        for j in range(i + 1, len(ports)):
            a, b = ports[i][1], ports[j][1]
            if math.hypot(a[0] - b[0], a[1] - b[1]) <= 24 and los(sail, a, b):
                edge(docks[i], docks[j])
    bad = [e for e in edges if not los(sail, verts[e[0]], verts[e[1]])]
    if bad:
        print("[bake] dropping", len(bad), "lane edges failing the final land check")
    return verts, sorted(e for e in edges if e not in set(bad)), docks


# ----------------------------------------------------------------------------- bake
def build_all(src, cs):
    rng = np.random.default_rng(SEED)
    proj = Lcc(**LCC)
    grid = Grid(proj, cs)
    H, W = grid.H, grid.W
    log = lambda *a: print("[bake]", *a, flush=True)
    log(f"grid {W}x{H} cells @ {cs} km")

    # --- land / lake / sea from Natural Earth polygons
    land_geoms = []
    for sr in read_shp(src, "land").iterShapeRecords():
        if bbox_hits(sr.shape.bbox):
            g = clip_project(shp_shape(sr.shape.__geo_interface__), proj)
            if g is not None:
                land_geoms.append((g, 1))
    land_frac = grid.frac(land_geoms)
    lake_geoms = []; lake_polys = []
    for sr in read_shp(src, "lakes").iterShapeRecords():
        if bbox_hits(sr.shape.bbox):
            g0 = shp_shape(sr.shape.__geo_interface__)
            g = clip_project(g0, proj)
            if g is not None:
                lake_geoms.append((g, 1))
                if g.area >= 150:  # km2 -> keep as vector for drawing
                    lake_polys.append((sr.record["name"] or "", g))
    lake_frac = grid.frac(lake_geoms)
    is_lake = (lake_frac >= 0.5) & ~grid.void
    is_land = (land_frac >= 0.5) & ~is_lake & ~grid.void
    vd = grid.void | (grid.outrect & (is_land | is_lake))  # land with no DEM (outside the data rectangle) is fog
    is_land &= ~vd; is_lake &= ~vd
    is_sea = ~(is_land | is_lake) & ~vd
    nonsea = is_land | is_lake
    dist_land = ndi.distance_transform_edt(~nonsea)
    log("land cells", int(is_land.sum()), "sea", int(is_sea.sum()), "lake", int(is_lake.sum()))

    # --- DEM
    emean, emax, emin, have, tiles, ntiles = dem_stats(src, grid)
    relief = emax - emin
    miss = is_land & ~have
    log(f"dem tiles {ntiles}; land cells without DEM sample {int(miss.sum())} / {int(is_land.sum())}")
    if miss.any():  # nearest fill
        ii, jj = nearest_idx(have & is_land)
        for arr in (emean, emax, emin):
            arr[miss] = arr[ii[miss], jj[miss]]
        relief = emax - emin
    # every absent 1-degree tile must contain (almost) no land
    absent_land = 0
    latf = np.floor(grid.lat).astype(int); lonf = np.floor(grid.lon).astype(int)
    for la in range(int(math.floor(grid.lat.min())), int(math.ceil(grid.lat.max()))):
        for lo in range(int(math.floor(grid.lon.min())), int(math.ceil(grid.lon.max()))):
            if (la, lo) not in tiles:
                absent_land += int((is_land & (latf == la) & (lonf == lo)).sum())
    log("land cells in absent DEM tiles:", absent_land)
    assert absent_land <= 0.002 * is_land.sum(), "land cells in tiles with no DEM"

    if os.environ.get('WORLD_DEBUG_NPZ'):
        np.savez_compressed(os.environ['WORLD_DEBUG_NPZ'], emean=emean, emax=emax, emin=emin, is_land=is_land, lat=grid.lat)
    elev = np.where(is_land, emean, 0).astype(np.float32)
    eff = 0.5 * (emean + emax)

    # --- terrain classes (no forest yet)
    t = np.full((H, W), PLAINS, dtype=np.uint8)
    hills = (relief >= 200) | ((eff >= 800) & (relief >= 120))
    mount = (eff >= 1100) | ((relief >= 700) & (emean >= 500))
    snow = eff >= 2300
    t[hills] = HILLS; t[mount] = MOUNTAIN; t[snow] = SNOW
    t[is_sea] = SEA
    t[is_sea & (dist_land <= 2.0)] = COAST
    t[is_lake] = LAKE
    t[vd] = VOID

    # --- passes
    nav = np.zeros((H, W), np.uint8)
    carved = np.zeros((H, W), bool)
    for pname, pts in PASSES.items():
        for (la0, lo0), (la1, lo1) in zip(pts[:-1], pts[1:]):
            x0, y0 = grid.cell_of(lo0, la0); x1, y1 = grid.cell_of(lo1, la1)
            n = int(math.ceil(max(abs(x1 - x0), abs(y1 - y0)) * 3)) + 1
            for k in range(n + 1):
                x = x0 + (x1 - x0) * k / n; y = y0 + (y1 - y0) * k / n
                for oy in (-1, 0, 1):
                    for ox in (-1, 0, 1):
                        if ox * ox + oy * oy > 1.5:
                            continue
                        cx_, cy_ = int(math.floor(x)) + ox, int(math.floor(y)) + oy
                        if 0 <= cx_ < W and 0 <= cy_ < H and is_land[cy_, cx_] and t[cy_, cx_] == SNOW:
                            carved[cy_, cx_] = True
                cx_, cy_ = int(math.floor(x)), int(math.floor(y))
                if 0 <= cx_ < W and 0 <= cy_ < H and is_land[cy_, cx_]:
                    carved[cy_, cx_] = True
    t[carved & (t == SNOW)] = MOUNTAIN
    log("pass cells", int(carved.sum()))

    # --- frontier: the east edge (and a thin rim on the other edges) fades into impassable wilderness
    blocked = frontier(t, is_land, W, H)
    log("frontier blocked land cells", int(blocked.sum()))

    # --- navigation: walkable / sailable (large water bodies only)
    walk = is_land & (t != SNOW) & ~blocked
    sail0 = is_sea
    lab, nlab = ndi.label(sail0)  # 4-connected: ships cannot squeeze through diagonal corners
    sizes = np.bincount(lab.ravel())
    big = np.zeros(nlab + 1, bool); big[1:] = sizes[1:] >= 150
    sail = sail0 & big[lab]
    nav[walk] |= NAV_WALK
    nav[sail] |= NAV_SAIL
    nav[carved] |= NAV_PASS
    d_sail = ndi.distance_transform_edt(~sail)
    nav[is_land & (d_sail <= 1.5)] |= NAV_COASTAL

    # --- regions
    used_dept = set()
    adm0 = {}
    a0_shapes = []
    for sr in read_shp(src, "admin_0_countries").iterShapeRecords():
        if bbox_hits(sr.shape.bbox):
            rec = sr.record.as_dict()
            k = ADM0_KING.get(rec["ADM0_A3"], 18)
            g = clip_project(shp_shape(sr.shape.__geo_interface__), proj)
            if g is not None:
                a0_shapes.append((g, k))
                adm0[rec["ADM0_A3"]] = k
    a0_shapes.sort(key=lambda s: -s[0].area)  # large first; small islands/enclaves later win
    region = grid.raster(a0_shapes, 1)
    a1_names = [""]; a1_shapes = []; a1_idx_shapes = []
    for sr in read_shp(src, "admin_1_states_provinces").iterShapeRecords():
        if bbox_hits(sr.shape.bbox):
            rec = sr.record.as_dict()
            if rec["adm0_a3"] not in ("GBR", "FRA", "ESP", "ITA", "PRT"):
                continue  # other countries keep their admin_0 bucket
            k = admin1_kingdom(rec, used_dept)
            g = clip_project(shp_shape(sr.shape.__geo_interface__), proj)
            if g is None:
                continue
            a1_shapes.append((g, k))
            a1_names.append(rec["name"]); a1_idx_shapes.append((g, len(a1_names) - 1))
    for need in FR_BRITTANY_DEPT | FR_AQUITAINE_DEPT | FR_ARAGON_DEPT | FR_SAVOY_DEPT | FR_HRE_DEPT:
        assert need in used_dept, "admin_1 department missing in Natural Earth: " + need
    r1 = grid.raster(a1_shapes, 1)
    region = np.where(r1 > 0, r1, region).astype(np.uint8)
    a1_map = grid.raster(a1_idx_shapes, 1, dtype="int32")
    # a few classes keep admin_0 bucket where admin_1 value 0 means "overseas": treat as nearest
    land_like = is_land | is_lake
    region = np.where(land_like, region, 0).astype(np.uint8)
    bad = land_like & (region == 0)
    if bad.any():
        ii, jj = nearest_idx(land_like & (region > 0))
        region[bad] = region[ii[bad], jj[bad]]
        a1_map[bad] = a1_map[ii[bad], jj[bad]]
    # sea cells keep 0

    # --- rivers (grid flags + vector)
    rivers_vec = []; riv = np.zeros((H, W), np.uint8)
    minor_shapes, major_shapes = [], []
    seen = 0
    for layer in ("rivers_lake_centerlines", "rivers_europe"):
        for sr in read_shp(src, layer).iterShapeRecords():
            if not bbox_hits(sr.shape.bbox, 0.0):
                continue
            rec = sr.record.as_dict()
            name = (rec.get("name") or "").strip()
            rank = rec.get("scalerank") or 99
            is_big = ascii_fold(name).lower() in BIG_RIVERS or rank <= BIG_RIVER_RANK
            parts = sr.shape.parts
            pts = sr.shape.points
            for pi, s0 in enumerate(parts):
                s1 = parts[pi + 1] if pi + 1 < len(parts) else len(pts)
                if s1 - s0 < 2:
                    continue
                ls = LineString(pts[s0:s1])
                g = clip_project(ls, proj, 0.1, pad=0.0)
                if g is None:
                    continue
                gs = [g] if g.geom_type == "LineString" else [x for x in getattr(g, "geoms", []) if x.geom_type == "LineString"]
                for x in gs:
                    (major_shapes if is_big else minor_shapes).append((x, 1))
                    rivers_vec.append((name, 1 if is_big else 0, rank, x))
    rm = grid.raster(minor_shapes, 1, all_touched=True); rj = grid.raster(major_shapes, 1, all_touched=True)
    on_land = is_land
    riv[(rm > 0) & on_land] |= RIV_ANY
    riv[(rj > 0) & on_land] |= RIV_ANY | RIV_MAJOR
    riv[(riv & RIV_ANY > 0) & (d_sail <= 1.5)] |= RIV_MOUTH
    log("river cells", int((riv & 1).sum()), "major", int(((riv & 2) > 0).sum()))

    # --- settlements
    nodes, adm1_tbl = pick_settlements(src, grid, proj, t, nav, region, a1_map, a1_names, riv, sail, d_sail)
    # ports + lanes
    verts, edges, docks, port_info = make_ports_and_lanes(nodes, grid, sail, riv, d_sail)
    for nd, (kind, dv) in zip(nodes, port_info):
        nd["port"] = kind; nd["dock"] = dv

    # --- forest (after settlements so towns sit in cleared land)
    forest_score(t, grid, riv, nav, nodes, emean, dist_land, rng)

    # --- elevation byte (gamma 2, 4800 m = 255)
    eb = np.round(255 * np.sqrt(np.clip(elev, 0, 4800) / 4800.0)).astype(np.uint8)

    # --- vector simplification
    rivers_json = []
    for name, major, rank, g in sorted(rivers_vec, key=lambda r: (-r[1], r[2], r[0], r[3].coords[0])):
        s = g.simplify(1.5, preserve_topology=False)
        c = np.asarray(s.coords)
        if len(c) < 2 or s.length < 8:
            continue
        gx = (c[:, 0] - grid.x0) / cs; gy = (grid.ytop - c[:, 1]) / cs
        q = np.round(np.column_stack([gx, gy]) * 4).astype(int)
        rivers_json.append({"n": name, "m": major, "p": q.ravel().tolist()})
    lakes_json = []
    for name, g in sorted(lake_polys, key=lambda r: (-r[1].area, r[0])):
        polys = [g] if g.geom_type == "Polygon" else list(g.geoms)
        for pg in polys:
            if pg.area < 150:
                continue
            c = np.asarray(pg.simplify(1.5, preserve_topology=False).exterior.coords)
            gx = (c[:, 0] - grid.x0) / cs; gy = (grid.ytop - c[:, 1]) / cs
            q = np.round(np.column_stack([gx, gy]) * 4).astype(int)
            lakes_json.append({"n": name, "p": q.ravel().tolist()})

    return dict(grid=grid, proj=proj, terrain=t, elev=eb, river=riv, nav=nav, region=region, nodes=nodes,
                adm1=adm1_tbl, rivers=rivers_json, lakes=lakes_json, lanes=(verts, edges),
                emax=emax, have_tiles=len(tiles), forest=int((t == FOREST).sum()))


def frontier(t, is_land, W, H):
    """Edit terrain classes in place and return the mask of impassable land cells.

    East: over FRONTIER_EAST cells the land turns into primeval forest / ridges, with impassable thickets and
    bogs growing denser until the last FRONTIER_WALL_E columns are fully blocked. N / S / W: a thin rim
    (FRONTIER_RIM cells fading, FRONTIER_WALL_RIM fully blocked) so no walkable terrain is cut by the map edge.
    Blocked cells keep a natural class (forest, hills become mountains, mountains stay) with the walk bit cleared.
    """
    rng = np.random.default_rng(SEED + 7)
    xs = np.arange(W)[None, :]; ys = np.arange(H)[:, None]
    de = (W - 1 - xs) + 0 * ys
    drim = np.minimum(np.minimum(ys, H - 1 - ys), xs)
    w = np.maximum(np.clip(1.0 - de / FRONTIER_EAST, 0, 1), np.clip(1.0 - drim / FRONTIER_RIM, 0, 1))
    n1 = ndi.gaussian_filter(rng.standard_normal((H, W)), 3.0); n1 /= n1.std()
    n2 = ndi.gaussian_filter(rng.standard_normal((H, W)), 1.6); n2 /= n2.std()
    blocked = ((w + 0.40 * n1 > 0.60) | (de < FRONTIER_WALL_E) | (drim < FRONTIER_WALL_RIM)) & is_land
    wild = is_land & (t == PLAINS) & (w > 0.0) & (w + 0.25 * n2 > 0.30)
    t[wild] = FOREST
    t[blocked & (t == PLAINS)] = FOREST
    t[blocked & (t == HILLS)] = MOUNTAIN
    return blocked


def in_play(x_km, y_km, grid):
    """True when a settlement may sit here: not in the east frontier margin and not in the rim of the other edges."""
    cx, cy = (x_km - grid.x0) / grid.cs, (grid.ytop - y_km) / grid.cs
    return FRONTIER_RIM <= cx < grid.W - NODE_MARGIN and FRONTIER_RIM <= cy < grid.H - FRONTIER_RIM


def pick_settlements(src, grid, proj, t, nav, region, a1_map, a1_names, riv, sail, d_sail):
    H, W = grid.H, grid.W
    walk = (nav & NAV_WALK) > 0
    # nearest walkable cell lookup
    ni, nj = nearest_idx(walk)
    cand = []
    ne = []
    for sr in read_shp(src, "populated_places").iterShapeRecords():
        r = sr.record.as_dict()
        lon, lat = r["LONGITUDE"], r["LATITUDE"]
        if not (LON_MIN < lon < LON_MAX and LAT_MIN < lat < LAT_MAX) or not in_play(*(float(v) for v in proj.fwd(lon, lat)), grid):
            continue
        pop = int(r["POP_MAX"] or 0)
        if pop < 4000 and not r["ADM0CAP"]:
            continue
        ne.append((r["NAME"], r["NAMEASCII"], lat, lon, pop, r["ADM0_A3"], bool(r["ADM0CAP"]), r["ADM1NAME"]))
    ne.sort(key=lambda p: (-(5e6 if p[6] else 0) - p[4], p[1]))
    used_ne = set()
    # curated first (inherit NE population if a NE place lies within 12 km)
    ke = []
    for cu in CURATED + EAST_CURATED:
        name, lat, lon, tier = cu[:4]
        x, y = proj.fwd(lon, lat)
        if not in_play(float(x), float(y), grid):
            continue
        pop = 0
        for i, p in enumerate(ne):
            px, py = proj.fwd(p[3], p[2])
            if math.hypot(px - x, py - y) < 12 and i not in used_ne and (slug(p[1]) == slug(name) or math.hypot(px - x, py - y) < 6):
                pop = max(pop, p[4]); used_ne.add(i)
        cand.append(dict(name=name, lat=lat, lon=lon, tier=tier, pop=pop, cur=1, a3=None, x=float(x), y=float(y),
                         pre=cu[4] if len(cu) > 4 else None))
        ke.append((x, y))
    kept = list(cand)
    for i, p in enumerate(ne):
        if i in used_ne:
            continue
        x, y = proj.fwd(p[3], p[2])
        gap = SPACING_BIG_KM if p[4] >= 1_000_000 else SPACING_KM
        if any(math.hypot(x - k["x"], y - k["y"]) < gap for k in kept):
            continue
        tier = 1 if p[4] >= 1_000_000 else 2 if p[4] >= 250_000 else 3 if p[4] >= 50_000 else 4
        kept.append(dict(name=p[0], lat=p[2], lon=p[3], tier=tier, pop=p[4], cur=0, a3=p[5], x=float(x), y=float(y), asc=p[1]))
    # GeoNames cities5000 (CC BY 4.0) fills the medieval town density Natural Earth lacks
    gpath = os.path.join(src, "geonames", "cities5000.txt")
    if os.path.exists(gpath):
        gn = []
        with open(gpath, encoding="utf-8") as fh:
            for line in fh:
                f = line.rstrip("\n").split("\t")
                if f[6] != "P" or f[7] == "PPLX":
                    continue
                lat, lon, pop = float(f[4]), float(f[5]), int(f[14] or 0)
                if LON_MIN < lon < LON_MAX and LAT_MIN < lat < LAT_MAX and pop >= 5000:
                    gn.append((f[1], f[2], lat, lon, pop, f[8]))
        gn.sort(key=lambda p: (-p[4], p[1], p[3]))
        gx = proj.fwd(np.array([p[3] for p in gn]), np.array([p[2] for p in gn]))
        gn_ok = [in_play(float(gx[0][i]), float(gx[1][i]), grid) for i in range(len(gn))]
        for i, p in enumerate(gn):
            if not gn_ok[i]:
                continue
            x, y = float(gx[0][i]), float(gx[1][i])
            gap = SPACING_BIG_KM if p[4] >= 1_000_000 else SPACING_KM
            if any(math.hypot(x - k["x"], y - k["y"]) < gap for k in kept):
                continue
            tier = 1 if p[4] >= 1_000_000 else 2 if p[4] >= 250_000 else 3 if p[4] >= 50_000 else 4
            kept.append(dict(name=p[0], lat=p[2], lon=p[3], tier=tier, pop=p[4], cur=0, a3=None, iso2=p[5], x=x, y=y, asc=p[1]))
    # snap to walkable cells, unique cells
    taken = {}
    nodes = []
    for k in kept:
        fx, fy = grid.cell_of(k["lon"], k["lat"])
        cx, cy = int(math.floor(fx)), int(math.floor(fy))
        if not (0 <= cx < W and 0 <= cy < H):
            continue
        if not walk[cy, cx]:
            sx, sy = int(nj[cy, cx]), int(ni[cy, cx])
            if math.hypot(sx - cx, sy - cy) > 3.0:
                continue
            cx, cy = sx, sy
        if (cx, cy) in taken:
            placed = False
            for rad in (1, 2):
                for oy in range(-rad, rad + 1):
                    for ox in range(-rad, rad + 1):
                        q = (cx + ox, cy + oy)
                        if 0 <= q[0] < W and 0 <= q[1] < H and walk[q[1], q[0]] and q not in taken and not placed:
                            cx, cy = q; placed = True
                if placed:
                    break
            if not placed:
                continue
        taken[(cx, cy)] = 1
        k["cx"], k["cy"] = cx, cy
        nodes.append(k)
    # ids
    nodes.sort(key=lambda n: (n["tier"], -n["pop"], n["name"]))
    ids = set(); out = []
    adm1_tbl = []
    for n in nodes:
        kid = int(region[n["cy"], n["cx"]])
        if n.get("iso2"):
            pre = PREFIX_BY_KING.get(kid, "en") if n["iso2"] == "GB" else n["iso2"].lower()
        elif n["a3"] in (None, "GBR"):
            pre = PREFIX_BY_KING.get(kid) if kid in PREFIX_BY_KING else None
        else:
            pre = PREFIX_A3.get(n["a3"])
        if pre is None:
            pre = {5: "fr", 6: "fr", 7: "fr", 8: "fr", 9: "fr", 11: "fr", 19: "fr", 10: "be", 12: "es", 13: "es", 14: "es",
                   15: "pt", 16: "de", 17: "it", 4: "ie", 18: "xx", 20: "cz", 21: "pl", 22: "hu", 23: "ee", 24: "xx",
                   25: "xx", 26: "se"}.get(kid, "xx")
        pre = n.get("pre") or pre
        base = pre + "-" + slug(n.get("asc") or n["name"])
        i = base; c = 2
        while i in ids:
            i = f"{base}-{c}"; c += 1
        ids.add(i)
        a1 = a1_names[int(a1_map[n["cy"], n["cx"]])]
        if a1 not in adm1_tbl:
            adm1_tbl.append(a1)
        out.append(dict(id=i, n=n["name"], x=n["cx"], y=n["cy"], lon=round(n["lon"], 4), lat=round(n["lat"], 4),
                        t=n["tier"], pop=n["pop"], k=kid, a=adm1_tbl.index(a1), cur=n["cur"]))
    return out, adm1_tbl


def make_ports_and_lanes(nodes, grid, sail, riv, d_sail):
    H, W = sail.shape
    idx_ports = []; port_info = []
    ni, nj = nearest_idx(sail)
    for n in nodes:
        cx, cy = n["x"], n["y"]
        d = d_sail[cy, cx]
        major_near = False
        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                xx, yy = cx + ox, cy + oy
                if 0 <= xx < W and 0 <= yy < H and riv[yy, xx] & RIV_MAJOR:
                    major_near = True
        kind = 0
        if d <= 2.0:
            kind = 1
        elif n["n"] in PORT_HINT and d <= 8.0:
            kind = 2  # hinted harbour whose water the grid cannot resolve
        elif major_near and d <= 16.0:
            kind = 2  # river/estuary port: dock is the nearest sea cell downstream
        if kind:
            dock = (int(nj[cy, cx]), int(ni[cy, cx]))
            idx_ports.append((n["id"], dock)); port_info.append([kind, 0])
        else:
            port_info.append([0, -1])
    verts, edges, docks = build_lanes(sail, idx_ports)
    j = 0
    for pi in port_info:
        if pi[0]:
            pi[1] = docks[j]; j += 1
    return verts, edges, docks, [tuple(p) for p in port_info]


def forest_score(t, grid, riv, nav, nodes, emean, dist_land, rng):
    H, W = t.shape
    # white noise: the first OLD_W columns keep exactly the draws of the first bake (same seed, same order), the
    # extension columns come after, so the forest pattern of the west is unchanged apart from the filter reach.
    wn = []
    for _ in range(2):
        a = rng.standard_normal((H, OLD_W)); wn.append(a)
    for k in range(2):
        wn[k] = np.concatenate([wn[k], rng.standard_normal((H, W - OLD_W))], axis=1)
    n1 = ndi.gaussian_filter(wn[0], 2.5)
    n2 = ndi.gaussian_filter(wn[1], 7.0)
    n1 /= n1.std(); n2 /= n2.std()
    s = 0.65 * n1 + 0.75 * n2
    lat = grid.lat
    s += np.where(lat > 46, 0.35, 0.0) + np.where(lat < 42, -0.5, 0.0) + np.where(lat < 39, -0.4, 0.0)
    s += np.where(emean > 400, 0.25, 0.0) + np.where(emean > 1600, -1.5, 0.0)
    s += np.where((riv & RIV_ANY) > 0, -0.55, 0.0)
    s += np.where((nav & NAV_COASTAL) > 0, -0.35, 0.0)
    for (la, lo, rkm, b) in FOREST_BIAS:
        x, y = grid.proj.fwd(lo, la)
        d = np.hypot(grid.cx - x, grid.cy - y)
        s += b * np.exp(-0.5 * (d / (rkm * 0.6)) ** 2)
    clear = np.zeros((H, W), bool)
    for n in nodes:
        clear[max(0, n["y"] - 1):n["y"] + 2, max(0, n["x"] - 1):n["x"] + 2] = True
    elig = (t == PLAINS) & ~clear
    # threshold from the original western rectangle only, so the extension does not shift the west's forest share
    ref = elig & (lat > 44) & (grid.lon >= -11) & (grid.lon <= 16) & (lat <= 60) & (np.arange(W)[None, :] < OLD_W)
    thr = np.percentile(s[ref], 70)  # ~30% of northern lowlands wooded
    t[elig & (s > thr)] = FOREST


def pack(world, out, cs, inline=True):
    grid = world["grid"]
    H, W = grid.H, grid.W
    os.makedirs(out, exist_ok=True)
    files = {}

    def put(name, data):
        data = bytes(data)
        with open(os.path.join(out, name), "wb") as f:
            f.write(data)
        files[name] = len(data)
        return data

    layers = {}
    el = world["elev"].astype(np.int16)
    el_f = np.concatenate([el[:, :1], np.diff(el, axis=1)], axis=1).astype(np.uint8)  # horizontal delta, mod 256
    raw = {"terrain": world["terrain"], "elev": el_f, "river": world["river"], "nav": world["nav"], "region": world["region"]}
    meta = {}
    for name, arr in raw.items():
        b = np.ascontiguousarray(arr, dtype=np.uint8).tobytes()
        z = zbytes(b)
        put(name + ".z", z)
        meta[name] = dict(file=name + ".z", raw=len(b), sha1=hashlib.sha1(b).hexdigest(),
                          filter="delta-x" if name == "elev" else "none")
        layers[name] = z
    # nodes
    nodes = world["nodes"]
    nodes_obj = {"admin1": world["adm1"], "nodes": nodes}
    nodes_b = json.dumps(nodes_obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    put("nodes.json", nodes_b)
    geo_b = json.dumps({"rivers": world["rivers"], "lakes": world["lakes"]}, sort_keys=True, separators=(",", ":")).encode()
    put("geo.json", geo_b)
    verts, edges = world["lanes"]
    lb = bytearray()
    lb += np.array([len(verts), len(edges)], dtype="<u2").tobytes()
    lb += np.array(verts, dtype="<u2").ravel().tobytes()
    lb += np.array(edges, dtype="<u2").ravel().tobytes()
    lz = zbytes(lb)
    put("lanes.z", lz)
    meta["lanes"] = dict(file="lanes.z", raw=len(lb), sha1=hashlib.sha1(bytes(lb)).hexdigest(), vertices=len(verts), edges=len(edges))
    manifest = {
        "format": FORMAT_VERSION,
        "revision": BAKE_REVISION,
        "name": "medieval-ages-overworld",
        "grid": dict(width=W, height=H, cell_km=cs, x0_km=round(grid.x0, 3), ytop_km=round(grid.ytop, 3),
                     lon_range=[LON_MIN, 25.0], lat_range=[LAT_MIN, LAT_MAX],
                     note="lon/lat are the nominal playable window; the grid is a rectangle in projected km (east edge is lon ~22-33 E "
                          "from south to north) and every cell holds real data (no void)"),
        "frontier": dict(east_cells=FRONTIER_EAST, east_wall_cells=FRONTIER_WALL_E, rim_cells=FRONTIER_RIM,
                         rim_wall_cells=FRONTIER_WALL_RIM, settlement_margin_cells=NODE_MARGIN,
                         note="land in the frontier is wilderness; blocked cells have terrain forest or mountains and nav bit 1 clear"),
        "projection": dict(type="lambert_conformal_conic_spherical", R_km=R_EARTH, lat0=LCC["lat0"], lon0=LCC["lon0"],
                           lat1=LCC["lat1"], lat2=LCC["lat2"]),
        "layers": meta,
        "classes": CLASS_TABLE,
        "nav_bits": {"walk": NAV_WALK, "sail": NAV_SAIL, "pass": NAV_PASS, "coastal": NAV_COASTAL},
        "river_bits": {"river": RIV_ANY, "major": RIV_MAJOR, "mouth": RIV_MOUTH},
        "elevation": dict(gamma=2, max_m=4800, note="metres = 4800*(b/255)^2 ; decode delta-x first"),
        "regions": [dict(id=i, name=n, short=s, color=c) for i, n, s, c in REGIONS],
        "files": {},
        "counts": dict(nodes=len(nodes), ports=sum(1 for n in nodes if n["port"]), rivers=len(world["rivers"]),
                       lakes=len(world["lakes"]), lane_vertices=len(verts), lane_edges=len(edges)),
        "attribution": ["Natural Earth (public domain), naturalearthdata.com",
                        "Town positions and populations supplemented from GeoNames (geonames.org), CC BY 4.0",
                        "Contains modified Copernicus DEM GLO-90 data (c) DLR e.V. 2010-2014 and (c) Airbus Defence "
                        "and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved."],
        "note": "Kingdom/duchy regions are stylized for gameplay and are not historically exact.",
    }
    # file table (manifest excludes its own size)
    manifest["files"] = {k: v for k, v in sorted(files.items())}
    mb = json.dumps(manifest, sort_keys=True, indent=1, ensure_ascii=False).encode("utf-8")
    put("manifest.json", mb)
    total = sum(files.values())
    if inline:
        inl = {"manifest": manifest, "nodes": nodes_obj, "geo": json.loads(geo_b),
               "layers": {k: base64.b64encode(v).decode() for k, v in layers.items()},
               "lanes": base64.b64encode(lz).decode()}
        js = "window.MA_WORLD=" + json.dumps(inl, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + ";\n"
        with open(os.path.join(out, "world_inline.js"), "wb") as f:
            f.write(js.encode())
        files["world_inline.js"] = len(js)
    return files, total


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(here, "..", ".."))
    ap.add_argument("--src", default=os.path.join(root, "art", "source", "world"))
    ap.add_argument("--out", default=os.path.join(root, "art", "source", "world_out"))
    ap.add_argument("--cell", type=float, default=4.0)
    ap.add_argument("--no-inline", action="store_true")
    a = ap.parse_args()
    world = build_all(a.src, a.cell)
    files, total = pack(world, a.out, a.cell, inline=not a.no_inline)
    for k, v in sorted(files.items()):
        print(f"  {k:20s} {v:>9d}")
    print(f"[bake] bundle (without world_inline.js) = {total} bytes")
    return world


if __name__ == "__main__":
    main()
