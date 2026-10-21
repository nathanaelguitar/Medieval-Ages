#!/usr/bin/env python3
"""Text for "Wallace: what came after the legend", ES (lead) or EN (../hist_text.py layout).
Usage: make_text_w2.py es|en OUTDIR END_BG.png   (Mac: Palatino; END_BG = the b_dawn keyframe)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hist_text import render, CTA
T = {
 "es": dict(
    hook=["TODOS CONOCEN", "LA LEYENDA.", "¿Y LO QUE", "VINO DESPUÉS?"],
    places={"stirling": ("PUENTE|DE STIRLING", "1297"), "falkirk": ("FALKIRK", "1298"), "london": ("LONDRES", "1305"),
            "bannockburn": ("BANNOCKBURN", "1314")},
    subs={
        "l1a": "En 1297, William Wallace,|de la pequeña|nobleza escocesa,", "l1b": "se levantó|contra Inglaterra.",
        "l2": "Tan angosto, que solo|cabían dos jinetes|a la vez.",
        "l3a": "Wallace y Andrew Moray|esperaron…", "l3b": "…hasta que cruzó|la vanguardia inglesa.",
        "l4a": "Y ahí sí,|se les fueron encima.", "l4b": "Los que cruzaron|quedaron atrapados|contra el río.",
        "l5": "Eduardo I,|en persona.",
        "l6": "Los schiltrons,|muros de lanzas,|aguantaron la carga|de los caballeros ingleses.",
        "l7a": "Pero las flechas|los fueron abriendo…", "l7b": "…hasta que los muros|se rompieron.",
        "l8a": "Siete años después,", "l8b": "un caballero escocés|lo entregó a los ingleses.",
        "l9a": "Lo juzgaron en Londres|por traición…", "l9b": "…y lo ejecutaron|ese mismo día.",
        "l10a": "Lo que él empezó,|Roberto Bruce lo terminó:", "l10b": "Bannockburn, 1314.",
        "l11": "La campaña de Escocia|ya se puede jugar.",
    },
    tags={"stirling": "11 DE SEPTIEMBRE DE 1297", "falkirk": "22 DE JULIO DE 1298", "london": "23 DE AGOSTO DE 1305",
          "bannockburn": "24 DE JUNIO DE 1314", "taken": "ROBROYSTON · AGOSTO DE 1305",
          "gameplay": "GAMEPLAY  ·  LA CAMPAÑA DE ESCOCIA"},
    tagline=["¿Será que usted sí", "cambia la historia?"]),
 "en": dict(
    hook=["EVERYONE KNOWS", "THE LEGEND.", "BUT WHAT", "CAME AFTER?"],
    places={"stirling": ("STIRLING|BRIDGE", "1297"), "falkirk": ("FALKIRK", "1298"), "london": ("LONDON", "1305"),
            "bannockburn": ("BANNOCKBURN", "1314")},
    subs={
        "l1a": "In 1297, William Wallace,|of Scotland's|lesser nobility,", "l1b": "rose against England.",
        "l2": "So narrow, only|two horsemen could|cross side by side.",
        "l3a": "Wallace and Andrew Moray|waited…", "l3b": "…until the English|vanguard was across.",
        "l4a": "Then they struck.", "l4b": "The men who had crossed|were trapped|against the river.",
        "l5": "Edward I,|in person.",
        "l6": "The schiltrons,|walls of spears,|held against|the English knights.",
        "l7a": "But the arrows|tore them open…", "l7b": "…until the walls broke.",
        "l8a": "Seven years later,", "l8b": "a Scottish knight handed him|to the English.",
        "l9a": "He was tried in London|for treason…", "l9b": "…and executed|that same day.",
        "l10a": "What he started,|Robert the Bruce finished:", "l10b": "Bannockburn, 1314.",
        "l11": "The Scottish campaign|is playable now.",
    },
    tags={"stirling": "11 SEPTEMBER 1297", "falkirk": "22 JULY 1298", "london": "23 AUGUST 1305",
          "bannockburn": "24 JUNE 1314", "taken": "ROBROYSTON · AUGUST 1305",
          "gameplay": "GAMEPLAY  ·  THE SCOTTISH CAMPAIGN"},
    tagline=["Could you", "change history?"]),
}
if __name__ == "__main__":
    lang = sys.argv[1]; spec = dict(T[lang]); spec["cta"] = CTA[lang]
    render(spec, sys.argv[2], sys.argv[3])
