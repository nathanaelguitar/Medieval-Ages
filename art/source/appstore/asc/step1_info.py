"""Step 1: app info (categories, names, subtitles, privacy URL), age rating, version attrs, version localizations, review detail."""
import sys; sys.path.insert(0, '.')
from _asc import *
S = load_state()
PRIV = 'https://nathanaelguitar.github.io/Medieval-Ages/privacy.html'
SUPPORT = 'https://nathanaelguitar.github.io/Medieval-Ages/support.html'
MKT = 'https://nathanaelguitar.github.io/Medieval-Ages/'

# categories (Games > Strategy, Simulation as the two Games subcategories)
ok(call('PATCH', f'/v1/appInfos/{INFO}', {'data': {'type': 'appInfos', 'id': INFO, 'relationships': {
    'primaryCategory': {'data': {'type': 'appCategories', 'id': 'GAMES'}},
    'primarySubcategoryOne': {'data': {'type': 'appCategories', 'id': 'GAMES_STRATEGY'}},
    'primarySubcategoryTwo': {'data': {'type': 'appCategories', 'id': 'GAMES_SIMULATION'}}}}}), 'categories')

# appInfo localizations
locs = {a['locale']: a['id'] for a in attrs(call('GET', f'/v1/appInfos/{INFO}/appInfoLocalizations'))}
ok(call('PATCH', f'/v1/appInfoLocalizations/{locs["en-US"]}', {'data': {'type': 'appInfoLocalizations', 'id': locs['en-US'],
    'attributes': {'name': field('en-US.name'), 'subtitle': field('en-US.subtitle'), 'privacyPolicyUrl': PRIV}}}), 'info en-US')
if 'en-GB' not in locs:
    r = ok(call('POST', '/v1/appInfoLocalizations', {'data': {'type': 'appInfoLocalizations',
        'attributes': {'locale': 'en-GB', 'name': field('en-GB.name'), 'subtitle': field('en-GB.subtitle'), 'privacyPolicyUrl': PRIV},
        'relationships': {'appInfo': {'data': {'type': 'appInfos', 'id': INFO}}}}}), 'info en-GB')
    locs['en-GB'] = r['data']['id']
else:
    ok(call('PATCH', f'/v1/appInfoLocalizations/{locs["en-GB"]}', {'data': {'type': 'appInfoLocalizations', 'id': locs['en-GB'],
        'attributes': {'name': field('en-GB.name'), 'subtitle': field('en-GB.subtitle'), 'privacyPolicyUrl': PRIV}}}), 'info en-GB')
S['appInfoLoc'] = locs

# age rating (one call, every field)
N, I, F = 'NONE', 'INFREQUENT_OR_MILD', 'FREQUENT_OR_INTENSE'
age = {'advertising': False, 'gambling': False, 'lootBox': False, 'messagingAndChat': False, 'parentalControls': False,
       'ageAssurance': False, 'unrestrictedWebAccess': False, 'userGeneratedContent': False,
       'healthOrWellnessTopics': False, 'socialMedia': False, 'contests': N, 'gamblingSimulated': N,
       'alcoholTobaccoOrDrugUseOrReferences': N, 'horrorOrFearThemes': N, 'medicalOrTreatmentInformation': N,
       'profanityOrCrudeHumor': N, 'sexualContentGraphicAndNudity': N, 'sexualContentOrNudity': N,
       'matureOrSuggestiveThemes': I, 'violenceCartoonOrFantasy': N, 'violenceRealistic': I,
       'violenceRealisticProlongedGraphicOrSadistic': N, 'gunsOrOtherWeapons': F}
r = call('PATCH', f'/v1/ageRatingDeclarations/{INFO}', {'data': {'type': 'ageRatingDeclarations', 'id': INFO, 'attributes': age}})
print('age PATCH:', str(r)[:1500])

# version attrs
ok(call('PATCH', f'/v1/appStoreVersions/{VER}', {'data': {'type': 'appStoreVersions', 'id': VER,
    'attributes': {'copyright': '2026 Nathanael Gill', 'releaseType': 'MANUAL'}}}), 'version attrs')

# version localizations
vl = {a['locale']: a['id'] for a in attrs(call('GET', f'/v1/appStoreVersions/{VER}/appStoreVersionLocalizations'))}
desc_us = field('en-US.description')
desc_gb = desc_us   # kept identical: the game itself says "Town Center"
us = {'description': desc_us, 'keywords': field('en-US.keywords'), 'promotionalText': field('en-US.promo'),
      'supportUrl': SUPPORT, 'marketingUrl': MKT}
gb = {'description': desc_gb, 'keywords': field('en-GB.keywords'), 'promotionalText': field('en-GB.promo'),
      'supportUrl': SUPPORT, 'marketingUrl': MKT}
ok(call('PATCH', f'/v1/appStoreVersionLocalizations/{vl["en-US"]}', {'data': {'type': 'appStoreVersionLocalizations', 'id': vl['en-US'], 'attributes': us}}), 'ver en-US')
if 'en-GB' not in vl:
    r = ok(call('POST', '/v1/appStoreVersionLocalizations', {'data': {'type': 'appStoreVersionLocalizations',
        'attributes': dict(gb, locale='en-GB'),
        'relationships': {'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': VER}}}}}), 'ver en-GB')
    vl['en-GB'] = r['data']['id']
else:
    ok(call('PATCH', f'/v1/appStoreVersionLocalizations/{vl["en-GB"]}', {'data': {'type': 'appStoreVersionLocalizations', 'id': vl['en-GB'], 'attributes': gb}}), 'ver en-GB')
S['verLoc'] = vl

# review detail
NOTES = ("Medieval Ages is an offline, single-player real-time strategy game. There is no account, no sign-in, no network access, "
 "no ads and no in-app purchases; all content is bundled in the app.\n\n"
 "How to start: launch the app, wait for the title screen, then tap Begin to start level 1. A narrated tutorial runs over the live game and can be "
 "replayed any time from the menu. A thumb stick (bottom left) moves the selected troops or pans the camera; tap Select and drag to box-select; tap a glowing build button, then tap the map to place a building.\n\n"
 "The short intro film plays on the first launch only (tap to skip on later launches).")
rd = {'contactFirstName': 'Nathanael', 'contactLastName': 'Gill', 'contactEmail': 'consulting.nathanael@gmail.com',
      'demoAccountRequired': False, 'notes': NOTES}
if os.environ.get('REVIEW_PHONE'): rd['contactPhone'] = os.environ['REVIEW_PHONE']   # E.164, e.g. "+1 555 555 5555"; ASC requires it
cur = call('GET', f'/v1/appStoreVersions/{VER}/appStoreReviewDetail')
if cur.get('data'):
    rid = cur['data']['id']
    ok(call('PATCH', f'/v1/appStoreReviewDetails/{rid}', {'data': {'type': 'appStoreReviewDetails', 'id': rid, 'attributes': rd}}), 'review detail')
elif 'contactPhone' not in rd:
    print('REVIEW DETAIL NOT CREATED: ASC requires contactPhone (set REVIEW_PHONE="+<country> <number>" and re-run)'); rid = None
else:
    r = ok(call('POST', '/v1/appStoreReviewDetails', {'data': {'type': 'appStoreReviewDetails', 'attributes': rd,
        'relationships': {'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': VER}}}}}), 'review detail')
    rid = r['data']['id']
S['reviewDetail'] = rid
save_state(S); print(json.dumps(S, indent=1))
