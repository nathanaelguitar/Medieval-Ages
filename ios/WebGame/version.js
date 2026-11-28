/* window.OE_VERSION: the build id of this web bundle, and the build-version half of the multiplayer lobby fingerprint (mp.js MP.fingerprint,
   next to MP.HASH_LAYOUT, which covers the shape of PE_MP.hash). Both clients must report the same fingerprint or the host refuses to start:
   with no value an older build and a newer one pass the handshake and desync at the first checkpoint. Every shell ships this same folder (the
   iPhone and Mac apps, the Android APK, and web/deploy_pages.sh for the Pages build), so the string is identical on every device of a build and
   file:// needs no native hand-over. It is also the app version on telemetry, on referral installs, in the cloud-save envelope and in the save
   header. The value is MARKETING_VERSION.CURRENT_PROJECT_VERSION from release/project.yml, the two numbers release/README.md already says to
   bump for every upload; scripts/prerelease_check.py fails when they disagree. Dot-separated because referral-worker keeps only [\w.-] of a
   version, and 16 characters is the telemetry Worker's cap. */
window.OE_VERSION = '1.2.1.13';
