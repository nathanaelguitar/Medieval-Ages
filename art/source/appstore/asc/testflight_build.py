"""Ship a processed build to the external TestFlight group.

    python3 art/source/appstore/asc/testflight_build.py 5 "What to Test text"

Waits for build <number> of version 1.0 to finish processing, sets its What to Test (en-US), adds it to the
"External Testers" group and submits it for Beta App Review (a later build of an already-reviewed version is
usually auto-approved). Re-runnable: every step skips what is already done.
"""
import sys, time
from _asc import call, ok, APP_ID, attrs

num, whats_new = sys.argv[1], sys.argv[2]

build = None
for _ in range(90):                                   # up to ~45 min of processing
    r = ok(call('GET', '/v1/builds', **{'filter[app]': APP_ID, 'filter[version]': num, 'limit': 5}), 'builds')
    bs = attrs(r) or []
    if bs and bs[0].get('processingState') == 'VALID':
        build = bs[0]; break
    print('waiting:', bs[0].get('processingState') if bs else 'not visible yet', flush=True)
    time.sleep(30)
if not build:
    raise SystemExit('build never became VALID')
bid = build['id']
print('build', num, bid, 'VALID')

# export compliance: the app uses no non-exempt encryption (Info.plist may already say so)
if build.get('usesNonExemptEncryption') is None:
    print('encryption:', call('PATCH', f'/v1/builds/{bid}', {'data': {'type': 'builds', 'id': bid, 'attributes': {'usesNonExemptEncryption': False}}}).get('error', 'set'))

loc = attrs(ok(call('GET', f'/v1/builds/{bid}/betaBuildLocalizations'), 'locs')) or []
en = next((l for l in loc if l.get('locale') == 'en-US'), None)
if en:
    ok(call('PATCH', f'/v1/betaBuildLocalizations/{en["id"]}', {'data': {'type': 'betaBuildLocalizations', 'id': en['id'], 'attributes': {'whatsNew': whats_new}}}), 'whatsNew')
else:
    ok(call('POST', '/v1/betaBuildLocalizations', {'data': {'type': 'betaBuildLocalizations', 'attributes': {'locale': 'en-US', 'whatsNew': whats_new},
        'relationships': {'build': {'data': {'type': 'builds', 'id': bid}}}}}), 'whatsNew')
print('what to test set')

groups = attrs(ok(call('GET', f'/v1/apps/{APP_ID}/betaGroups'), 'groups')) or []
ext = next(g for g in groups if g.get('name') == 'External Testers')
r = call('POST', f'/v1/betaGroups/{ext["id"]}/relationships/builds', {'data': [{'type': 'builds', 'id': bid}]})
print('added to External Testers' if 'error' not in r else f'group: {r}')

r = call('POST', '/v1/betaAppReviewSubmissions', {'data': {'type': 'betaAppReviewSubmissions', 'relationships': {'build': {'data': {'type': 'builds', 'id': bid}}}}})
print('beta review:', 'submitted' if 'error' not in r else r.get('body', r)[:300])
st = call('GET', f'/v1/builds/{bid}/buildBetaDetail')
print('external state:', (attrs(st) or {}).get('externalBuildState'))
