"""Step 2: Free price (USA base) + availability in all territories."""
import sys; sys.path.insert(0, '.')
from _asc import *
S = load_state()
pp = call('GET', f'/v1/apps/{APP_ID}/appPricePoints', **{'filter[territory]': 'USA', 'limit': 5})
free = [p for p in pp['data'] if p['attributes']['customerPrice'] in ('0', '0.0', '0.00')][0]['id']
body = {'data': {'type': 'appPriceSchedules', 'relationships': {
    'app': {'data': {'type': 'apps', 'id': APP_ID}},
    'baseTerritory': {'data': {'type': 'territories', 'id': 'USA'}},
    'manualPrices': {'data': [{'type': 'appPrices', 'id': '${price1}'}]}}},
    'included': [{'type': 'appPrices', 'id': '${price1}', 'attributes': {'startDate': None},
                  'relationships': {'appPricePoint': {'data': {'type': 'appPricePoints', 'id': free}}}}]}
print('price:', str(call('POST', '/v1/appPriceSchedules', body))[:500])

terrs = []
after = None
r = call('GET', '/v1/territories', limit=200)
terrs = [t['id'] for t in r['data']]
print(len(terrs), 'territories')
# availability v2: each territory availability is created inline
inc = []; rel = []
for i, t in enumerate(terrs):
    lid = '${t%d}' % i
    rel.append({'type': 'territoryAvailabilities', 'id': lid})
    inc.append({'type': 'territoryAvailabilities', 'id': lid, 'attributes': {'available': True},
                'relationships': {'territory': {'data': {'type': 'territories', 'id': t}}}})
body = {'data': {'type': 'appAvailabilities', 'attributes': {'availableInNewTerritories': True},
        'relationships': {'app': {'data': {'type': 'apps', 'id': APP_ID}}, 'territoryAvailabilities': {'data': rel}}},
        'included': inc}
r = call('POST', '/v2/appAvailabilities', body)
print('avail:', str(r)[:800])
