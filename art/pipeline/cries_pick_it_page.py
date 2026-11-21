#!/usr/bin/env python3
"""Build the Italian voice picker (Artifact page + clips): python cries_pick_pt_page.py ART_DIR OUT_DIR.

ART_DIR = art/out (uses art/out/voice_it).  Writes OUT_DIR/index.html (from art/source/cries_pick/picker_it.tmpl.html), OUT_DIR/clips/*.wav
and OUT_DIR/manifest.json.  Picks are saved by the page in the db collection ``criespick_it``, one doc per decision:
  * war cry cards  (doc id it_cry_<n>, n = 1..12): choice custom1 | custom2 | local | local2 | want_gemini | none
  * every other clip (doc id it_<voice>_<set>_<n>): choice keep | drop      (n = the bank file number soldier_it_select_n.wav ...)
Charged cries (Gemini custom voice) get custom takes first, then the Chatterbox take as "Local take"; plain cries only have local takes.
"""
import hashlib, json, shutil, sys
from pathlib import Path

art, out = Path(sys.argv[1]), Path(sys.argv[2])
tmpl = Path(__file__).resolve().parent.parent / 'source/cries_pick/picker_it.tmpl.html'
base = art / 'voice_it'
game = base / 'game'

def md5(p): return hashlib.md5(Path(p).read_bytes()).hexdigest()

# same order and wording as IT_SOLDIER_LINES / IT_VILL_LINES in make_voices.py (display, English gloss, charged = custom-voice takes exist)
CRIES = [("Avanti!", "Forward!", False), ("San Giorgio!", "Saint George! (patron of Genoa)", True),
         ("Per Genova!", "For Genoa!", True), ("Viva San Marco!", "Long live Saint Mark! (Venice)", True),
         ("Per la Repubblica!", "For the Republic!", True), ("Addosso!", "At them!", False),
         ("Ammazzateli!", "Kill them!", False), ("Alle armi!", "To arms!", False),
         ("Dio lo vuole!", "God wills it!", True), ("Dio ci aiuti!", "God help us!", True),
         ("Mira!", "Aim! (crossbowmen)", False), ("Scoccate!", "Loose! (crossbowmen)", False)]
SOLDIER_SELECT = [("Mio signore!", "my lord!"), ("Pronto!", "ready!"), ("Capitano!", "captain!"), ("Comandate!", "command!")]
VILL = {"select": [("Messere?", "lord?"), ("Che comandate?", "what do you command?"), ("Mio signore?", "my lord?"), ("Sì?", "yes?")],
        "ack": [("Sì, messere.", "yes, lord."), ("Volentieri.", "gladly."), ("Agli ordini vostri.", "at your orders."),
                ("Così farò, messere.", "so I shall, lord."), ("Vado subito.", "I am going."), ("Come comandate.", "as you command."),
                ("Subito, messere.", "right away, lord."), ("Sarà fatto.", "it shall be done.")],
        "work": [("Al bosco.", "to the wood."), ("Vado a tagliar legna.", "I go to cut wood."), ("Ai campi.", "to the fields.")]}
PER_LINE = {"select": 1, "ack": 2, "work": 1}

(out / 'clips').mkdir(parents=True, exist_ok=True)
def clip(src, name):
    shutil.copy(src, out / 'clips' / name); return 'clips/' + name
rel = lambda p: str(Path(p).relative_to(art.parent.parent))

# bank file numbers of the custom-voice takes of the charged cries (Gemini takes g10, g11); a take Whisper misheard was dropped to game/dropped/
BANK_CUSTOM = {1: (3, 4), 2: (5, 6), 3: (7, 8), 4: (9, 10), 8: (17, 18), 9: (19, 20)}
inbank = {md5(f) for f in game.glob('soldier_it_attack_*.wav')}
cards = []
for i, (text, en, charged) in enumerate(CRIES):
    c = dict(id=f'it_cry_{i+1}', n=i + 1, text=text, en=en, charged=charged, options=[])
    cand = [(f'custom{k+1}', f'Custom voice, take {k+1}', game / f'soldier_it_attack_{BANK_CUSTOM[i][k]}.wav') for k in range(2)] if charged else []   # finished (tail-fixed) bank clips
    cand.append(('local', 'Local take 1 (Chatterbox)', base / 'game_local_attack' / f'soldier_it_attack_{2*i+1}.wav'))
    cand.append(('local2', 'Local take 2 (Chatterbox)', base / 'game_local_attack' / f'soldier_it_attack_{2*i+2}.wav'))
    for oid, label, f in cand:
        if f.exists():
            c['options'].append(dict(id=oid, label=label, file=clip(f, f'it_cry_{i+1}_{oid}.wav'), src=rel(f), inBank=md5(f) in inbank))
    cards.append(c)

def listing(voice, kind, lines, per):
    out_lines = []
    for li, (text, en) in enumerate(lines):
        clips = []
        for k in range(per):
            n = li * per + k + 1
            f = game / f'{voice}_{kind}_{n}.wav'
            if f.exists():
                clips.append(dict(id=f'it_{voice}_{kind}_{n}', name=f'{voice}_{kind}_{n}', file=clip(f, f'{voice}_{kind}_{n}.wav'), src=rel(f)))
        out_lines.append(dict(text=text, en=en, clips=clips))
    return out_lines

sets = [dict(key='soldier_it_select', title='Soldiers: select', sub='What the Condottiero, the Genoese Crossbowman and soldiers say when tapped. Keep or Drop each clip.',
             lines=listing('soldier_it', 'select', SOLDIER_SELECT, 1))]
for v, who in (('vill_m_it', 'Male villagers'), ('vill_f_it', 'Female villagers')):
    for kind in ('select', 'ack', 'work'):
        sets.append(dict(key=f'{v}_{kind}', title=f'{who}: {kind}', sub=f'{kind} lines. Keep or Drop each clip.', lines=listing(v, kind, VILL[kind], PER_LINE[kind])))

data = dict(sections=[dict(title='War cries (soldiers, attack)', sub='Charged cries (saint, city, republic, God) have custom-voice takes AND the local Chatterbox take(s) side by side, so you can compare the accent; the others are Chatterbox only. Takes marked "in the bank now" are what voice_it plays today.', cards=cards)], sets=sets)
(out / 'index.html').write_text(tmpl.read_text().replace('/*DATA*/', json.dumps(data, ensure_ascii=False)))
(out / 'manifest.json').write_text(json.dumps(data, ensure_ascii=False, indent=1))
print(out, len(list((out / 'clips').glob('*'))), 'clips')
