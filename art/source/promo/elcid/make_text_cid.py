#!/usr/bin/env python3
"""Text for "El Cid Campeador", ES (main) or EN (../hist_text.py layout). There is no El Cid campaign, so the end card
says "build your own kingdom", not "play the campaign".
Usage: make_text_cid.py es|en OUTDIR END_BG.png   (Mac: Palatino; END_BG = the c_valencia keyframe)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hist_text import render, CTA
T = {
 "es": dict(
    hook=["GANÓ SU ÚLTIMA", "BATALLA…", "DESPUÉS", "DE MUERTO."],
    places={"valencia": ("VALENCIA", "1094")},
    subs={
        "l1a": "Rodrigo Díaz de Vivar.", "l1b": "Un caballero castellano,|nacido hacia el año 1043.",
        "l2a": "Peleando para|el rey Sancho II,|se ganó un nombre:", "l2b": "el Campeador.",
        "l3": "Pero el nuevo rey,|Alfonso VI, lo desterró|en 1081.",
        "l4a": "Sin rey y sin tierra,|se volvió soldado|de fortuna…", "l4b": "…y sirvió al rey moro|de Zaragoza, incluso|contra cristianos.",
        "l5": "Con los años lo llamarían|el Cid: del árabe, «señor».",
        "l6a": "En 1094, tras casi|dos años de sitio,|tomó Valencia…", "l6b": "…y la gobernó|como suya.",
        "l7": "Murió allí,|en 1099.",
        "l8a": "Y aquí empieza|la leyenda:", "l8b": "Jimena lo armó, lo amarró|a su caballo, Babieca…|y lo mandó al frente.",
        "l9": "Al verlo, los sitiadores|salieron corriendo.",
        "l10a": "Eso cuenta la leyenda.", "l10b": "Lo cierto es que Valencia|cayó tres años después.",
        "l11a": "En nuestro juego,|usted arma su propio reino.", "l11b": "¿Hasta dónde llegaría?",
    },
    tags={"vivar": "VIVAR, CASTILLA · HACIA 1043", "exile": "BURGOS · 1081 · EL DESTIERRO", "zaragoza": "ZARAGOZA · DÉCADA DE 1080",
          "valencia": "VALENCIA · 1094", "death": "VALENCIA · 10 DE JULIO DE 1099", "legend": "LA LEYENDA",
          "fall": "VALENCIA · 1102", "gameplay": "GAMEPLAY  ·  MEDIEVAL AGES"},
    tagline=["Arme su propio reino.", "¿Hasta dónde llegaría?"]),
 "en": dict(
    hook=["HE WON HIS", "LAST BATTLE…", "AFTER", "HE DIED."],
    places={"valencia": ("VALENCIA", "1094")},
    subs={
        "l1a": "Rodrigo Díaz de Vivar.", "l1b": "A Castilian knight,|born around 1043.",
        "l2a": "Fighting for|King Sancho II,|he earned a name:", "l2b": "the Campeador,|the champion.",
        "l3": "But the new king,|Alfonso VI, sent him|into exile in 1081.",
        "l4a": "With no king and no land,|he became a soldier|of fortune…", "l4b": "…and served the Muslim|king of Zaragoza,|even against Christians.",
        "l5": "In time they would call him|El Cid: from the Arabic|for “lord”.",
        "l6a": "In 1094, after nearly|two years of siege,|he took Valencia…", "l6b": "…and ruled it|as his own.",
        "l7": "He died there,|in 1099.",
        "l8a": "And here|the legend begins:", "l8b": "Jimena armed his body,|tied it to his horse, Babieca…|and sent him to the front.",
        "l9": "At the sight of him,|the besiegers ran.",
        "l10a": "So the legend says.", "l10b": "The truth is, Valencia|fell three years later.",
        "l11a": "In Medieval Ages,|you build your own kingdom.", "l11b": "How far would you go?",
    },
    tags={"vivar": "VIVAR, CASTILE · c. 1043", "exile": "BURGOS · 1081 · EXILE", "zaragoza": "ZARAGOZA · THE 1080s",
          "valencia": "VALENCIA · 1094", "death": "VALENCIA · 10 JULY 1099", "legend": "THE LEGEND",
          "fall": "VALENCIA · 1102", "gameplay": "GAMEPLAY  ·  MEDIEVAL AGES"},
    tagline=["Build your own kingdom.", "How far would you go?"]),
}
if __name__ == "__main__":
    lang = sys.argv[1]; spec = dict(T[lang]); spec["cta"] = CTA[lang]
    render(spec, sys.argv[2], sys.argv[3])
