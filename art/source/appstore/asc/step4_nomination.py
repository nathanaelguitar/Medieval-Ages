"""Step 4: DRAFT (never submitted) App Launch featuring nomination."""
import sys; sys.path.insert(0, '.')
from _asc import *
S = load_state()
terrs = [t['id'] for t in call('GET', '/v1/territories', limit=200)['data']]
body = {'data': {'type': 'nominations', 'attributes': {
    'name': field('nom.nom_name', 'featuring_nomination.md'), 'type': 'APP_LAUNCH', 'description': field('nom.nom_desc', 'featuring_nomination.md'), 'notes': field('nom.nom_details', 'featuring_nomination.md'),
    'publishStartDate': '2026-11-03T11:00:01Z', 'deviceFamilies': ['IPHONE'], 'locales': ['EN-US', 'EN-GB'],
    'supplementalMaterialsUris': ['https://testflight.apple.com/join/X7h3uXfW'], 'hasInAppEvents': False,
    'launchInSelectMarketsFirst': False, 'submitted': False, 'preOrderEnabled': False},
    'relationships': {'relatedApps': {'data': [{'type': 'apps', 'id': APP_ID}]},
                      'supportedTerritories': {'data': [{'type': 'territories', 'id': t} for t in terrs]}}}}
r = call('POST', '/v1/nominations', body)
print(json.dumps(r)[:1500])
if 'data' in r: S['nomination'] = r['data']['id']; save_state(S)
