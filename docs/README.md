# docs/ index

One line per document, grouped by what you are trying to do. Written 2026-11-22 from the files present on HEAD of `feature/telemetry-retention`; a document that is not listed here was added later. "Status" is what the document itself says, not an audit.

## Start here
| Doc | What it is |
|---|---|
| `PRODUCTION_READINESS.md` | The prioritised audit for the next build: stability, size, store compliance, content, tests, operations, open questions |
| `RELEASE_NOTES_NEXT.md` | Player-facing draft release notes for the next build |
| `ARCHITECTURE.md` | How the project is laid out (web game, native shells, engine, tools) |
| `ROADMAP.md` | Ideas kept for later, newest first |
| `DEV_SWITCHES.md` | URL switches for the owner and test rigs (`?fresh ?cheat ?spawn`); off in the native apps |
| `HEAD_SWEEP.md` | Integrity sweep of the committed state (2026-11-22) |
| `PHONE_BUILDS.md` | Log of development installs on the owner's iPhone (commit, version, size) |

## Testing and QA
| Doc | What it is |
|---|---|
| `UNIT_TESTS.md` | The Node unit layer in `tests/unit/` |
| `UNIT_TEST_FINDINGS.md` | Bugs found while writing the unit layer |
| `QA_NEON_FINDINGS.md` | Screenshot QA of the open world, findings F01 to F22 with status |
| `VALIDATION.md` | September validation report for the native build (older) |
| `test-logs/` | Old C engine test logs |
| `qa_shots/` | Screenshots referenced by the QA findings |
| `../tests/run_ci.sh`, `../scripts/prerelease_check.sh` | One-command suite on the Spark; the pre-release checklist script |

## Open world design and slices
| Doc | What it is |
|---|---|
| `OVERWORLD_DESIGN.md` | Owner decisions that shape the open world (controls, pacing, diplomacy, mercenaries, Vikings) |
| `OPEN_WORLD_DATA.md`, `WORLD_COMPRESSION.md`, `ENGINE_WINDOW_SPIKE.md` | The baked map, how real geography is compressed, the sliding active window |
| `SAVE_V1.md` | The versioned save format and its API |
| `ENCOUNTERS_API.md`, `MONASTERY_RELICS.md` | Encounter placement and interaction; monasteries, monks, relics |
| `RAIDS.md`, `VIKINGS.md`, `ENEMY_REALMS.md`, `DIPLOMACY.md` | Slices D2 to D4 and diplomacy |
| `CLANS_FRIENDS.md` | Scoping only: clans and friends (nothing built) |

## Ages, civilizations, units
| Doc | What it is |
|---|---|
| `CASTLE_AGE.md`, `IMPERIAL_AGE.md`, `HUNDRED_YEARS_WAR.md` | Age and campaign design |
| `CIV_HISTORY_CHECK.md`, `UNIT_HISTORY_REFERENCE.md` | History checks and the art team's reference |
| `SHIPS.md`, `SHIPS_GAMEPLAY.md` | Ship roster and art; gameplay design (design only) |
| `REPAIR.md` | Villagers repair buildings and siege engines for half the build cost (landed 2026-11-22) |
| `BAKE_GPU.md` | Blender Cycles bakes on the Spark |

## Audio and voices
| Doc | What it is |
|---|---|
| `SOUND_DESIGN.md` | The owner approves every sound; approved list and sources |
| `CHANT_AUDIO.md` | Monastery chant: own synthesis, licence checks |
| `VOICES_DE.md`, `VOICES_IT.md`, `VOICES_PT.md` | Voice banks per civilization |

## Retention, telemetry, accounts
| Doc | What it is |
|---|---|
| `RETENTION_PLAN.md`, `RETENTION_PHASE1.md`, `prompts/RETENTION_REFERRAL_BRIEF.md` | Plan, what phase 1 built, the owner's brief (Gold earned, Silver bought, no conversion) |
| `TELEMETRY_EVENTS.md`, `TELEMETRY_V2.md` | Event allowlist; Telemetry V2 design, cost model, kill switches, deploy steps |
| `REFERRAL_SETUP.md`, `referral-templates/` | Owner setup for Recruit Your Army (dark until set up); the email and page templates it uses |
| `WEB_SIGNIN_SETUP.md` | Browser sign-in and what the owner must do |

## Store, privacy, licences
| Doc | What it is |
|---|---|
| `PRIVACY_UPDATES_NEEDED.md` | What must change in the policy and store forms; section 9 is the next-build checklist |
| `patches/` | Ready-to-apply patches for `privacy.html` and `PrivacyInfo.xcprivacy` (not applied) |
| `STORE_ASSET_DELIVERY.md` | Play Asset Delivery and Apple Background Assets: limits and options |
| `FONT_LICENSES.md`, `DEPENDENCIES.md` | Font licence; pinned sources and the 0 A.D. CC BY-SA notice |
| `CONTENT_HANDOFF.md` | What is posted on the channels and the rules for it |
