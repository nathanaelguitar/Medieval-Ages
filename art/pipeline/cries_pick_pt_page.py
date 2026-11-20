#!/usr/bin/env python3
"""Build the Portuguese voice picker (Artifact page + clips): python cries_pick_pt_page.py ART_DIR OUT_DIR.

ART_DIR = art/out (uses art/out/voice_pt).  Writes OUT_DIR/index.html (from art/source/cries_pick/picker_pt.tmpl.html), OUT_DIR/clips/*.wav
and OUT_DIR/manifest.json.  Picks are saved by the page in the db collection ``criespick_pt``, one doc per decision:
  * war cry cards  (doc id pt_cry_<n>, n = 1..9): choice custom1 | custom2 | local | local2 | want_gemini | none
  * every other clip (doc id pt_<voice>_<set>_<n>): choice keep | drop      (n = the bank file number soldier_pt_select_n.wav ...)
Charged cries (Gemini custom voice) get custom takes first, then the Chatterbox take as "Local take"; plain cries only have local takes.
"""
import hashlib, json, shutil, sys
from pathlib import Path

art, out = Path(sys.argv[1]), Path(sys.argv[2])
tmpl = Path(__file__).resolve().parent.parent / 'source/cries_pick/picker_pt.tmpl.html'
base = art / 'voice_pt'
game = base / 'game'

def md5(p): return hashlib.md5(Path(p).read_bytes()).hexdigest()

# same order and wording as PT_SOLDIER_LINES / PT_VILL_LINES in make_voices.py (display, English gloss)
CRIES = [("Portugal! Portugal!", "Portugal! Portugal! (the national cry)", True), ("São Jorge!", "Saint George! (Aljubarrota)", True),
         ("Pelo rei!", "For the king!", True), ("Por Portugal!", "For Portugal!", False),
         ("Aviz!", "Aviz! (the king's house, João I)", True), ("Avante!", "Forward!", False),
         ("Matai-os!", "Kill them!", False), ("Às armas!", "To arms!", False), ("Deus nos ajude!", "God help us!", True)]
SOLDIER_SELECT = [("Meu senhor!", "my lord!"), ("Pronto!", "ready!"), ("Senhor!", "lord!"), ("Mandai!", "command!")]
VILL = {"select": [("Senhor?", "lord?"), ("Que mandais?", "what do you command?"), ("Meu senhor?", "my lord?"), ("Sim?", "yes?")],
        "ack": [("Sim, senhor.", "yes, lord."), ("De bom grado.", "gladly."), ("Às vossas ordens.", "at your orders."),
                ("Assim farei, senhor.", "so I shall, lord."), ("Já vou.", "I am going."), ("Como mandais.", "as you command."),
                ("Agora mesmo, senhor.", "right now, lord."), ("Será feito.", "it shall be done.")],
        "work": [("Ao bosque.", "to the wood."), ("Vou cortar lenha.", "I go to cut wood."), ("Aos campos.", "to the fields.")]}
PER_LINE = {"select": 1, "ack": 2, "work": 1}

(out / 'clips').mkdir(parents=True, exist_ok=True)
def clip(src, name):
    shutil.copy(src, out / 'clips' / name); return 'clips/' + name
rel = lambda p: str(Path(p).relative_to(art.parent.parent))

inbank = {md5(f) for f in game.glob('soldier_pt_attack_*.wav')}
cards = []
for i, (text, en, charged) in enumerate(CRIES):
    c = dict(id=f'pt_cry_{i+1}', n=i + 1, text=text, en=en, charged=charged, options=[])
    cand = [(f'custom{k+1}', f'Custom voice, take {k+1}', base / 'gemini/custom' / f'soldier_pt_attack_{i}_g1{k}.wav') for k in range(2)] if charged else []
    cand.append(('local', 'Local take (Chatterbox)' if charged else 'Local take 1 (Chatterbox)', base / 'game_local_attack' / f'soldier_pt_attack_{2*i+1}.wav'))
    if not charged:
        cand.append(('local2', 'Local take 2 (Chatterbox)', base / 'game_local_attack' / f'soldier_pt_attack_{2*i+2}.wav'))
    for oid, label, f in cand:
        if f.exists():
            c['options'].append(dict(id=oid, label=label, file=clip(f, f'pt_cry_{i+1}_{oid}.wav'), src=rel(f), inBank=md5(f) in inbank))
    cards.append(c)

def listing(voice, kind, lines, per):
    out_lines = []
    for li, (text, en) in enumerate(lines):
        clips = []
        for k in range(per):
            n = li * per + k + 1
            f = game / f'{voice}_{kind}_{n}.wav'
            if f.exists():
                clips.append(dict(id=f'pt_{voice}_{kind}_{n}', name=f'{voice}_{kind}_{n}', file=clip(f, f'{voice}_{kind}_{n}.wav'), src=rel(f)))
        out_lines.append(dict(text=text, en=en, clips=clips))
    return out_lines

sets = [dict(key='soldier_pt_select', title='Soldiers: select', sub='What the Arcabuzeiro and soldiers say when tapped. Keep or Drop each clip.',
             lines=listing('soldier_pt', 'select', SOLDIER_SELECT, 1))]
for v, who in (('vill_m_pt', 'Male villagers'), ('vill_f_pt', 'Female villagers')):
    for kind in ('select', 'ack', 'work'):
        sets.append(dict(key=f'{v}_{kind}', title=f'{who}: {kind}', sub=f'{kind} lines. Keep or Drop each clip.', lines=listing(v, kind, VILL[kind], PER_LINE[kind])))

data = dict(sections=[dict(title='War cries (soldiers, attack)', sub='Charged cries (saint, king, country, house of Aviz) have custom-voice takes; the others are Chatterbox only. Takes marked "in the bank now" are what voice_pt plays today.', cards=cards)], sets=sets)
(out / 'index.html').write_text(tmpl.read_text().replace('/*DATA*/', json.dumps(data, ensure_ascii=False)))
(out / 'manifest.json').write_text(json.dumps(data, ensure_ascii=False, indent=1))
print(out, len(list((out / 'clips').glob('*'))), 'clips')
