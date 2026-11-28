# App Store builds

The release project has two native hosts for the same `ios/WebGame` bundle:

- `MedievalAges` is the iPhone/iPad host.
- `MedievalAgesMac` is a native macOS AppKit/WebKit host. It uses a normal resizable Mac window,
  desktop cursor controls and keyboard shortcuts; it does not run in iPhone compatibility mode.

The web game and its 212 MB of assets are stored once and referenced through
`open-empire-mobile -> ../ios/WebGame`. There is no Git submodule and no duplicate game source.

## Generate and test

    cd release
    xcodegen

Open `MedievalAges.xcodeproj` and run the `MedievalAgesMac` scheme. The Mac target requires macOS
13 or later. Both targets use `com.nathanaelguitar.medievalages` so Apple can offer the iPhone and
Mac apps as one universal purchase.

Mac controls:

- Left click selects; drag a box to select multiple units.
- Right click issues the contextual move, gather, attack, build or rally order.
- Arrow keys or the screen edge pan. Trackpad scrolling pans the map.
- Pinch or Command/Ctrl+scroll zooms.
- The visible command grid keeps its AoE2 letter shortcuts.
- `Tab`/`Shift+Tab` cycle owned units and buildings.
- `K` selects the army, `L` looks at the selection, and `N` or `F2` gives the army an attack order.
- `?` or `F1` opens the complete controls card. The Game menu exposes Pause, Select Army,
  Look at Selection and Attack Nearest Enemy.

## iPhone and iPad archive

    xcodebuild -project MedievalAges.xcodeproj -scheme MedievalAges -configuration Release \
      -destination 'generic/platform=iOS' -archivePath /tmp/MA-ios.xcarchive archive
    xcodebuild -exportArchive -archivePath /tmp/MA-ios.xcarchive \
      -exportOptionsPlist ExportOptions.plist -exportPath /tmp/ipa
    xcrun altool --upload-app -f "/tmp/ipa/Medieval Ages.ipa" -t ios \
      --apiKey "$KEY_ID" --apiIssuer "$ISSUER"

Bump `CURRENT_PROJECT_VERSION` in `project.yml` for every upload, and copy the pair into
`ios/WebGame/version.js` (`window.OE_VERSION = '<MARKETING_VERSION>.<CURRENT_PROJECT_VERSION>'`).
That string is the build half of the multiplayer lobby fingerprint, so a bump that skips it lets an
old and a new client start a match and desync; `scripts/prerelease_check.sh` fails when the two
disagree. The iPhone profile is
`Medieval Ages App Store 2026-10-10`; it is created through the App Store Connect API because the
Xcode account path cannot sign that target here. The dev build in `build-ios/`
(`com.nathanaelguitar.openempire`) is a separate app on the phone.

## Mac archive

Before archiving, enable macOS for the existing App Store Connect app and create a Mac App Store
distribution provisioning profile for `com.nathanaelguitar.medievalages`. Keep Universal Purchase
enabled so customers who own the iPhone app receive the Mac app.

    xcodebuild -project MedievalAges.xcodeproj -scheme MedievalAgesMac -configuration Release \
      -destination 'generic/platform=macOS' -archivePath /tmp/MA-mac.xcarchive archive
    xcodebuild -exportArchive -archivePath /tmp/MA-mac.xcarchive \
      -exportOptionsPlist ExportOptionsMac.plist -exportPath /tmp/mac-pkg

Use an `ExportOptionsMac.plist` with `method = app-store-connect`, the App Store distribution
certificate and that Mac profile. Release builds use the checked-in
`Medieval Ages Mac App Store 2026-11-01` profile, the unified Apple Distribution certificate and
the Mac Installer Distribution certificate. Debug builds use automatic development signing.
