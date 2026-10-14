"""Step 3: screenshots (6.9", landscape) + app preview for each version localization. Usage: step3_media.py [shots|preview|poll]"""
import sys, glob, hashlib, urllib.request, time; sys.path.insert(0, '.')
from _asc import *
OUT = os.path.expanduser('~/Documents/Python/Medieval-Ages/art/out/appstore')
S = load_state()

def put_ops(ops, data):
    for op in ops:
        chunk = data[op['offset']:op['offset'] + op['length']]
        req = urllib.request.Request(op['url'], data=chunk, method=op['method'])
        for h in op['requestHeaders']: req.add_header(h['name'], h['value'])
        with urllib.request.urlopen(req, timeout=300) as r: assert r.status < 300, r.status

def upload_asset(kind, set_id, path, extra_attrs=None):
    """kind: 'appScreenshots' or 'appPreviews'"""
    data = open(path, 'rb').read()
    rel = 'appScreenshotSet' if kind == 'appScreenshots' else 'appPreviewSet'
    settype = 'appScreenshotSets' if kind == 'appScreenshots' else 'appPreviewSets'
    attrs_ = {'fileName': os.path.basename(path), 'fileSize': len(data)}
    if kind == 'appPreviews': attrs_['mimeType'] = 'video/mp4'
    attrs_.update(extra_attrs or {})
    r = ok(call('POST', '/v1/' + kind, {'data': {'type': kind, 'attributes': attrs_,
        'relationships': {rel: {'data': {'type': settype, 'id': set_id}}}}}), 'reserve ' + path)
    aid = r['data']['id']
    put_ops(r['data']['attributes']['uploadOperations'], data)
    patch = {'uploaded': True, 'sourceFileChecksum': hashlib.md5(data).hexdigest()}
    if kind == 'appPreviews' and extra_attrs and 'previewFrameTimeCode' in extra_attrs:
        patch['previewFrameTimeCode'] = extra_attrs['previewFrameTimeCode']
    ok(call('PATCH', f'/v1/{kind}/{aid}', {'data': {'type': kind, 'id': aid, 'attributes': patch}}), 'commit ' + path)
    return aid

def get_set(kind_set, rel_path, display_key, display_val, loc_id):
    res = 'appScreenshotSets' if kind_set == 'shot' else 'appPreviewSets'
    r = ok(call('GET', f'/v1/appStoreVersionLocalizations/{loc_id}/{res}'), 'list sets')
    for s in r['data']:
        if s['attributes'][display_key] == display_val: return s['id']
    r = ok(call('POST', '/v1/' + res, {'data': {'type': res, 'attributes': {display_key: display_val},
        'relationships': {'appStoreVersionLocalization': {'data': {'type': 'appStoreVersionLocalizations', 'id': loc_id}}}}}), 'create set')
    return r['data']['id']

SHOT_TYPE = os.environ.get('SHOT_TYPE', 'APP_IPHONE_67')
PREV_TYPE = os.environ.get('PREV_TYPE', 'IPHONE_67')
mode = sys.argv[1]
for loc, loc_id in S['verLoc'].items():
    if mode == 'shots':
        sid = get_set('shot', None, 'screenshotDisplayType', SHOT_TYPE, loc_id)
        have = ok(call('GET', f'/v1/appScreenshotSets/{sid}/appScreenshots'))['data']
        if have: print(loc, 'screenshots already present', len(have)); continue
        ids = [upload_asset('appScreenshots', sid, p) for p in sorted(glob.glob(f'{OUT}/screenshots/2868x1320/*.png'))]
        S.setdefault('shots', {})[loc] = {'set': sid, 'ids': ids}; save_state(S); print(loc, 'shots uploaded', len(ids))
    elif mode == 'preview':
        sid = get_set('prev', None, 'previewType', PREV_TYPE, loc_id)
        have = ok(call('GET', f'/v1/appPreviewSets/{sid}/appPreviews'))['data']
        if have: print(loc, 'preview already present'); continue
        aid = upload_asset('appPreviews', sid, f'{OUT}/preview/medieval_ages_preview_1920x886.mp4', {'previewFrameTimeCode': '00:00:02:00'})
        S.setdefault('previews', {})[loc] = {'set': sid, 'id': aid}; save_state(S); print(loc, 'preview uploaded', aid)
if mode == 'poll':
    for loc in S['verLoc']:
        for k, v in S.get('shots', {}).get(loc, {}).get('ids', []) and [('shots', S['shots'][loc])] or []:
            pass
    for loc, d in S.get('shots', {}).items():
        for aid in d['ids']:
            a = attrs(call('GET', f'/v1/appScreenshots/{aid}'))
            print(loc, 'shot', a['fileName'], a['assetDeliveryState']['state'], a['assetDeliveryState'].get('errors') or '')
    for loc, d in S.get('previews', {}).items():
        a = attrs(call('GET', f'/v1/appPreviews/{d["id"]}'))
        print(loc, 'preview', a['fileName'], a['videoDeliveryState']['state'], a['videoDeliveryState'].get('errors') or '', 'frame', a.get('previewFrameTimeCode'))
