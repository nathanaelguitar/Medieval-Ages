#!/usr/bin/env python3
"""Build the war-cry picker (Artifact page + clips): python cries_pick_page.py ART_DIR OUT_DIR.

ART_DIR = art/out. Writes OUT_DIR/index.html (from art/source/cries_pick/picker.tmpl.html) and OUT_DIR/clips/*.wav.
Same take set as the audition page: per cry the old local take plus the Gemini takes that were rendered.
Custom-voice takes (gemini/custom/{stem}_{i}_g10|g11.wav) come first as custom1/custom2; Charon is demoted for those cries.
Dropped/identical-before-after clips follow the audition: unchanged fixes are left out of the fixed section.
"""
import hashlib, json, shutil, sys
from pathlib import Path

art, out = Path(sys.argv[1]), Path(sys.argv[2])
tmpl = Path(__file__).resolve().parent.parent / 'source/cries_pick/picker.tmpl.html'

def md5(p): return hashlib.md5(Path(p).read_bytes()).hexdigest()

ES = [("¡Santiago!", "St James! (Spain's patron saint)"), ("¡Santiago y cierra, España!", "St James, and close in, Spain!"),
      ("¡A ellos!", "At them!"), ("¡Por el rey!", "For the king!"), ("¡Adelante!", "Forward!"),
      ("¡Matadlos!", "Kill them!"), ("¡A las armas!", "To arms!"), ("¡Dios nos ayude!", "God help us!")]
DE = [("Hie gut Kaiserlich!", "Here, good imperial! (the Emperor's side)"), ("Drauf, Brüder!", "Charge them, brothers!"),
      ("Haut sie nieder!", "Cut them down!"), ("Für den Kaiser!", "For the Emperor!"), ("Vorwärts!", "Forward!"),
      ("Stecht sie nieder!", "Stab them down!"), ("Zu den Waffen!", "To arms!"), ("Gott mit uns!", "God with us!"),
      ("Sassa!", "At them! (the Teutonic Knights' cry)")]
LANGS = [
    ('es', 'Spanish soldiers', ES, 'soldier_es_attack', [
        ('charon38', 'Charon (Gemini 3.8 Flash-Lite)', 'gemini/audition/soldier_es_attack_{i}_CharonLt.wav'),
        ('design38f', 'Designed Castilian voice (3.8 Flash)', 'gemini/audition/soldier_es_attack_{i}_g.wav'),
        ('design38l', 'Designed Castilian voice (3.8 Flash-Lite)', 'gemini/audition/soldier_es_attack_{i}_l.wav')]),
    ('de', 'German soldiers', DE, 'soldier_de_attack', [
        ('charon25', 'Charon (Gemini 2.5 Flash)', 'gemini/audition/soldier_de_attack_{i}_CharonFl.wav'),
        ('charon38', 'Charon (Gemini 3.8 Flash)', 'gemini/audition/soldier_de_attack_{i}_Charon.wav')]),
]
(out / 'clips').mkdir(parents=True, exist_ok=True)
used = {}
def clip(src, name):
    shutil.copy(src, out / 'clips' / name); return 'clips/' + name

sections = []
for lang, title, cries, stem, opts in LANGS:
    base = art / f'voice_{lang}'
    ingame = {md5(f) for f in (base / 'game').glob(f'{stem}_*.wav')}
    cards = []
    for i, (text, en) in enumerate(cries):
        c = dict(id=f'{lang}_{i+1}', n=i + 1, text=text, en=en, lang=lang, options=[])
        custom = [(f'custom{k+1}', f'Custom voice, take {k+1}', base / 'gemini/custom' / f'{stem}_{i}_g1{k}.wav') for k in range(2)]
        custom = [x for x in custom if x[2].exists()]
        cand = custom + [('old', 'Old local take (Chatterbox)', base / 'game_local_attack' / f'{stem}_{2*i+1}.wav')]
        cand += [(o, l, base / p.format(i=i)) for o, l, p in opts]
        demote = bool(custom)   # cries with a custom take: Charon rows are folded away in the page
        for oid, label, f in cand:
            if not f.exists(): continue
            c['options'].append(dict(id=oid, label=label, file=clip(f, f'{lang}_{i+1}_{oid}.wav'),
                                     src=str(f.relative_to(art.parent.parent)), inGame=md5(f) in ingame,
                                     demoted=demote and oid.startswith('charon')))
        cards.append(c)
    sections.append(dict(lang=lang, title=title, cards=cards))
# Sassa! (Teutonic Knights): no old take, no Charon; only the custom takes (loop above yields exactly those)

fixed = []
for lang in ('es', 'de'):
    g = art / f'voice_{lang}' / 'game'
    for b in sorted((g / 'tails_orig').glob('*.wav')):
        a = g / b.name
        if not a.exists() or md5(a) == md5(b) or b.name == 'vill_m_de_ack_6.wav': continue
        fixed.append(dict(id=f'fixed_{b.stem}', name=b.name, lang=lang,
                          before=clip(b, f'before_{b.name}'), after=clip(a, f'after_{b.name}'),
                          src=str(a.relative_to(art.parent.parent))))
dropped = [dict(id=f'dropped_{f.stem}', name=f.name, lang='de', file=clip(f, f'dropped_{f.name}'),
                src=str(f.relative_to(art.parent.parent)))
           for f in sorted((art / 'voice_de/game/dropped').glob('*.wav'))]
data = dict(sections=sections, fixed=fixed, dropped=dropped)
(out / 'index.html').write_text(tmpl.read_text().replace('/*DATA*/', json.dumps(data, ensure_ascii=False)))
(out / 'manifest.json').write_text(json.dumps(data, ensure_ascii=False, indent=1))
print(out, len(list((out / 'clips').glob('*'))), 'clips')
