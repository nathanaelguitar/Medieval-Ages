# Screenshots and App Preview: what was made, and how

Outputs (gitignored) are in `art/out/appstore/`:
- `screenshots/2868x1320/01..08_*.png`: **upload this set** (6.9" iPhone, landscape)
- `screenshots/2778x1284/`: 6.5" iPhone, only if ASC asks for it
- `screenshots/2622x1206/`: medium iPhone with Dynamic Island, only if ASC asks for it
- `contact_sheet_screenshots.jpg`: all eight at a glance
- `preview/medieval_ages_preview_1920x886.mp4` + `poster_frame_at_2.0s.png`
- `in_app_events/iae{1,2}_{card_1920x1080,details_1080x1920}.png`
- `frames/`: the raw captures the screenshots were built from; `clips/`: the raw preview clips

## Apple's specs used

- Screenshots ([spec](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications)):
  1–10 per size, .jpg/.png, "Images can't include alpha channels or transparencies". Landscape
  sizes: 6.9" 2868x1320 (also 2796x1290, 2736x1260); 6.5" 2778x1284 / 2688x1242; medium Dynamic
  Island 2622x1206 / 2556x1179. The app is iPhone-only (`TARGETED_DEVICE_FAMILY: "1"`), so no iPad set
  is needed. It's landscape-only (`UISupportedInterfaceOrientations` in `release/Info.plist`), so the
  screenshots are landscape.
- App Preview ([spec](https://developer.apple.com/help/app-store-connect/reference/app-information/app-preview-specifications)):
  1920x886 landscape for every current iPhone size; 15–30 s; ≤30 fps; H.264 10–12 Mbps, up to High
  Profile Level 4.0; stereo AAC 256 kbps at 44.1/48 kHz; ≤500 MB; poster frame defaults to 5 s.
- Content rules: Guideline 2.3.3 (show the app in use; more than half of screenshots must), 2.3.4
  (previews only from screen captures of the app; text overlays allowed), 2.3.8 + asset best
  practices (store assets must suit 4+, "avoid depictions of gore"), app previews page (no hands
  or devices, gameplay over cutscenes, dissolves and fades).

## The eight screenshots (product page order)

| # | File | Caption (headline / line) | Source capture |
|---|---|---|---|
| 1 | 01_command | COMMAND A MEDIEVAL ARMY / Real-time strategy, built for touch | `charge` t=2.0 s: both lines closing under their banners, before contact |
| 2 | 02_thumb | STEER IT WITH YOUR THUMB / One stick moves the whole army | `phone_army` t=3.0 s: full phone HUD, selected army, thumb stick |
| 3 | 03_village | BUILD A LIVING VILLAGE / Wood, food, gold and stone. Farms, mills, markets. | `village` t=7.5 s |
| 4 | 04_gate | HOLD THE GATE / Stone walls, gates and garrisoned towers | `gate` t=1.8 s: before the melee at the gate |
| 5 | 05_build | TAP, PLACE, BUILD / Every building is two taps away | `phone_build` t=5.6 s: full phone HUD, house being placed, House glowing in the build bar |
| 6 | 06_banners | MARCH UNDER YOUR BANNER / Men-at-arms and archers, company by company | `banners` t=3.5 s |
| 7 | 07_conquer | TAKE THEIR TOWN CENTER / Ten levels, from The Quiet Border to No Mercy | `victory` t=1.5 s: the army at the enemy Town Center |
| 8 | 08_levels | TEN LEVELS. NO ACCOUNT. / A narrated tutorial. Plays fully offline. | `title`: the title screen's level picker (the only non-gameplay frame, 1 of 8) |

Style: the game's own title type (Palatino, gold #e3c27a over cream) on the crest's night-blue,
with a gold hairline round the game screen. The caption has its own band and never covers the HUD
(Apple: "Don't let overlays or marketing visuals crowd out your app").

## How the frames were captured (reproducible)

`capture.py` (a copy of the pitch kit's capture with viewport flags) drives the committed game page
(`ios/WebGame`) in Playwright WebKit on the DGX Spark, with a fixed clock so every frame is
deterministic:

    # on the Spark, in ~/ma_appstore (capture.py, capture_init.py, scenes.py, run.sh,
    # pitch_scenes.py = art/source/pitch/scenes.py, promo_scenes.py = art/source/promo/scenes.py, WebGame/)
    ./run.sh fin charge -- --at 2.0 --png                     # 956x440 @3x = 2868x1320
    ./run.sh ss2 phone_army -- --at 3.0 --png --css "#__fing{display:none!important}"
    ./run.sh pv charge phone_army phone_build village gate banners victory -- --vw 960 --vh 443 --dpr 2 --tag pv
    # on the Mac
    python3 art/source/appstore/make_screens.py art/out/appstore/frames
    python3 art/source/appstore/make_preview.py art/out/appstore/clips art/out/appstore/clips/music_march.m4a

Fidelity notes (what differs from a live game):
- **Staged, not altered:** scenes place buildings and armies with the game's own functions and turn
  off the enemy AI, so the shot happens where the camera is. Everything you see is the game's
  renderer drawing its own simulation.
- **The phone layout is forced:** headless WebKit reports a mouse, which made the game switch to its
  desktop layout. The capture reports touch points and calls `setDesk(false)`, as an iPhone would.
- **The HUD is hidden in the camera shots** (1, 3, 4, 6, 7). Those shots also lose the floating
  damage numbers, which belong to the HUD layer. HUD shots (2, 5) show the full phone HUD,
  damage numbers included.
- **Kept from the pitch kit:** hit flashes are capped to a flicker, and the "++10" pickup label is
  shown as "+10" (a game bug; see launch_checklist.md §C.15). The x-ray unit silhouettes are back on.
- **No safe-area insets:** headless WebKit has none, so the HUD sits flush to the frame edges. On a
  real 6.9" iPhone in landscape, the resource bar, Select button and stick are inset to clear the
  Dynamic Island and the corners.
- **No touch dot** in the screenshots. The preview's HUD shots keep a white touch-point dot. 2.3.3
  names "an animated touch point" as an acceptable overlay.
- **No blood frames:** the combat stills are taken before the lines meet (Guideline 2.3.8).

## App Preview cut (`make_preview.py`)

| Shot | Clip | In → out | Caption |
|---|---|---|---|
| 1 | charge | 0.0 → 2.8 | COMMAND A MEDIEVAL ARMY |
| 2 | phone_army | 0.6 → 4.6 | STEER IT WITH YOUR THUMB |
| 3 | phone_build | 0.7 → 7.0 | none (the game's own prompts: "Drag across the map to select", "Placing House", "House complete") |
| 4 | village | 1.0 → 5.0 | BUILD A LIVING VILLAGE |
| 5 | gate | 0.0 → 3.4 | HOLD THE GATE |
| 6 | banners | 1.0 → 4.0 | MARCH UNDER YOUR BANNER |
| 7 | victory | 3.6 → 9.0 | TAKE THEIR TOWN CENTER, ending on the game's Victory card |

0.3 s dissolves; music: the game's battle march (`music_march.js`, decoded) from 21.5 s, loudness
normalized to about -16 LUFS with true peak ≤ -1.5 dBTP; no sound effects. **Poster frame: set
00:02 in ASC.**

Not used, on purpose: the FastH3/Veo cinematic shots from the promo shorts and the intro film (not
gameplay; Guideline 2.3.4), and the earlier `battle` clip (too much blood for a 4+ asset).
