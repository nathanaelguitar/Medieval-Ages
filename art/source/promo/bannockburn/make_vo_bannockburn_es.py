#!/usr/bin/env python3
"""Spanish (neutral Latin American) narration for the Bannockburn short: exactly the Wallace ES method
(../wallace/make_vo_wallace_es.py: Chatterbox Multilingual, language_id="es", the EN narrator's grave reference,
seseo by spelling, Whisper large-v3 match, phones_es.py IPA check for zero [θ] and no English-accent phones, pitch
and pace ranking, TEMPO 1.05); only the lines, the name respellings and the phrasing pauses differ.

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/wallace/{make_vo_wallace_es.py,phones_es.py} \
        art/source/promo/bannockburn/make_vo_bannockburn_es.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_bannockburn_es.py gen out_bannockburn_es --takes 6'
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_bannockburn_es.py asr out_bannockburn_es'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_bannockburn_es.py pick out_bannockburn_es'
    rsync -a spark:~/voice/out_bannockburn_es/ art/out/promo/bannockburn/vox_es/

Lines: the EN script (script.md) in natural Latin American Spanish. l11 changed with the facts: the banner picker is
live on the site now, so "Next update: choose your banner" becomes "Y en el juego, ya puedes elegir tu bandera."
Second pass (after the first pick): l3 was "superaba al de Bruce dos, tal vez tres a uno", which Whisper heard as "Bruce
II", so it was rephrased; every l9 take with "independencia" showed a [θ] in the "-ncia", so l9 says "reino independiente".
Names as a Latin American narrator says them: Bánokbern, Stírling, Brus, Jénri de Bún (de Bohun, said "de Boon").
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_vo_wallace_es as W

W.LINES_ES = {
    "l1": "Bannockburn... mil trescientos catorce.",
    "l2": "Eduardo Segundo marchó al norte para socorrer el castillo de Stirling.",
    "l3": "Su ejército era dos, tal vez tres veces más grande que el de Bruce.",
    "l4": "Primer día. Henry de Bohun vio al rey escocés... y cargó.",
    "l5": "Bruce esquivó la lanza... y levantó el hacha.",
    "l6": "Segundo día. Los escoceses no esperaron. Sus lanceros atacaron.",
    "l7": "Muros de lanzas empujaron a los caballeros hacia el terreno pantanoso entre los arroyos.",
    "l8": "Los ingleses se desbandaron. Eduardo huyó del campo de batalla.",
    "l9": "La guerra siguió. En mil trescientos veintiocho, Inglaterra reconoció a Escocia como reino independiente.",
    "l10": "Así que sí... Inglaterra sí podía perder así.",
    "l11": "Y en el juego, ya puedes elegir tu bandera.",
    "l12": "¿León azul... o tres leones?",
}
W.NAMES = [("Bannockburn", "Bánokbern"), ("Stirling", "Stírling"), ("Henry de Bohun", "Jénri de Bún"), ("Bruce", "Brus")]
W.DIGITS = [("mil trescientos catorce", "1314"), ("mil trescientos veintiocho", "1328"), ("Eduardo Segundo", "Eduardo II")]
W.LINES = {k: (W.tts(v), W.gloss(v)) for k, v in W.LINES_ES.items()}
W.PIN = {"l2": ("grave", 0, True)}   # the 4.2 s take (the top-ranked one ran 5.2 s and left e_host too short to cover it)
W.HOOK_GRID = W.GRID
# the written "..." pauses: open them to at least this long (s), at the gap nearest this fraction of the take
W.FINISH = {"l1": 0.35, "l4": 0.30, "l5": 0.30, "l10": 0.35, "l12": 0.30}
W.GAP_AT = {"l1": 1 / 3, "l4": 8 / 10, "l5": 4 / 7, "l10": 3 / 8, "l12": 2 / 5}

if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    takes = int(sys.argv[sys.argv.index("--takes") + 1]) if "--takes" in sys.argv else 4
    {"gen": lambda: W.gen(out, takes), "asr": lambda: W.asr(out), "pick": lambda: W.pick(out)}[mode]()
