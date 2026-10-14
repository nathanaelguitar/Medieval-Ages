"""Read back every listing field from ASC and list what is still missing for review."""
import sys; sys.path.insert(0, '.')
from _asc import *
S = load_state(); gaps = []
def p(k, v): print(f'{k:34} {v}')
app = attrs(call('GET', f'/v1/apps/{APP_ID}')); p('app', f"{app['name']} / {app['bundleId']} / {app['primaryLocale']}")
p('contentRightsDeclaration', app['contentRightsDeclaration'])
if not app['contentRightsDeclaration']: gaps.append('Content Rights declaration (third-party content?) not set')
info = call('GET', f'/v1/appInfos/{INFO}', include='primaryCategory,primarySubcategoryOne,primarySubcategoryTwo,secondaryCategory')
ia = attrs(info); p('appStoreAgeRating', ia['appStoreAgeRating']); p('appInfo state', ia['state'])
rel = info['data']['relationships']
for k in ['primaryCategory', 'primarySubcategoryOne', 'primarySubcategoryTwo', 'secondaryCategory']:
    p(k, (rel[k].get('data') or {}).get('id'))
for l in attrs(call('GET', f'/v1/appInfos/{INFO}/appInfoLocalizations')):
    p(f"info[{l['locale']}] name", l['name']); p(f"info[{l['locale']}] subtitle", l['subtitle']); p(f"info[{l['locale']}] privacyPolicyUrl", l['privacyPolicyUrl'])
    if not l['privacyPolicyUrl']: gaps.append('privacy policy URL ' + l['locale'])
p('age rating (answers: see step1_info.py; GET not allowed by API)', ia['appStoreAgeRating'])
ver = attrs(call('GET', f'/v1/appStoreVersions/{VER}'))
for k in ['versionString', 'appStoreState', 'copyright', 'releaseType']: p('version.' + k, ver[k])
b = call('GET', f'/v1/appStoreVersions/{VER}/build'); p('build attached', (b.get('data') or {}).get('id') and attrs(b)['version'])
if not b.get('data'): gaps.append('no build attached to version 1.0')
for l in attrs(call('GET', f'/v1/appStoreVersions/{VER}/appStoreVersionLocalizations')):
    loc = l['locale']
    for k in ['keywords', 'promotionalText', 'supportUrl', 'marketingUrl', 'whatsNew']: p(f'ver[{loc}].{k}', l[k])
    p(f'ver[{loc}].description', f"{len(l['description'] or '')} chars: {(l['description'] or '')[:60]!r}...")
    sets = call('GET', f"/v1/appStoreVersionLocalizations/{l['id']}/appScreenshotSets")['data']
    for s in sets:
        shots = call('GET', f"/v1/appScreenshotSets/{s['id']}/appScreenshots")['data']
        p(f"shots[{loc}] {s['attributes']['screenshotDisplayType']}", ' '.join(f"{x['attributes']['fileName'][:2]}:{x['attributes']['assetDeliveryState']['state']}" for x in shots))
        if len(shots) != 8 or any(x['attributes']['assetDeliveryState']['state'] != 'COMPLETE' for x in shots): gaps.append(f'screenshots {loc} incomplete')
    if not sets: gaps.append(f'no screenshot set {loc}')
    ps = call('GET', f"/v1/appStoreVersionLocalizations/{l['id']}/appPreviewSets")['data']
    for s in ps:
        for x in call('GET', f"/v1/appPreviewSets/{s['id']}/appPreviews")['data']:
            a = x['attributes']; p(f"preview[{loc}] {s['attributes']['previewType']}", f"{a['fileName']} {a['videoDeliveryState']['state']} poster={a.get('previewFrameTimeCode')}")
            if a['videoDeliveryState']['state'] != 'COMPLETE': gaps.append(f'preview {loc} not COMPLETE yet')
    if not ps: gaps.append(f'no preview set {loc}')
rd = call('GET', f'/v1/appStoreVersions/{VER}/appStoreReviewDetail')
if rd.get('data'):
    a = attrs(rd); p('review contact', f"{a['contactFirstName']} {a['contactLastName']} {a['contactEmail']} {a['contactPhone']}"); p('review demoAccountRequired', a['demoAccountRequired']); p('review notes', (a['notes'] or '')[:80] + '...')
else: gaps.append('App Review information not created (contactPhone is required by ASC)')
ps_ = call('GET', f'/v1/appPriceSchedules/{APP_ID}/manualPrices', include='appPricePoint')
p('price (manualPrices)', [x['attributes'].get('customerPrice') for x in ps_.get('included', [])] or ps_)
ta = call('GET', f'/v2/appAvailabilities/{APP_ID}/territoryAvailabilities', limit=200)['data']
p('availability', f"{sum(1 for x in ta if x['attributes']['available'])}/{len(ta)} territories")
n = call('GET', f"/v1/nominations/{S['nomination']}"); p('nomination', f"{S['nomination']} state={n['data']['attributes']['state']} publishStart={n['data']['attributes']['publishStartDate']}")
gaps += ['App Privacy label ("Data Not Collected"): no public API, set in ASC web UI (App Privacy > Get Started > No data collected > Publish)']
print('\nSTILL MISSING / TODO:'); [print(' -', g) for g in gaps]
