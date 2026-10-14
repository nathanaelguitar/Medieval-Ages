"""Thin ASC API wrapper for Medieval Ages (reuses CanopyChat asc_lib auth; key stays outside the repo)."""
import sys, os, json
sys.path.insert(0, os.path.expanduser('~/Downloads/CanopyChat-AppStore-Draft/scripts'))
import asc_lib
from asc_lib import call
APP_ID = '6821430069'
def j(x): print(json.dumps(x, indent=1)[:6000])
VER = '82cf6c53-125b-4c24-88e4-98aabd7fffff'
INFO = '4ba458c4-d487-43da-9eb4-dedb1d59006d'
def attrs(r):
    if 'error' in r: return r
    d = r.get('data')
    if d is None: return None
    if isinstance(d, list): return [dict(id=x['id'], **x.get('attributes', {})) for x in d]
    return dict(id=d['id'], **d.get('attributes', {}))
def show(r): print(json.dumps(attrs(r), indent=1, ensure_ascii=False)[:5000])

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'state.json')
def load_state():
    try: return json.load(open(STATE_PATH))
    except Exception: return {}
def save_state(s): json.dump(s, open(STATE_PATH, 'w'), indent=1)
def ok(r, what=''):
    if isinstance(r, dict) and 'error' in r:
        raise SystemExit(f'FAILED {what}: {r["error"]} {r["body"]}')
    return r
APPSTORE = os.path.expanduser('~/Documents/Python/Medieval-Ages/art/source/appstore')
def field(name, src='metadata.md'):
    """Return the exact text of a '<!-- field: name -->' fenced block in metadata.md."""
    import re
    md = open(os.path.join(APPSTORE, src)).read()
    m = re.search(r'<!-- field: ' + re.escape(name) + r' -->\s*```\n(.*?)\n```', md, re.S)
    assert m, name
    return m.group(1)
