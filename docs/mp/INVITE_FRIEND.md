# Inviting a friend to the multiplayer TestFlight beta (plain language)

Nothing here publishes anything. The owner approves, archives and uploads the build himself (see TESTFLIGHT_TEST_PLAN.md, "Build for approval").

## Before you invite anyone (owner, once)
1. The multiplayer build must be on TestFlight (an *internal* tester can use it as soon as processing finishes; an *external* tester needs Apple's beta review of that build first, usually a day).
2. The relay server must be deployed and `mp_base` set in the remote config, and `mp_realtime` turned on for the test (both are off by default; the game does not show the Multiplayer button without them). This is a separate approval: the relay agent's README has the steps.
3. Your friend needs an iPhone (iOS 16 or newer), the free TestFlight app from the App Store, and an email address that Apple knows (Apple ID).

## Invite steps
1. App Store Connect > Medieval Ages > TestFlight > External Testers (or Internal Testing).
2. Add your friend's email under the group (or send the group's public link: https://testflight.apple.com/join/X7h3uXfW). The public link works for anyone, so share it only with the friend.
3. Your friend taps the link on his iPhone, installs TestFlight if asked, taps **Accept** and **Install**. The app is called Medieval Ages.
4. Both of you open the game and make sure the build number in Settings (the gear) is the same. If it is not, one of you is on an older build: the lobby will refuse to start ("Your game versions differ").

## Playing the first match
1. You: **Multiplayer > Create private match**. A 6 character code appears. Tap **Copy invitation** and send it to your friend in Messages. (The invitation is the code plus a secret part: the whole text must be pasted, typing only the 6 characters will not work yet.)
2. Your friend: **Multiplayer > Join match**, paste the invitation, choose a civilization (it must differ from yours), tap **Join**.
3. Both see "Opponent connected". Your friend taps **Ready**, you tap **Start**.
4. A short "Preparing the battle" screen shows while your game is copied to his phone (about 10 KB). Then you both are on the same map, each commanding your own civilization at the same time.
5. The match ends when a Town Center falls or someone resigns (gear > Resign). Both phones show Victory or Defeat. **Back to menu** returns to the title.

## If something goes wrong
* Lost signal, locked the phone, switched Wi-Fi to cellular: the game pauses and shows a countdown ("Your opponent is away: 87 s"). Reopen the app within the countdown and the match continues. After the countdown the absent player forfeits.
* "Waiting for the slower device...": one phone is catching up; it clears by itself.
* A match that cannot start shows a message and **Back to menu**. Tell the owner the time and the code shown.
* Please do not share the code or the invitation publicly; it lets anyone join that match.

## What the game records
Nothing personal. The relay sees the room code, the commands of the match (a few bytes per second) and an anonymous random id for each phone; at the end one small, bucketed summary (duration, ping range, frame-rate range, number of reconnects) may be sent through the game's existing anonymous stats (the same setting as single-player: Settings > Share anonymous stats). No name, email, location or contacts.
