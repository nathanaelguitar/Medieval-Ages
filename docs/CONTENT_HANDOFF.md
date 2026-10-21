# Medieval Ages: YouTube and content handoff

Written 2026-10-21 for the next agent that runs the channel and the promo videos. Read this first, then the memory notes listed at the bottom.

## 1. State right now

**YouTube: "Nathanael Medieval"** (channel UCJct5tH4shV7RU7ZJHDCynA, signed in through Chrome). Everything below is **already scheduled at 17:00, one per day, with no gaps from Oct 21 to Nov 6**. It publishes by itself; nothing needs a running agent.

| Date | Video | Lang |
|---|---|---|
| Oct 21 | What did a medieval village eat? (gameplay) | EN |
| Oct 22 | Quemaron su aldea (Revenge) | ES |
| Oct 23 | Every king needs a plan (gameplay) | EN |
| Oct 24 | Cada jugada de ajedrez (Chess) | ES |
| Oct 25 | Could you hold the gate? (gameplay) | EN |
| Oct 26 | El arco largo ganó batallas (older cut: tú, end card says iPhone) | ES |
| Oct 27 | How medieval mills worked (gameplay) | EN |
| Oct 28 | Crécy, Poitiers, Azincourt (longbowmen) | ES |
| Oct 29 | Lo que pasó después de William Wallace | ES |
| Oct 30 | Crécy, Poitiers, Agincourt (longbowmen) | EN |
| Oct 31 | La Guerra de los Cien Años, de principio a fin | ES |
| Nov 1 | 20 springalds contra 30 ballesteros… y luego el Centro Urbano | ES |
| Nov 2 | El Cid: el caballero que ganó después de muerto | ES |
| Nov 3 | What happened after William Wallace | EN |
| Nov 4 | 20 springalds vs. 30 crossbowmen… then the Town Center | EN |
| Nov 5 | The Hundred Years' War, start to finish | EN |
| Nov 6 | El Cid: the knight who won after he died | EN |

Already public: Bannockburn ES (Oct 20), the Hundred Years' War Shorts of Oct 19 (EN and ES), and the earlier Shorts. Nothing is scheduled after Nov 6, so **the next job is to fill Nov 7 onward**.

**Instagram: the owner posts by hand now.** All 37 unposted Shorts, with caption `.txt` files beside them, are in `~/Desktop/Shorts_for_Instagram/`, numbered in posting order (Spanish first, then English). They were AirDropped (or the AirDrop sheet was opened) to the owner's iPhone. The daily Instagram cron was cancelled; do not post to Instagram from Chrome unless the owner asks again. **Open question:** the Chrome Instagram tab was signed in as `@medieval_ages_rts`, not `@war_rts`. Ask the owner whether it is the same account renamed.

**Other content:**
- The Spanish gameplay Shorts (nine, in `art/out/promo/batch2/es/`) are made but **not on YouTube**. The owner's newer rule (below) is no recycled gameplay on YouTube, so they stay Instagram-only unless the owner says otherwise.
- The old YouTube calendar still holds four gameplay re-cuts (Oct 21, 23, 25, 27). The owner never said whether to pull them. They were left in place.

## 2. Standing rules (the owner's, all saved in memory)

1. **Spanish leads.** Spanish is the lead language because the Spanish Shorts perform best (Spanish Wallace: 1.2k views). Make Spanish first, English days later. Never publish both cuts of one video on the same day.
2. **Colombian ("rolo") Spanish, with usted.** Natural, never textbook. Investor material stays formal.
3. **No recycled gameplay on YouTube.** New videos tell a real story from history, with cinematic shots, and **fresh in-game captures woven into the narration** at the moment it describes. Not gameplay-only. Not re-cuts.
4. **Never mention AI** in any public text, caption, title, description, file name or end card.
5. **YouTube altered-content question: always answer No** on every upload. Never leave it unanswered.
6. **"Mobile game," never "iPhone game."** End cards: ES "Juegue gratis en su navegador · medieval-ages.pages.dev · Beta para celular abierta", EN "Play free in your browser · medieval-ages.pages.dev · Mobile beta open now".
7. **Guns are allowed again** (lifted 2026-10-20), but only in periods that had them: Formigny and Castillon yes; the Wars of Scottish Independence and the 11th century no. Never the Oriflamme track.
8. **The third civ is called France now** (not "Franceis"; "Francia", "los franceses" in Spanish).
9. **Don't put personal email addresses on public pages.** Support and TestFlight contact: consulting.nathanael@gmail.com. Keep "Canopy AI LLC" off public forms.
10. **Don't post anything the owner hasn't approved.** They approved the scheduled calendar above on 2026-10-21 ("put it all on the schedule, one video per day").
11. **Music:** the game's intro march, "Survivors' Vow", and the owner's own track `art/source/promo/music/Siege_of_the_Iron_Gate.mp3`.
12. **Accuracy:** cite sources (Wikipedia is fine) in every description. Don't invent numbers. Present legends as legends (El Cid's body on Babieca).

## 3. Ideas queue, in the owner's order of interest

- **Long-form** (8 to 12 min history videos and gameplay battle reports), once the Shorts gain traction. Model: @incredhistory (170K subscribers, long-form history on YouTube, Shorts on Facebook). The owner can voice parts (hook and outro, about 2 to 3 minutes per video, recorded in one batch). Every long video should be cut into 3 to 5 Shorts.
- **More Spanish-world history**, since the Spanish audience is strongest: Las Navas de Tolosa (1212), the fall of Granada (1492), the Reconquista, Castile and Aragon. If El Cid takes off, the owner will add a Spanish civ to the game, which would give these videos a "play it" ending.
- **Black Prince**, **Stirling Bridge** deeper, anything the new campaigns support (Scotland: Stirling Bridge, Falkirk, Bannockburn; Hundred Years' War: Crécy, Poitiers, Agincourt, both sides).
- A **photoreal cinematic path** from game state (NVIDIA StreamRender-H3, see `~/Documents/research/streamrender_h3_report.md`): feasible offline on the Spark through Fast H3, needs a flat-colour pass exported from the game. Note the MiniMax H3 licence excludes the US, EU, UK and South Korea; the owner chose to keep posting.

## 4. Where things are

- **Repo:** `~/Documents/Python/Medieval-Ages`, branch `feature/zeroad-artwork` (private `nathanaelguitar/Medieval-Ages-src`). The Mac working tree has other agents' uncommitted work: never stash or reset it; merge in a detached worktree.
- **Promo sources:** `art/source/promo/` (scenes, EDLs, `beats.py`, `assemble_v.py`, `b2_music_db.json`, per-video folders such as `longbow_epic/`, `springald/`) and `art/source/promo/hyw/` for the voice and edit pattern. History sources are on `feature/promo-hist` (worktree `~/wt/promo-hist` on the Spark).
- **Outputs (gitignored):** `art/out/promo/`: `wallace2/`, `hyw_deep/`, `elcid/`, `springald/`, `longbow_epic/`, `hyw/`, `wallace/`, `bannockburn/`, `batch2/` (and `batch2/es/`). Each has `es/` and `en/`, `upload/` copies (each 10 MB or smaller, 1080x1920, 2-pass x264 preset slow, about -14 LUFS), `sheets/` contact sheets, and `captions*.md` with the YouTube title and description and the Instagram caption.
- **Instagram queue file:** `art/out/promo/ig_queue.json` (`{file, caption, posted}`; Spanish items come first). It is now only a record; the owner posts by hand.
- **Spark** (`ssh spark`, DGX): Fast H3 (MiniMax-H3 via ~/repos/FastVideo), `~/fasth3_*` job folders, Codex at `/home/linuxbrew/.linuxbrew/bin/codex` (always pass `< /dev/null`; `mcp_oauth_credentials_store = "file"` is set in `~/.codex/config.toml` after a keyring hang), Blender in the `medieval-blender` Docker image, voice tools in `~/voice`.
- **Oracle VM** (`ssh oracle-vm`): the place for browser and Playwright tests. A game copy is in `~/ma_test`.

## 5. How to publish and schedule (it works, do it this way)

**YouTube upload and schedule via Chrome (`claude-in-chrome`):**
1. Open `https://studio.youtube.com/channel/UCJct5tH4shV7RU7ZJHDCynA/videos/upload?d=ud`. Use `find` to get the dialog's file input ref, then `file_upload` the `upload/` mp4.
2. In JS: fill the two `ytcp-uploads-dialog #textbox` fields with `document.execCommand('selectAll')` then `insertText` (title is box 0, description is box 1).
3. Click `tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]`, then `#toggle-button` (show more), then `[name="VIDEO_PAID_PRODUCT_PLACEMENT_NO"]` and `[name="VIDEO_HAS_ALTERED_CONTENT_NO"]`.
4. Click `#next-button` three times. Then `#second-container-expand-button`, then `#datepicker-trigger`.
5. The calendar is one scrollable list of `.calendar-month` blocks. Find the block whose text starts with the month ("NOV 2026"), `scrollIntoView()`, and click the `span.calendar-day` with the day number **inside that block** (clicking by day number alone picks October).
6. Click the time input `#time-of-day-container input`, then the `tp-yt-paper-item` "17:00". Confirm the date and time read back correctly, then click `#done-button`.
7. Verify afterwards on `.../videos/short`, and on the video's edit page that altered content is No.
- Typed text of 1k to 3k characters is pasted inline in the JS call. The browser cannot fetch files from the Mac (a localhost fetch hangs).
- Chrome screenshots time out on heavy pages; read state with `javascript_tool` instead.
- To reschedule an existing video: open `https://studio.youtube.com/video/<id>/edit`, click the visibility control, pick a new date and time, Done, Save.

**Instagram** (only if the owner asks you to post again): Create, Post, upload the file, crop Original, Next, Next, then type the caption with the computer `type` action one paragraph at a time with `Enter Enter` between paragraphs (execCommand scrambles IG's editor). Make sure "Add AI label" is OFF and Share to Facebook is ON. Check which account the dialog shows before sharing.

## 6. Spark and resource rules

- Heavy GPU and Blender jobs run on the Spark under `flock ~/fasth3_promo.lock nice -n 10`, one at a time, and only when the Canopy session says the Spark is free. During the day it often runs the owner's Qwen server (about 105 of 121 GiB); a memory watchdog stops Qwen if MemAvailable falls under 6 GiB. Check `free -g` first. Never stop containers or tmux sessions you did not start.
- Don't run heavy work on the Mac (the owner complains about its load).
- Don't drive the Mac screen (computer-use) unless the owner asks right then.
- To screen-record the owner: use ffmpeg avfoundation (`screencapture -v` lost a take); see memory.

## 7. Production recipe for a history Short (what worked)

1. Write the narration in Spanish first (about 50 to 65 s), verify the history against sources, then adapt to English.
2. Generate the voice with the pipeline used in `hyw/` (Gemini TTS or local models), and check each line with Whisper (accent-check flags are sometimes the checker, not the voice).
3. Generate 7 to 10 cinematic takes with Fast H3 (Codex keyframes then image-to-video, 8 to 17 min each on the Spark).
4. Stage 3 to 4 **fresh** in-game captures on the Oracle VM using the campaign missions or a sandbox, with fog, damage numbers and blood decals off.
5. Edit to a beat of the music, render on the Spark, normalise to -14 LUFS, make the 10 MB upload copy.
6. Write `captions_es.md` and `captions_en.md` (YouTube title of 60 characters or fewer, description with sources, Instagram caption, pinned-comment idea).
7. Do not upload until the owner has watched the Spanish cut.

## 8. Memory notes to read

All in `/Users/nathanaelguitar/.claude/projects/-Users-nathanaelguitar/memory/`: `feedback_instagram_war_rts.md` (channel rules, Spanish first, long-form idea, music), `feedback_youtube_history_not_recycled.md`, `feedback_promo_no_gunpowder.md` (guns allowed by period), `feedback_media_renders_on_spark.md` (Spark and watchdog rules), `feedback_medieval_site_copy.md`, `feedback_colombian_spanish.md`, `project_medieval_ages.md`, `reference_streamrender_h3.md`, `reference_mac_screen_recording.md`.
