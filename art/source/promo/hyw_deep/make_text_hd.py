#!/usr/bin/env python3
"""Text for "The Hundred Years' War, deeper", ES (lead) or EN (../hist_text.py layout).
Usage: make_text_hd.py es|en OUTDIR END_BG.png   (Mac: Palatino; END_BG = the x_calais keyframe)
The Formigny/Castillon (guns) beat's keys are l9, l10*, l11* and place/tag formigny, castillon."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hist_text import render, CTA
T = {
 "es": dict(
    hook=["116 AÑOS", "DE GUERRA…", "Y TODO EMPEZÓ", "POR UNA CORONA."],
    places={"crecy": ("CRÉCY", "1346"), "agincourt": ("AZINCOURT", "1415"), "orleans": ("ORLÉANS", "1429"),
            "formigny": ("FORMIGNY", "1450"), "castillon": ("CASTILLON", "1453")},
    subs={
        "l1a": "Eduardo III de Inglaterra|era nieto de|un rey de Francia.", "l1b": "Y quiso la|corona francesa.",
        "l2": "Tres flechas inglesas|por cada tiro de ballesta.",
        "l3": "Carga tras carga,|la caballería francesa|cayó bajo las flechas.",
        "l4": "Llovió toda la noche:|el campo era puro barro.",
        "l5a": "Los arqueros clavaron|estacas afiladas…", "l5b": "…y los caballeros franceses|se estrellaron|contra ellas.",
        "l6a": "Francia parecía|perdida…", "l6b": "…hasta que apareció|una campesina|de unos 17 años.",
        "l7a": "Juana de Arco.", "l7b": "En nueve días, levantó|el sitio de Orléans.",
        "l8a": "Entonces Francia|se modernizó:|un ejército permanente,|pagado todo el año.", "l8b": "Su caballería pesada:|los gendarmes.",
        "l9": "Y la artillería de|los hermanos Bureau.",
        "l10a": "Los cañones sacaron|a los arqueros|de sus puestos…", "l10b": "…y la caballería|los arrolló.",
        "l11a": "Fin de la guerra.", "l11b": "En Francia, a Inglaterra|solo le quedó Calais.",
        "l12a": "La campaña de la Guerra|de los Cien Años|ya se puede jugar,", "l12b": "con los dos bandos.|¿Usted de qué lado pelea?",
    },
    tags={"claim": "1337", "crecy": "26 DE AGOSTO DE 1346", "agincourt": "25 DE OCTUBRE DE 1415",
          "orleans": "29 DE ABRIL – 8 DE MAYO DE 1429", "formigny": "15 DE ABRIL DE 1450", "castillon": "17 DE JULIO DE 1453",
          "gameplay": "GAMEPLAY  ·  LA GUERRA DE LOS CIEN AÑOS"},
    tagline=["Crécy, Poitiers, Azincourt:", "con los dos bandos."]),
 "en": dict(
    hook=["116 YEARS", "OF WAR…", "AND IT BEGAN", "WITH A CROWN."],
    places={"crecy": ("CRÉCY", "1346"), "agincourt": ("AGINCOURT", "1415"), "orleans": ("ORLÉANS", "1429"),
            "formigny": ("FORMIGNY", "1450"), "castillon": ("CASTILLON", "1453")},
    subs={
        "l1a": "Edward III of England|was the grandson|of a French king.", "l1b": "He wanted|the French crown.",
        "l2": "Three English arrows|for every crossbow bolt.",
        "l3": "Charge after charge,|the French cavalry|fell under the arrows.",
        "l4": "It rained all night.|The field was pure mud.",
        "l5a": "The archers drove|sharpened stakes|into the ground…", "l5b": "…and the French knights|crashed into them.",
        "l6a": "France seemed lost…", "l6b": "…until a peasant girl|of about 17 appeared.",
        "l7a": "Joan of Arc.", "l7b": "In nine days, she lifted|the siege of Orléans.",
        "l8a": "Then France modernised:|a standing army,|paid all year round.", "l8b": "Its heavy cavalry:|the gendarmes.",
        "l9": "And the Bureau|brothers' artillery.",
        "l10a": "The guns drew|the archers out…", "l10b": "…and the cavalry|rode them down.",
        "l11a": "The war was over.", "l11b": "In France, England|kept only Calais.",
        "l12a": "The Hundred Years' War|campaign is playable now,", "l12b": "on either side.|Which side do you fight for?",
    },
    tags={"claim": "1337", "crecy": "26 AUGUST 1346", "agincourt": "25 OCTOBER 1415", "orleans": "29 APRIL – 8 MAY 1429",
          "formigny": "15 APRIL 1450", "castillon": "17 JULY 1453", "gameplay": "GAMEPLAY  ·  THE HUNDRED YEARS' WAR"},
    tagline=["Crécy, Poitiers, Agincourt:", "play either side."]),
}
if __name__ == "__main__":
    lang = sys.argv[1]; spec = dict(T[lang]); spec["cta"] = CTA[lang]
    render(spec, sys.argv[2], sys.argv[3])
