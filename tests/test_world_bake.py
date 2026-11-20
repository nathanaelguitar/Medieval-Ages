#!/usr/bin/env python3
"""Self-test for the baked overworld bundle (stdlib only; runs on any machine).

    python3 tests/test_world_bake.py             # unittest run
    python3 tests/test_world_bake.py --report    # print bundle statistics

The determinism test re-bakes twice and needs the source data + the bake venv; it is skipped when
art/source/world (or $WORLD_SRC) or the python deps are missing.  Override python with $WORLD_PY.
"""
import hashlib, heapq, json, math, os, shutil, subprocess, sys, tempfile, unittest, zlib
from collections import deque

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.environ.get("WORLD_OUT", os.path.join(ROOT, "art", "source", "world_out"))
SRC = os.environ.get("WORLD_SRC", os.path.join(ROOT, "art", "source", "world"))
SEA, COAST, LAKE, PLAINS, FOREST, HILLS, MOUNTAIN, SNOW, VOID = 0, 1, 2, 3, 4, 5, 6, 7, 255
BUNDLE_FILES = ["manifest.json", "nodes.json", "geo.json", "terrain.z", "elev.z", "river.z", "nav.z", "region.z", "lanes.z"]


class World:
    def __init__(self, d):
        self.man = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
        g = self.man["grid"]; self.W, self.H = g["width"], g["height"]
        self.L = {}
        for k, m in self.man["layers"].items():
            if k == "lanes":
                continue
            b = zlib.decompress(open(os.path.join(d, m["file"]), "rb").read())
            assert len(b) == self.W * self.H and hashlib.sha1(b).hexdigest() == m["sha1"], k
            self.L[k] = b
        self.nodes_obj = json.load(open(os.path.join(d, "nodes.json"), encoding="utf-8"))
        self.nodes = self.nodes_obj["nodes"]
        lb = zlib.decompress(open(os.path.join(d, "lanes.z"), "rb").read())
        nv = lb[0] | lb[1] << 8; ne = lb[2] | lb[3] << 8
        u = lambda o: lb[o] | lb[o + 1] << 8
        self.verts = [(u(4 + 4 * i), u(6 + 4 * i)) for i in range(nv)]
        o = 4 + 4 * nv
        self.edges = [(u(o + 4 * i), u(o + 2 + 4 * i)) for i in range(ne)]
        p = self.man["projection"]; r = math.radians
        t = lambda x: math.tan(math.pi / 4 + x / 2)
        p1, p2 = r(p["lat1"]), r(p["lat2"])
        self.n = math.log(math.cos(p1) / math.cos(p2)) / math.log(t(p2) / t(p1))
        self.F = math.cos(p1) * t(p1) ** self.n / self.n
        self.R = p["R_km"]; self.lon0 = r(p["lon0"])
        self.rho0 = self.R * self.F / t(r(p["lat0"])) ** self.n
        self.t = t
        self.by_id = {n["id"]: n for n in self.nodes}

    def cell(self, lon, lat):
        g = self.man["grid"]
        rho = self.R * self.F / self.t(math.radians(lat)) ** self.n
        th = self.n * (math.radians(lon) - self.lon0)
        x, y = rho * math.sin(th), self.rho0 - rho * math.cos(th)
        return int(math.floor((x - g["x0_km"]) / g["cell_km"])), int(math.floor((g["ytop_km"] - y) / g["cell_km"]))

    def at(self, layer, cx, cy):
        return self.L[layer][cy * self.W + cx]

    def near(self, cx, cy, r=3):
        for oy in range(-r, r + 1):
            for ox in range(-r, r + 1):
                x, y = cx + ox, cy + oy
                if 0 <= x < self.W and 0 <= y < self.H:
                    yield x, y

    def find(self, *names):
        for nm in names:
            for n in self.nodes:
                if n["n"].lower() == nm.lower() or n["id"] == nm:
                    return n
        raise KeyError(names)

    def walk(self, x, y):
        return 0 <= x < self.W and 0 <= y < self.H and self.at("nav", x, y) & self.man["nav_bits"]["walk"] != 0

    def sail(self, x, y):
        return 0 <= x < self.W and 0 <= y < self.H and self.at("nav", x, y) & self.man["nav_bits"]["sail"] != 0

    def land_reach(self, start):
        seen = {start}; dq = deque([start])
        while dq:
            x, y = dq.popleft()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if q not in seen and self.walk(*q):
                        seen.add(q); dq.append(q)
        return seen

    def seg_ok(self, a, b, pred):
        (x1, y1), (x2, y2) = a, b
        n = max(1, int(math.ceil(math.hypot(x2 - x1, y2 - y1) * 4)))
        for k in range(n + 1):
            t = k / n
            if not pred(int(math.floor(x1 + (x2 - x1) * t + 0.5)), int(math.floor(y1 + (y2 - y1) * t + 0.5))):
                return False
        return True

    def lane_route(self, a_id, b_id):
        """Dijkstra over the lane graph between two ports; returns vertex path or None."""
        da, db = self.by_id[a_id]["dock"], self.by_id[b_id]["dock"]
        adj = {}
        for a, b in self.edges:
            w = math.hypot(self.verts[a][0] - self.verts[b][0], self.verts[a][1] - self.verts[b][1])
            adj.setdefault(a, []).append((b, w)); adj.setdefault(b, []).append((a, w))
        dist = {da: 0.0}; par = {da: None}; pq = [(0.0, da)]
        while pq:
            d, v = heapq.heappop(pq)
            if v == db:
                p = []
                while v is not None:
                    p.append(v); v = par[v]
                return p[::-1]
            if d > dist[v]:
                continue
            for u, w in adj.get(v, []):
                if d + w < dist.get(u, 1e18):
                    dist[u] = d + w; par[u] = v; heapq.heappush(pq, (d + w, u))
        return None


def report(w):
    from collections import Counter
    c = Counter(w.L["terrain"])
    land = sum(v for k, v in c.items() if k >= 3 and k != 255)
    print("grid", w.W, "x", w.H, "cells; class share of land:",
          {k: round(c[k] / land, 3) for k in (3, 4, 5, 6, 7)}, "void", c[255])
    print("nodes", len(w.nodes), "ports", sum(1 for n in w.nodes if n["port"]))
    kc = Counter(n["k"] for n in w.nodes)
    names = {r["id"]: r["name"] for r in w.man["regions"]}
    print({names[k]: v for k, v in sorted(kc.items())})
    kar = Counter(w.L["region"])
    print("area km2 per region/node:", {names[k]: round(kar[k] * 16 / max(1, kc[k])) for k in sorted(kar) if k})
    print("ports:", ", ".join(n["n"] + ("*" if n["port"] == 2 else "") for n in w.nodes if n["port"]))
    for nm in ("Dover", "Calais", "Southampton", "Harfleur", "Portsmouth", "Bordeaux", "Bayonne", "Lisbon", "Edinburgh", "London", "Rouen", "Barcelona"):
        try:
            n = w.find(nm); print(" ", nm, n["id"], "port", n["port"], "dock", n["dock"])
        except KeyError:
            print(" ", nm, "missing")


class WorldBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(os.path.join(OUT, "manifest.json")):
            raise unittest.SkipTest("no bundle at " + OUT)
        cls.w = World(OUT)

    def cls(self, lon, lat):
        x, y = self.w.cell(lon, lat); return self.w.at("terrain", x, y)

    def test_land_sea_points(self):
        for name, lon, lat in (("Paris", 2.3522, 48.8566), ("London", -0.1278, 51.5074), ("Madrid", -3.7038, 40.4168)):
            self.assertIn(self.cls(lon, lat), (PLAINS, FOREST, HILLS, MOUNTAIN), name)
        self.assertIn(self.cls(-1.5, 50.1), (SEA, COAST), "English Channel midpoint")
        self.assertEqual(self.cls(-4.5, 45.5), SEA, "Bay of Biscay")
        self.assertIn(self.cls(3.0, 54.5), (SEA, COAST), "North Sea")
        self.assertIn(self.cls(-6.0, 53.9), (SEA, COAST), "Irish Sea")
        x, y = self.w.cell(6.8652, 45.8326)  # Mont Blanc
        self.assertTrue(any(self.w.at("terrain", a, b) == SNOW for a, b in self.w.near(x, y, 1)), "Mont Blanc high mountain")
        # the Channel is sea all the way: Dover strait line cells between Dover and Calais are not walkable
        self.assertEqual(self.w.at("terrain", *self.w.cell(1.55, 51.0)) in (SEA, COAST), True)

    def test_river_flags(self):
        rb = self.w.man["river_bits"]
        for name, lon, lat in (("Thames/London", -0.1278, 51.5074), ("Seine/Paris", 2.3522, 48.8566)):
            x, y = self.w.cell(lon, lat)
            flags = [self.w.at("river", a, b) for a, b in self.w.near(x, y, 3)]
            self.assertTrue(any(f & rb["river"] for f in flags), name)
            self.assertTrue(any(f & rb["major"] for f in flags), name + " major")

    def test_layers_and_classes(self):
        valid = {c["id"] for c in self.w.man["classes"]}
        self.assertLessEqual(set(self.w.L["terrain"]), valid)
        regions = {r["id"] for r in self.w.man["regions"]}
        self.assertLessEqual(set(self.w.L["region"]), regions)
        nb = self.w.man["nav_bits"]
        for i in range(self.w.W * self.w.H):
            nv = self.w.L["nav"][i]
            if nv & nb["sail"]:
                self.assertFalse(nv & nb["walk"])
            t = self.w.L["terrain"][i]
            if t in (SEA, COAST, LAKE, VOID):
                self.assertFalse(nv & nb["walk"], "land units on water")
            if t in (LAKE, VOID):
                self.assertFalse(nv & nb["sail"], "ships on lake/void")
            if t == SNOW:
                self.assertFalse(nv & nb["walk"])

    def test_settlements(self):
        ids = [n["id"] for n in self.w.nodes]
        self.assertEqual(len(ids), len(set(ids)), "settlement ids unique")
        for must in ("fr-paris", "en-london"):
            self.assertIn(must, ids)
        cells = set()
        for n in self.w.nodes:
            self.assertTrue(self.w.walk(n["x"], n["y"]), n["id"] + " not on walkable land")
            self.assertIn(self.w.at("terrain", n["x"], n["y"]), (PLAINS, HILLS, MOUNTAIN), n["id"])
            self.assertNotIn((n["x"], n["y"]), cells, "two nodes in one cell " + n["id"])
            cells.add((n["x"], n["y"]))
            self.assertRegex(n["id"], r"^[a-z]{2}-[a-z0-9-]+$")
        self.assertGreaterEqual(len([n for n in self.w.nodes if n["id"].startswith("fr-")]), 120, "France density")
        self.assertGreaterEqual(len([n for n in self.w.nodes if n["k"] == 1]), 40, "England density")

    def test_land_connectivity(self):
        paris = self.w.find("fr-paris"); r = self.w.land_reach((paris["x"], paris["y"]))
        for name in (("Zaragoza", "Saragossa"), ("Turin", "Torino"), ("Pamplona",), ("Innsbruck",), ("Lyon",), ("Madrid",), ("Aachen",)):
            n = self.w.find(*name)
            self.assertIn((n["x"], n["y"]), r, "Paris should reach %s by land" % name[0])
        lon = self.w.find("en-london")
        self.assertNotIn((lon["x"], lon["y"]), r, "London must not be reachable from Paris on foot")

    def test_ports_and_lanes(self):
        w = self.w
        for nm in ("Dover", "Calais", "Southampton", "Harfleur", "Portsmouth"):
            n = w.find(nm)
            self.assertGreaterEqual(n["port"], 1, nm + " is a port")
            self.assertGreaterEqual(n["dock"], 0)
            dx, dy = w.verts[n["dock"]]
            self.assertTrue(w.sail(dx, dy), nm + " dock must be a sea cell")
            self.assertLessEqual(math.hypot(dx - n["x"], dy - n["y"]), 16.5)
        for a, b in w.edges:  # no lane crosses land
            self.assertTrue(w.seg_ok(w.verts[a], w.verts[b], w.sail), "lane edge over land %s" % ((a, b),))
        for v in w.verts:
            self.assertTrue(w.sail(*v))
        for a, b in (("Dover", "Calais"), ("Southampton", "Harfleur"), ("Portsmouth", "Harfleur")):
            p = w.lane_route(w.find(a)["id"], w.find(b)["id"])
            self.assertIsNotNone(p, "lane %s -> %s" % (a, b))
        p = w.lane_route(w.find("Dover")["id"], w.find("Calais")["id"])
        length = sum(math.hypot(w.verts[p[i]][0] - w.verts[p[i + 1]][0], w.verts[p[i]][1] - w.verts[p[i + 1]][1]) for i in range(len(p) - 1))
        self.assertLess(length * w.man["grid"]["cell_km"], 90, "Dover-Calais lane should be a short hop")
        # Atlantic <-> Channel <-> North Sea are one lane network
        self.assertIsNotNone(w.lane_route(w.find("Southampton")["id"], w.find("Bayonne")["id"]))
        self.assertIsNotNone(w.lane_route(w.find("Dover")["id"], w.find("Edinburgh")["id"]))
        self.assertIsNotNone(w.lane_route(w.find("Bordeaux")["id"], w.find("Marseille")["id"]), "Atlantic to Mediterranean via Gibraltar")

    def test_bundle_size_caps(self):
        files = self.w.man["files"]
        for f, sz in files.items():
            self.assertEqual(os.path.getsize(os.path.join(OUT, f)), sz, f)
        total = sum(os.path.getsize(os.path.join(OUT, f)) for f in BUNDLE_FILES)
        self.assertLessEqual(total, 3 * 1024 * 1024, "France+England cap (whole map must fit)")
        everything = total + sum(os.path.getsize(os.path.join(OUT, f)) for f in ("world_inline.js",) if os.path.exists(os.path.join(OUT, f)))
        self.assertLessEqual(everything, 8 * 1024 * 1024)

    def test_js_decoder_matches(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        js = os.path.join(ROOT, "art", "pipeline", "world_decode.js")
        prog = (
            "const fs=require('fs'),cr=require('crypto');const m={exports:{}};"
            "new Function('module','require','process',fs.readFileSync(process.argv[1],'utf8'))(m,require,process);"
            "m.exports.loadNode(process.argv[2]).then(w=>{const c=w.project(2.3522,48.8566);"
            "console.log(JSON.stringify({W:w.W,H:w.H,nodes:w.nodes.length,paris:[Math.floor(c[0]),Math.floor(c[1])],"
            "terrainSha1:cr.createHash('sha1').update(Buffer.from(w.terrain)).digest('hex'),"
            "lanes:[w.lanes.vx.length,w.lanes.ea.length],roundtrip:w.unproject(c[0],c[1]),"
            "walkParis:w.isWalk(Math.floor(c[0]),Math.floor(c[1]))}))}).catch(e=>{console.error(e);process.exit(1)})")
        o = json.loads(subprocess.check_output([node, "-e", prog, js, OUT], text=True))
        self.assertTrue(o["walkParis"])
        self.assertEqual((o["W"], o["H"], o["nodes"]), (self.w.W, self.w.H, len(self.w.nodes)))
        self.assertEqual(o["terrainSha1"], self.w.man["layers"]["terrain"]["sha1"])
        px, py = self.w.cell(2.3522, 48.8566)
        self.assertEqual(o["paris"], [px, py], "JS and Python LCC agree")
        self.assertAlmostEqual(o["roundtrip"][0], 2.3522, 3); self.assertAlmostEqual(o["roundtrip"][1], 48.8566, 3)
        self.assertEqual(o["lanes"], [len(self.w.verts), len(self.w.edges)])


class DeterminismTest(unittest.TestCase):
    def test_two_bakes_identical(self):
        py = os.environ.get("WORLD_PY") or os.path.expanduser("~/world_venv/bin/python")
        if not os.path.exists(py):
            py = sys.executable
        if not os.path.isdir(os.path.join(SRC, "dem")):
            self.skipTest("no source data at " + SRC)
        if subprocess.call([py, "-c", "import numpy,scipy,shapefile,shapely,rasterio"], stderr=subprocess.DEVNULL) != 0:
            self.skipTest("bake dependencies missing")
        tmp = tempfile.mkdtemp(prefix="ow_det_")
        try:
            outs = []
            for i in (1, 2):
                o = os.path.join(tmp, "r%d" % i)
                subprocess.check_call(["nice", "-n", "10", py, os.path.join(ROOT, "art", "pipeline", "world_bake.py"), "--src", SRC, "--out", o],
                                      stdout=subprocess.DEVNULL)
                outs.append(o)
            names = sorted(os.listdir(outs[0]))
            self.assertEqual(names, sorted(os.listdir(outs[1])))
            for n in names:
                self.assertEqual(open(os.path.join(outs[0], n), "rb").read(), open(os.path.join(outs[1], n), "rb").read(), n)
            if os.path.exists(os.path.join(OUT, "manifest.json")):  # and equal to the committed bundle
                for n in names:
                    self.assertEqual(open(os.path.join(outs[0], n), "rb").read(), open(os.path.join(OUT, n), "rb").read(), "committed " + n)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if "--report" in sys.argv:
        report(World(OUT))
    else:
        unittest.main()
