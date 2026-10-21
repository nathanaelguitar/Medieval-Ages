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
        "l1": "Rodrigo Díaz de Vivar,|caballero castellano,|nacido hacia 1043.",
        "l2": "Peleando para el rey Sancho II,|se ganó el nombre|de Campeador.",
        "l3": "Pero Alfonso VI|lo desterró en 1081.",
        "l4a": "Sin rey y sin tierra,|sirvió al rey moro|de Zaragoza…", "l4b": "…incluso contra cristianos.",
        "l5": "Lo llamarían el Cid:|del árabe, «señor».",
        "l6a": "En 1094|tomó Valencia…", "l6b": "…y la gobernó|como suya.",
        "l7": "Murió allí en 1099.",
        "l8a": "Cuenta la leyenda que Jimena|lo amarró a Babieca…", "l8b": "…y lo mandó al frente.",
        "l9": "Y los sitiadores|salieron corriendo.",
        "l10": "Lo cierto: Valencia|cayó tres años después.",
        "l11": "En nuestro juego,|usted arma su propio reino.",
    },
    tags={"vivar": "VIVAR, CASTILLA · HACIA 1043", "exile": "BURGOS · 1081 · EL DESTIERRO", "zaragoza": "ZARAGOZA · DÉCADA DE 1080",
          "valencia": "VALENCIA · 1094", "death": "VALENCIA · 10 DE JULIO DE 1099", "legend": "LA LEYENDA",
          "fall": "VALENCIA · 1102", "gameplay": "GAMEPLAY  ·  MEDIEVAL AGES"},
    tagline=["Arme su propio reino.", "¿Hasta dónde llegaría?"]),
 "en": dict(
    hook=["HE WON HIS", "LAST BATTLE…", "AFTER", "HE DIED."],
    places={"valencia": ("VALENCIA", "1094")},
    subs={
        "l1": "Rodrigo Díaz de Vivar,|a Castilian knight,|born around 1043.",
        "l2": "Fighting for King Sancho II,|he earned the name Campeador:|the champion.",
        "l3": "But Alfonso VI|exiled him in 1081.",
        "l4a": "With no king and no land,|he served the Muslim|king of Zaragoza…", "l4b": "…even against Christians.",
        "l5": "They would call him El Cid:|from the Arabic for \u201clord\u201d.",
        "l6a": "In 1094|he took Valencia…", "l6b": "…and ruled it|as his own.",
        "l7": "He died there in 1099.",
        "l8a": "The legend says Jimena|tied him to Babieca…", "l8b": "…and sent him to the front.",
        "l9": "And the besiegers ran.",
        "l10": "The truth: Valencia|fell three years later.",
        "l11": "In Medieval Ages,|you build your own kingdom.",
    },
    tags={"vivar": "VIVAR, CASTILE · c. 1043", "exile": "BURGOS · 1081 · EXILE", "zaragoza": "ZARAGOZA · THE 1080s",
          "valencia": "VALENCIA · 1094", "death": "VALENCIA · 10 JULY 1099", "legend": "THE LEGEND",
          "fall": "VALENCIA · 1102", "gameplay": "GAMEPLAY  ·  MEDIEVAL AGES"},
    tagline=["Build your own kingdom.", "How far would you go?"]),
}
if __name__ == "__main__":
    lang = sys.argv[1]; spec = dict(T[lang]); spec["cta"] = CTA[lang]
    render(spec, sys.argv[2], sys.argv[3])
