#!/usr/bin/env python3
"""Text for "The Hundred Years' War, deeper", ES (lead) or EN (../hist_text.py layout).
Usage: make_text_hd.py es|en OUTDIR END_BG.png   (Mac: Palatino; END_BG = the x_calais keyframe)
The Formigny/Castillon (guns) beat's keys are l9, l10*, l11* and place/tag formigny, castillon."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hist_text import render, CTA
T = {
 "es": dict(
    hook=["116 AÑOS", "DE GUERRA…", "POR UNA", "CORONA."],
    places={"crecy": ("CRÉCY", "1346"), "agincourt": ("AZINCOURT", "1415"), "orleans": ("ORLÉANS", "1429"),
            "formigny": ("FORMIGNY", "1450"), "castillon": ("CASTILLON", "1453")},
    subs={
        "l1": "Eduardo III de Inglaterra,|nieto de un rey francés,|reclamó Francia.",
        "l2": "Tres flechas por cada|tiro de ballesta.",
        "l3": "Carga tras carga,|la caballería francesa cayó.",
        "l4": "Puro barro.",
        "l5": "Y los caballeros|se estrellaron contra las|estacas de los arqueros.",
        "l6a": "Francia parecía|perdida…", "l6b": "…hasta Juana de Arco.",
        "l7": "Con unos 17 años,|levantó el sitio de Orléans|en nueve días.",
        "l8a": "Después, Francia se modernizó:|un ejército permanente…", "l8b": "…y sus gendarmes.",
        "l9": "Y los cañones de|los hermanos Bureau.",
        "l11": "En Francia, a Inglaterra|solo le quedó Calais.",
        "l12": "La campaña de la Guerra|de los Cien Años|ya se puede jugar.",
    },
    tags={"claim": "1337", "crecy": "26 DE AGOSTO DE 1346", "agincourt": "25 DE OCTUBRE DE 1415",
          "orleans": "29 DE ABRIL – 8 DE MAYO DE 1429", "formigny": "15 DE ABRIL DE 1450", "castillon": "17 DE JULIO DE 1453",
          "gameplay": "GAMEPLAY  ·  LA GUERRA DE LOS CIEN AÑOS"},
    tagline=["¿Usted de qué", "lado pelea?"]),
 "en": dict(
    hook=["116 YEARS", "OF WAR…", "OVER A", "CROWN."],
    places={"crecy": ("CRÉCY", "1346"), "agincourt": ("AGINCOURT", "1415"), "orleans": ("ORLÉANS", "1429"),
            "formigny": ("FORMIGNY", "1450"), "castillon": ("CASTILLON", "1453")},
    subs={
        "l1": "Edward III of England,|grandson of a French king,|claimed France.",
        "l2": "Three arrows for|every crossbow bolt.",
        "l3": "Charge after charge,|the French cavalry fell.",
        "l4": "Pure mud.",
        "l5": "And the knights|crashed into|the archers' stakes.",
        "l6a": "France seemed lost…", "l6b": "…until Joan of Arc.",
        "l7": "At about 17,|she lifted the siege|of Orléans in nine days.",
        "l8a": "Then France modernised:|a standing army…", "l8b": "…and its gendarmes.",
        "l9": "And the Bureau|brothers' guns.",
        "l11": "In France, England|kept only Calais.",
        "l12": "The Hundred Years' War|campaign is playable now.",
    },
    tags={"claim": "1337", "crecy": "26 AUGUST 1346", "agincourt": "25 OCTOBER 1415", "orleans": "29 APRIL – 8 MAY 1429",
          "formigny": "15 APRIL 1450", "castillon": "17 JULY 1453", "gameplay": "GAMEPLAY  ·  THE HUNDRED YEARS' WAR"},
    tagline=["Which side", "do you fight for?"]),
}
if __name__ == "__main__":
    lang = sys.argv[1]; spec = dict(T[lang]); spec["cta"] = CTA[lang]
    render(spec, sys.argv[2], sys.argv[3])
