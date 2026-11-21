# Medieval Ages — Player Retention, Notifications & Referral System (owner brief, 2026-11-21, drafted with GPT)

Source of truth for this work, kept close to the owner's wording.

**Goal.** Turn existing downloads into returning players, encourage organic growth, and prepare the game for future multiplayer and paid civilization DLCs. About 1,000 iPhone downloads, 5% Day 1 retention. v1.1 addresses onboarding, removes the mandatory 40-second cinematic, adds telemetry and player feedback. **Do not disrupt or resubmit v1.1**; build these for a subsequent release.

## 1. Notifications and email subscriptions
Optional. Subscribe by email; push on iOS and Android using existing infrastructure where possible; preferences in Settings; notify only about major civilization DLCs, new campaigns, multiplayer availability and significant content (no minor patches); unsubscribe and opt-out; consent flows, privacy disclosures, platform-compliant permissions. Lightweight: **no account or email required to play.**

## 2. Native App Store reviews (iOS and Android)
Ask at natural moments (after a battle or campaign), never interrupt gameplay, never condition rewards on a review / positive rating / changing a rating, respect platform rate limits and suppression, keep private feedback separate from public reviews.

## 3. Recruit Your Army (referral program), initially DISABLED until backend and rewards are ready
Invite five new players who download and complete their first match, unlock a civilization DLC free. Unique code/link per player; native share sheet and copy link; track legitimate verified referrals; count only new players who start AND complete a match; prevent self-referrals, duplicate rewards, abuse; show progress (3/5 recruits); rewards configurable (future DLCs or royal cosmetics); entitlements granted permanently and authoritatively; ensure compatibility with Apple and Google policies before enabling; do not use raw install counts as sole proof. If accurate attribution needs a backend / account system / deferred deep links that do not exist, identify and implement the smallest viable foundation. Do not fake verification with client-only local storage.

## 4. Telemetry (privacy-compliant, integrated with the v1.1 telemetry system)
First launch and return sessions; campaign/skirmish selection; first match started and completed; review prompt displayed; newsletter subscription; push permission granted or declined; referral link shared; referral verified; DLC reward earned and redeemed. No unnecessary personal information.

## 5. Future monetization compatibility
Paid civilization DLCs, persistent player-controlled king units, premium king customization, legendary historical relics, a potential royal auction house. Currency distinction is intentional:
- **Gold:** earned through regular gameplay.
- **Silver:** purchased with real money for premium aesthetics and relics.
- **Civilization DLC:** purchased separately or unlocked through verified promotional referrals.
**No** gold-to-silver conversion, **no** silver gameplay rewards, **no** combat advantages through these systems. Do not implement the auction house, relic store or full multiplayer in this task.

## 6. Implementation requirements
1. Inspect the repo, architecture, telemetry, deployment configs and platform integrations before modifying anything.
2. Reuse existing infrastructure; avoid unnecessary third-party dependencies.
3. Core RTS stays functional offline wherever it does today.
4. New features optional, no friction at first launch.
5. Verify CURRENT Apple App Store and Google Play policies on reviews, referrals, notifications, virtual currency and DLC entitlements.
6. Functional code, tests and any DB migrations (no placeholders presented as completed features).
7. Test browser, iOS and Android integration paths as far as the environment permits.
8. Check the known **Mac intro regression** (the Mac view reportedly references a deleted cinematic file); fix it if reproducible, without disturbing other builds.
9. Update privacy disclosures and documentation when required.
10. **Do not publish, submit or release anything without the owner's approval.**

Deliverables: working implementation of feasible features; configurable referral and reward rules; relevant UI and Settings integration; tests and validation results; summary of changed files; missing credentials/services/infrastructure for production; store-policy blockers.
Priorities: player re-engagement first, authentic reviews second, referral infrastructure third. Mobile-first, simple, consistent with the game; no major rewrite or redesign of RTS mechanics.

## Owner addendum (2026-11-21)
"Similar to Clash of Clans, we'll have a store where you can buy stuff." Reference screenshot: `art/source/concepts/store/coc_offers_tab.png` (an Offers tab with scenery packs at $6.99 and $9.99, with tabs for items, gems, shield, skins and offers). The Medieval Ages store is for cosmetics (silver) and civilization DLC only, under the currency rules in section 5.
