# Pi4Agent Notes

## Day 2 — Phase 0 (new 5V 3A PSU)

- Power fixed: `vcgencmd get_throttled` = `0x0`; temp ~43°C idle, ~61°C under load.
- Removed temporary `PI4AGENT_THREADS=2`; service restored to default 4 threads.
- Measured Mote thought #11 at 4 threads: **25.5s** (`prompt eval 398 tok @ 21.8 t/s`,
  `gen 63 tok @ 8.6 t/s`); `throttled=0x0` throughout the run.
- Service enabled/active; Mote state (total thoughts) survived reboot/restart.
- Still to decide: sleep hours / whether to enable sleep schedule.
- Quality note: Qwen 0.5B sometimes echoes recent thoughts (#8/#9 near-duplicate;
  #11 reused the "folded map" spark from recent thoughts). Tune prompt (maybe drop
  or soften recent-thoughts block for Qwen 0.5B) in Phase 3.

### User decisions from planning
- 3.5" HAT: 480×320 touchscreen, unidentified brand; check back label in Phase 2.
- PixelJoy: needs off/on toggle + connected-devices menu; Phase 4 deferred for now.
- Mirroring 3.5" and HDMI is optional/not needed; simplest per-display approach.
- Launch: auto-start on boot for everything except maybe HDMI. HDMI Mote should run
  like a screensaver: 10-minute idle default, configurable in settings.
- Weather: yes. Wiki: optional. Jokes: skip.

## Day 2 — Phase 1 (launcher + HDMI screensaver + settings)

- Mote defaults updated: sleep **01:00 → 10:00 MST, enabled**; HDMI idle
  screensaver enabled at **10 minutes**; both editable in Mote settings.
- Added `mote` CLI launcher (`/usr/local/bin/mote` + `~/.local/bin/mote` and
  `./mote` in repo) opening Chromium kiosk on `http://127.0.0.1:8000/mote`.
  Supports `--windowed`, `--toggle`, `--close`, `--wait`, `--screensaver`,
  `--close-screensaver`, `--profile`.
- Installed desktop icon (`~/Desktop/Mote.desktop`), app-menu entry, labwc hotkey
  **Super+M** (toggle), and labwc autostart entries via
  `scripts/install-launchers.sh`.
- Autostart: persistent Mote on non-HDMI output only (`mote-autostart.sh`);
  HDMI uses `swayidle` helper `mote-screensaver.py` (default 600s idle -> Mote
  screensaver profile, close on activity; single-instance flock).
- Verified on Pi: `mote` kiosk renders fullscreen 800×480 (screenshot checked);
  `--toggle` opens/closes; screensaver launch/close works with swayidle; timeout
  change via settings restarts swayidle (600s↔60s tested); fresh lightdm login
  starts one helper/one swayidle/one panel/pcmanfm; sleep-window toggle tested
  via API and restored to 01:00–10:00.
- Note: duplicated manual helper prevented by flock; no duplicate panels from
  copied system autostart.
- Still open: Qwen 0.5B echoes recent thoughts (Phase 3 prompt tune); Phase 2
  3.5" HAT enablement; weather/wiki feeds.

## Day 2 — Phase 2 (3.5" HAT enablement) — WORKING

Physical ID from user: 480×320 SPI, 40-pin GPIO HAT, silkscreen "XPT2046 Touch
Controller" (resistive SPI), no brand. Generic Waveshare-3.5-compatible pinout.

Enabled via `/boot/firmware/config.txt` (backups at `/boot/firmware/config.txt.pi4agent-pre-hat`
and `~/config.txt.pi4agent-pre-hat`):
```ini
[all]
# Pi4Agent 3.5in SPI LCD (ILI9486 + XPT2046 touch)
dtparam=spi=on
dtoverlay=piscreen,drm
```
Result after reboot:
- `card2` DRM output `SPI-1` 480×320 (`fb0` = ili9486drmfb); HDMI remains
  `HDMI-A-1` 800×480 (`fb1` = vc4drmfb). Layout: HDMI at 0,0; SPI-1 at 800,0.
- `ADS7846 Touchscreen` input device appears (spi0.1 IRQ GPIO17); tested
  libinput sees it, added labwc `<touch ... mapToOutput="SPI-1" mouseEmulation="yes" />`.
- Physical touch orientation/accuracy still to be confirmed by user tapping.
- Backlight not exposed in `/sys/class/backlight`; GPIO22 currently input/unclaimed
  by overlay DRM path (investigate backlight control in Phase 3).

Output targeting solved:
- labwc windowRule `MoveToOutput` is unreliable for kiosk/fullscreen windows.
- Added `<placement><policy>cursor</policy></placement>` to `~/.config/labwc/rc.xml`.
- `mote` launcher installs `wlrctl` support and parks pointer on target output
  (SPI-1 for main, HDMI-A-1 for screensaver) before launching Chromium kiosk.
- Screensaver resume wrapper `scripts/mote-screensaver-resume.sh` ignores the
  virtual-pointer resume event for 5s after launch so screensaver stays up.
- Removed old windowRule blocks from rc.xml; installer cleans them up.
- Installed `wlrctl` package via apt.

Verified: fresh lightdm login -> main Mote fullscreen on SPI-1, HDMI desktop,
1 helper + 1 swayidle + 1 panel + 1 pcmanfm; screensaver test (short swayidle
timeout) opened Mote on HDMI while main stayed on SPI-1, survived virtual pointer
resume, and closed only screensaver on simulated real resume. Screenshots of both
outputs verified.

Desktop icon fix:
- PCManFM showed "This text file 'Mote' seems to be an executable script" because
  `pcmanfm-pi` statically bundles libfm and reads `quick_exec` from the user's
  `~/.config/pcmanfm/default/pcmanfm.conf` (not libfm.conf). Created user copy
  from `/etc/xdg/pcmanfm/default/pcmanfm.conf` with `quick_exec=1` under [config].
- Desktop icon now runs `mote --hdmi --wait 10`: new `--hdmi` flag uses a separate
  `hdmi` Chromium profile and targets HDMI-A-1; `--close-hdmi` / `--toggle-hdmi`
  added; Super+H toggles HDMI Mote. Main profile still targets SPI-1.
- Tested by virtual double-click on desktop icon: Mote opens on HDMI while main
  remains on SPI-1; no popup; `mote --close-hdmi` returns to desktop.
- Installer updated to configure quick_exec in pcmanfm.conf and libfm.conf.

## Day 3 — Phase 3 (weather, feeds, archive, random replay, HAT optional)

- Message archive: segmented JSONL under `data/messages/`, fsync per message,
  auto-prune oldest segments above `message_storage_gb` (default 50 GB).
  Existing 12 state-history thoughts were migrated once; archive was cleared
  during development after a Qwen repetition-loop test.
- Random replay: `/api/mote/messages/random?exclude_id=`; frontend plays random
  archived thoughts between new thoughts (falls back to local recent history).
- READ chat: settings button opens overlay reader using `/api/mote/messages`
  pagination (newest first, Load older). Mote Talk turns log via
  `POST /api/mote/chatlog` and appear in reader too.
- Weather: NWS points/hourly/alerts via `app/feeds.py`, cached in
  `data/mote_weather.json`; bottom-left SVG icon + temp/conditions; NWS alerts
  red; refresh default 30 min; weather/alerts included in thought prompt.
  Tested with sample coords (Linn KS 33F Areas Of Fog); config coords left blank
  for user to enter their own lat/lon in settings.
- Feeds: Wiki (REST random summary + Action API fallback), Quotes (ZenQuotes),
  NWS feed (from weather cache). Per-source toggle + percent chance per thought
  (defaults Wiki 10%, Quotes 10%, NWS 5%); jokes omitted. Tested live
  wiki-sourced thought generation and quote fetch.
- Prompt fix: removed recent-thoughts block (caused Qwen echo/degenerate loops);
  parser now accepts `MIND:` as `THOUGHT:` alias; thought cadence ~30s gen at 4
  threads + 90s pause (~2 min).
- HAT optional: `scripts/hat.sh` -> `/usr/local/bin/pi4agent-hat on|off|status`
  edits `/boot/firmware/config.txt` marker block (reboot needed); Mote setting
  `device_screen_enabled` + launcher/autostart config check ignore 3.5" without
  reboot. Tested off/on edits and autostart skip when disabled.
- Settings UI added weather/feeds/storage/device screen/read chat; screenshot
  verified settings panel and weather corner on SPI. Service active,
  throttled=0x0.
- User action: enter latitude/longitude in Mote settings to activate weather.

### Day 3 follow-up — exit/restart/sleep UI

- Old Mote windows were still showing pre-Phase-3 HTML/JS (hence no new
  settings). Cache-busted `mote.css?v=4` / `mote.js?v=4` and relaunched main +
  HDMI Mote windows.
- Added corner **Exit** button, `Esc` exits current Mote window to desktop when
  no overlay is open (overlays close first). Added `POST /api/mote/close-window`
  and `mote --close-profile NAME`.
- Settings now has **Restart Mote** (page reload) and **Exit to desktop** buttons.
- Sleep/Wake times are 30-minute dropdown selects (preserve legacy off-grid
  values); user turned `sleep_enabled` off for late-night testing, times kept at
  01:00–10:00.
- Re-verified: both screens display new Exit button, settings panel shows sleep
  selects, close-window API closes only HDMI profile, main remains.

### Cosmetic follow-up (mouth, clock, visitor bell, scenes)

- Added sinewave mouth SVG to Mote blob (animated subtle breathe) on local +
  guest pages.
- Top-left MST clock (fixed UTC-7, labeled MST) on local + guest pages.
- Local Mote top-left visitor bell: server `/api/mote/state` includes `guest`
  activity (`active_visitors` from 90s heartbeat + `ap_clients` via
  `iw dev wlan1 station dump`); bell shows count while a guest is connected.
- Added `scene` config (classic/window/meadow), selectable in settings Display
  and mirrored on guest page; guest state exposes scene.
  - Window Scene: table, cream bubble top half, Mote bottom-left, window with
    MST time-of-day sky + NWS icon/condition/alerts; header/clock clear of text.
  - Meadow: sky gradient, sun, clouds, hills/grass/flowers, Mote on grass,
    translucent thought backdrop for readable dark text.
- Bumped static asset versions (`mote.css?v=6`, `mote.js?v=6`, guest assets) so
  the new UI actually loads on Chromium windows.
- Tested screenshots on SPI + HDMI for all 3 scenes, bell displayed when test
  visitor active (removed test row), scene restored to classic.

### Captive portal follow-up

- Wildcard DNS via `/etc/NetworkManager/dnsmasq-shared.d/pi4agent-captive.conf`:
  `address=/#/10.42.0.1`; `guest-ap.sh captive` writes/restarts AP connection.
- Server binds port 80 as `coreymillia` via systemd AmbientCapabilities
  (`CAP_NET_BIND_SERVICE`) and 302-redirects every probe/request to
  `http://10.42.0.1:8000/guest`.
- Verified: DNS query for connectivitycheck.gstatic.com -> 10.42.0.1; port 80
  probes (/generate_204, /) -> 302 Location http://10.42.0.1:8000/guest;
  :8000/guest still 200.
- Existing clients may need to leave/rejoin MOTEGuestWiFi to trigger portal
  detection; clicking the SSID / captive portal sign-in opens the guest page.

### Day 3 follow-up — Guest WiFi AP, guest app, typing game

- Dongle: Alfa AWUS036ACM (MediaTek MT7612U, `mt76x2u`) detected as `wlan1`;
  AP mode + both bands confirmed. Keyboard/mouse present via USB hubs.
- AP configured in NetworkManager (persistent autoconnect): connection
  `MOTEGuestWiFi`, ifname `wlan1`, open (no security), 2.4GHz band bg channel 6,
  `ipv4.method shared` -> gateway `10.42.0.1/24`, dnsmasq DHCP 10.42.0.10-254.
  Onboard `wlan0` remains home-WiFi station. Helper: `scripts/guest-ap.sh` ->
  `/usr/local/bin/pi4agent-ap status|up|down|recreate`.
- Server guest mode: clients from `10.42.0.0/24` (env `PI4AGENT_GUEST_CIDRS`)
  redirected `/` and `/mote` -> `/guest`; local/admin APIs return 403; guest APIs
  under `/api/guest/*`, typing scores `/api/typing/scores` allowed.
- New `/guest` app: same Mote look/weather/random replay, header Typing Game +
  Talk, visitor badge, guestbook section at bottom. No settings/exit exposed.
- SQLite `data/guest.db` (`app/guest_store.py`): visitors (unique sessions /
  total visits / today), guestbook, per-session guest chats, typing scores.
- Guest chat server-side persona prompt + streaming proxy; history saved per
  session; chat form has **Delete chat history on close** checkbox; closing chat
  or pagehide deletes that session's chat rows via `/api/guest/chat/delete`.
- Typing game shared module `typing.js`/`typing.css`: random archived thought
  (max_len filter), WPM/accuracy/time, top scores; header button on local Mote
  and guest; Escape closes overlay first.
- Tested: guest route/403 restrictions via `curl --interface wlan1`; visit,
  guestbook, typing score, random, streaming guest chat + delete all OK; local/
  guest pages screenshots verified. Cleared test guest DB before handoff.
- User location set in Mote settings: Victor, CO (38.7099,-105.14); weather
  corner live with icon/25F Partly Cloudy; sleep schedule currently off.

---

# Resume Notes — morning session

Paused end of night (Pi shut down and unplugged to replace the power supply).

## State at pause

- Repo: `https://github.com/Coreymillia/Pi4Agent`, latest commit `9242dc5`.
- Deployed on Pi at `~/Pi4Agent`; `pi4agent.service` was enabled/active before shutdown
  (WebUI `:8000`, llama-server `127.0.0.1:8080`).
- 7 GGUF models installed in `~/AI/models` (Qwen 0.5B/1.5B coder,
  SmolLM2 360M/135M, Falcon H1 90M, DeepSeek Coder 1.3B, DeepSeek R1 1.5B).
- Mote V1 implemented at `/mote` (autonomous thoughts, touch counting, sleep schedule,
  typewriter history replay, in-character chat overlay, settings, fullscreen).
  It showed a couple of messages on `/mote` before shutdown.
- Verified clean first thought (Qwen 0.5B, 2 threads, 68s):
  `curious` — "A tiny blue button hummed softly, a small blue dot on the screen.
  It's the time to explore, but first, I need to look around."
- State files on Pi: `~/Pi4Agent/data/mote_state.json`, `mote_config.json`.

## Power issue (do this first)

- `vcgencmd get_throttled` was `0x50005` = active under-voltage/throttling.
  `dmesg` showed `Undervoltage detected!` ~15s after boot.
- This caused crashes and zeroed all 18 files in `~/Pi4Agent` on one power loss
  (a 0-byte unit file made systemd report the service as masked). Files were
  redeployed and `sync` added to deploy.
- **Get a solid 5V 3A supply + short cable.** After boot, confirm
  `vcgencmd get_throttled` returns `0x0`.
- Temporary mitigation in `deploy/pi4agent.service`:
  `Environment=PI4AGENT_THREADS=2`. Remove/raise to 4 once power is stable,
  re-copy the unit to `/etc/systemd/system/`, `daemon-reload`, restart.

## Next steps (morning)

1. Boot Pi with new PSU; verify SSH, `systemctl is-active pi4agent`, `/mote`
   (`http://10.160.0.130:8000/mote`).
2. If files were zeroed again, redeploy from this repo (tar/rsync + `sync`) and
   reinstall `deploy/pi4agent.service`.
3. Check `vcgencmd get_throttled`; then remove the 2-thread pin and compare
   Mote thought time at 4 threads (expected ~35–40s vs 68s at 2).
4. Open `/mote` on HDMI, confirm layout and typewriter/replay/touch/chat;
   optionally turn on sleep schedule (defaults 23:00–07:00, currently off).
5. **On-device display:**
   - Enable/configure the attached 3.5" touchscreen HAT.
   - Add a direct Mote launcher: a `mote` command in the repo/on PATH,
     desktop shortcut, and/or labwc hotkey that opens Chromium fullscreen/kiosk
     at `http://127.0.0.1:8000/mote` (works on HDMI and the 3.5" screen).
6. Later: pipe weather (NWS) and optional wiki/quotes into the Mote prompt
   hooks; jokes are intentionally skipped. PixelJoy LED bridge later if added.

## Handy commands on the Pi

```bash
journalctl -u pi4agent -f
systemctl status pi4agent
vcgencmd get_throttled
cat ~/Pi4Agent/data/mote_state.json
curl -s http://127.0.0.1:8000/api/mote/state | python3 -m json.tool
cd ~/Pi4Agent && ./scripts/start-webui.sh
```

### Phase 4a — Held moods (Normal + timed hold)

- Design approved: default **Normal** lets the model write its `MOOD:` line each
  thought; optional **Hold a mood** selects one of ten presets
  (casual, happy, excited, curious, calm, sad, cranky, uneasy, playful,
  wistful), holds it for a chosen duration (1–8h UI, default 2h), then returns
  to Normal. No scheduled/weather mood shifting yet.
- Backend: `MOOD_PRESETS` labels/prompt hints; config `mood_hold_enabled`,
  `mood_hold`, `mood_hold_hours`; state `mood_hold_until`. `get_payload` exposes
  `active_mood` and `mood_hold_active`; guest state mirrors both. While held,
  the prompt includes a mood-direction line and the parsed mood is forced to
  the held mood even if the small model writes another word. Expiry clears the
  hold and timer; changing mood/duration resets the timer; saving unrelated
  settings keeps it. Unchanged full-setting saves do not reset the countdown.
- UI: Mood section in settings with toggle, mood select, duration select,
  countdown, and **Return to Normal**; palette entries for all presets on local
  and guest pages; held mood color persists during random replay. Window and
  Meadow scene accents tint only bubble/border/hover — text/sky unchanged.
- Tested on Pi: cranky hold colored SPI Mote red-orange, guest state mirrored
  `active_mood=cranky`, generated thought #117 saved with mood `cranky` while
  held; returned to Normal (hold disabled, timer cleared). Local tests passed
  for prompt directive, timer preservation/reset, expiry cleanup, and disable.
- Bumped `mote.css?v=7`, `mote.js?v=7`, `guest.js?v=3`.

### Phase 4b — Distant memory injections

- Added `distant_memory_enabled` (default true), `distant_memory_percent`
  (default 12), `distant_memory_min_age` (default 50 thoughts) plus settings UI
  under **Distant memory** (toggle, %, older-than select: 25/50/100/200).
  Memory is a separate source alongside wiki/quotes/NWS.
- `MessageStore.random_thought()` gained `max_id` so memory sampling only sees
  thoughts older than `min_age` (newest IDs excluded). MoteEngine tracks
  `seen_memories` in `data/mote_content.json` to rotate through old thoughts and
  filters out archived prompt-echo junk and too-short/long records.
- First Qwen 0.5B test injected the full archived thought and the model copied
  it almost verbatim (24-word run). Fixed by reducing the old thought to a
  4-word sparse trace (evenly spread content words, e.g. `light, shadows,
  silence, window`) and prompt wording:
  `A faint distant memory leaves only these traces (do not repeat or quote; let
  them subtly color your mood): ...` + `Make the suggestion the main subject;
  do not copy or list the memory traces.`
- Also removed the `Old wonderings (let fade, optional):` prompt line: Qwen
  echoed that label into thoughts (#116, #123). Wonders remain stored/displayed
  on entries, just are no longer injected into the prompt.
- Retested on Pi with memory forced to 100%: thought #125 saved `source=memory`,
  no prompt-label echo, longest common word run vs old memory = 1 word, held
  crank mood preserved. Restored feeds (wiki/quotes/nws on) and memory defaults
  (12%, 50). Logs show chosen memory ID + trace.
- Bumped `mote.js?v=8`.

### README refresh (offline, Pi powered down)

- Moved the Mote art-project description to the top of `README.md` (title
  `Mote — An Autonomous AI Art Experiment`) and kept Pi4Agent stack details
  under **The Pi4Agent stack**.
- Added screenshots from earlier local captures under `assets/screenshots/`:
  classic, Window scene, Meadow scene, cranky held mood on the 3.5" SPI screen,
  guest page, and typing game overlay.

### Header hardware stats, NEW/past playback badge, weather replay filter

- Added `app/hw_stats.py` (stdlib, 1.5s cache) reading CPU temp, `/proc/meminfo`
  RAM used/total, `/proc/loadavg`, root disk free/total, uptime. Included as
  `hardware` in `/api/mote/state` (local Mote only). Header line shows
  `temp · RAM used/total · load`; title tooltip has detailed values.
- Local + guest header playback badge: `NEW #id` with animated sparkle icon
  when a newly generated thought plays; history-icon `#id · time` (today) or
  `#id · Mon D` (older) for archived replays. Initial page load and wake from
  sleep show latest as archived, not NEW; true new thoughts arriving later get
  NEW. Full timestamp is in the badge title. Fits within 3.5" header.
- Past weather messages: `MessageStore.random_thought()` now accepts
  `exclude_sources`; both `/api/mote/messages/random` and
  `/api/guest/messages/random` skip `nws` / `weather` sources by default
  (`include_weather=1` override for debugging). Guest state history now includes
  `source` so JS fallback replay also filters weather; guest random response
  includes `source` for typing/debug consistency. Fixed MoteEngine wrapper to
  forward `exclude_sources` / `max_id`.
- Pi verification: header renders on SPI (480×320) + HDMI in classic, Window,
  and Meadow scenes; hardware line fits with visitor bell; `NEW #130` captured
  during a live Think now; past badge no longer clips after shortening to
  `#id · time`. Random endpoint test: 80 local + 40 guest pulls, zero
  `nws`/`weather`; `include_weather=1` found `nws`. Scene restored to original;
  mood-hold settings untouched.
- Bumped `mote.css?v=8`, `mote.js?v=10`, `guest.js?v=5`. README updated.

### Trivia with Mote + background question bank

- Added shared **Games** menu on local Mote + `/guest` (Typing Speed Test,
  Trivia with Mote). Keeps 3.5" header uncrowded; Escape closes overlays before
  exiting desktop.
- `app/trivia_store.py` (SQLite `data/trivia.db`): questions table with choices,
  answer, category, `used`, `fingerprint` unique, `fact_key`; scores table; meta
  for refill latch. Used questions are marked served, never re-served, and kept
  until storage pruning. Storage limit default **1 GB** (`trivia_storage_gb`);
  `enforce_limit` checkpoints WAL, deletes oldest used questions first (then
  unused only if nothing used remains), and VACUUMs. Tested with reduced limits:
  used rows pruned first, file reduced under limit.
- Refill logic: target **100** unused, refill threshold **80** (after ~20 used).
  `refill_active` latch fills 0→100 initially; stops at 100 (no questions
  generated while full/idle); after 20 used resumes filling to 100. Background
  worker pauses generation while a trivia session is active if bank has
  unused questions; if bank is empty while playing, it generates one so play can
  continue. Uses shared `inference_lock` and waits ~28s after each success so
  Mote thoughts keep running (slightly less frequent during refill).
- Generator accuracy iterations with Qwen 0.5B:
  - Free-form generation produced valid format but wrong facts (e.g. Charlotte
    Bronte question marked Wuthering Heights; capital 1781–89 marked Washington
    D.C.).
  - Full-thought/fact-rewrite prompts confused 0.5B (echoed examples/templates).
  - Final hybrid: `app/trivia_facts.py` has 113 simple verified facts. Two short
    model calls per question: (1) rewrite the fact question in different words,
    (2) write three plausible wrong answers. Server inserts the correct answer,
    shuffles choices, validates wording/keyword overlap/answer-not-revealed, and
    runs a quick self-check (model answers its own MC question; mismatch rejects).
    Fact keys in DB keep initial bank from repeating facts until exhausted.
- API: `/api/trivia/state`, `/api/trivia/next?session_id=`, `/api/trivia/answer`,
  `/api/trivia/session`, `/api/trivia/scores`; guest clients allowed under
  `/api/trivia/`. `/api/mote/state` includes trivia summary for settings meta.
- Settings → Trivia: generate toggle, bank target (100), refill below (80),
  storage limit (1 GB); meta shows ready/used/storage/status.
- Tested on Pi: Games menu + Trivia overlay (10-question rounds, answer
  feedback, green correct / red wrong, Next, scores API smoke test cleaned);
  first clean fact-seeded questions e.g. capital of Russia (Moscow), natural
  satellite of Earth (The Moon), fastest bird in the sky. Rejections/retries
  work (e.g. duplicate wrong answers, answer-revealing rewrites, self-check
  mismatch). Test questions/scores cleaned; bank left filling in background.
- Bumped `mote.css?v=9`, `mote.js?v=11`, `guest.js?v=6`, `trivia.js?v=2`,
  `trivia.css?v=2`. Added Games/Trivia screenshots to README.

### Tetris vs CPU port + HORI controller

- Controller discovery:
  - USB (charging cable): `0f0d:0124 HORI Wireless Controller Lite`, xpad
    `Generic X-Box pad`, `/dev/input/js0`/`event8`; buttons/sticks verified via
    js0 watcher (PS/Share, dpad/stick, etc.).
  - Bluetooth: unplug USB, hold PS+Share → advertises as
    `HORI Wireless Controller Light` `D0:27:9D:A7:45:6D`. Paired, bonded and
    trusted successfully. Plugging USB back in re-enumerates USB HID and drops
    Bluetooth (`Connected: no`); pairing remains saved. Normal PS press can wake
    a nearby old PS4 if still connected, so keep it unplugged/pairing mode when
    pairing.
- Ported `~/SystemScreensavers/savers/tetris_vs_cpu.py` to
  `app/static/tetris.js` + `tetris.css`: JS `Player` class matches 7-bag, piece
  rotations/kicks, ghost, CPU placement eval, T-spin detection, hold, line
  clear, levels and lock delays. Canvas layout adapts side panels on landscape
  and compact top strip on portrait; Guest gets on-screen touch controls.
- Tetris starts directly in PLAYING mode; Restart/Play again button + Enter +
  gamepad Start; game-over overlay shows YOU WIN/GAME OVER + line counts.
- Controller support via Gamepad API: dpad/left stick left/right/down (DAS
  repeat), A/Cross rotate CW, X/Square rotate CCW, B/Circle or RB hard drop,
  Y/Triangle or LB hold, Start play again. Header shows `PAD HORI Controller`
  (no emoji due missing glyphs) when Chromium detects pad; `Keyboard` otherwise.
  Pressing PS wakes the controller; Chromium only exposes it once it is on.
- Integrations: Games menu third button `Tetris vs CPU` on local + guest;
  Escape closes Tetris first; F fullscreen guard; versions bumped
  `mote.js?v=12`, `guest.js?v=7`, new `tetris.js?v=1`/`tetris.css?v=1`.
- Tested on Pi SPI 480×320: layout fits, CPU plays, keyboard rotate (`x`) and
  hard drop (`space`) work, stacking tops out into GAME OVER overlay, clicking
  Play Again restarts. README updated with Tetris screenshot, updated Games menu
  screenshot, controls, config/API notes.

### Tetris remap + Attack mode

- Controller remap: D-pad Up (button 12) and left-stick Up (axis 1 < -0.65,
  rising edge) now hard drop, matching keyboard ArrowUp; Space still hard drops;
  B/RB remain as aliases. Keyboard ArrowUp mapped to `hard_drop`.
- Added **Normal / Attack** mode buttons in the Tetris header; choosing either
  restarts a fresh round in that mode. Attack mode:
  - Every line clear queues garbage = cleared rows (+1 for T-spin) for the
    opponent; both human and CPU can send attacks.
  - Garbage rows (type 7, gray) have one random gap and insert at the bottom,
    pushing the board up. Active piece is pushed up if it would overlap; top
    row overflow or unfittable piece tops out. CPU recomputes placement after
    incoming garbage.
  - Header fits 480×320 with Normal/Attack/status/gamepad/Restart buttons.
- Node tests passed for `attackRowsFor`, normal mode not queueing, attack mode
  queueing, garbage row insertion/gap/shift, top-out, and active-piece push-up.
- Pi test: Attack button highlights and restarts; Tetris left open on the 3.5"
  screen in Attack mode for controller testing. Controller label uses compact
  `PAD HORI` (no emoji); when controller is asleep/off shows `Keyboard`.
- Bumped `tetris.css?v=2`, `tetris.js?v=2`; updated README and Tetris screenshot.

### Tetris lag fix + T-spin feedback

- Diagnosis: controller was actually on USB (`HORI Wireless Controller Lite`,
  `/dev/input/event8/js0`); Bluetooth showed Connected: no while USB connected.
  Pi loadavg ~7.7 with llama-server ~135% CPU (background trivia + Mote thoughts)
  and Chromium GPU processes ~64% + renderer; temp 63.7°C, throttled=0x0.
  Lag was CPU contention, not Bluetooth. Both USB and BT use the same Gamepad
  API path.
- Added generic game activity heartbeat: host pages (local + guest) POST
  `/api/game/active` while Typing/Trivia/Tetris overlays are open (every ~10s,
  with `sendBeacon` on pagehide), guest allowed under `/api/game/`. Server
  `ModelManager` tracks 25s sessions; MoteEngine loop and TriviaService pause
  background generation while any game is active (except trivia emergency when
  bank empty). Verified: after a thought already in progress finished, no new
  Mote thought/trivia generation started while Tetris stayed open; resumes when
  closed.
- Tetris perf: precomputed block color styles (no per-block shade allocations),
  cached canvas metrics (no per-frame getBoundingClientRect), invalidated on
  resize. T-spin detection verified in Node (isTSpin true + tspinFlash 1.4);
  header now shows `T-SPIN!` while `tspinFlash` is active; T-spin adds +1
  garbage in Attack mode. Killed stale screensaver Chromium process (was using
  CPU/GPU) during testing; use `mote --close-screensaver` if left running.
- Bumped `mote.js?v=13`, `guest.js?v=8`, `tetris.js?v=3`.

### T-spin soft-drop fix

- `Player.softDrop()` now uses `move(0, 1, false)` so soft drop no longer clears
  `lastActionRotation` (matching passive gravity); horizontal moves still clear
  it. Rotate -> soft drop -> lock now detects T-spin; verified in Node.
- Bumped `tetris.js?v=4`.

### Tetris user control map (MAP)

- Added **MAP** button in Tetris header opening a Control Map panel.
- Bindings model: each action (`left`, `right`, `soft_drop`, `hard_drop`,
  `rotate_cw`, `rotate_ccw`, `hold`, `start`) stores a list of bindings;
  multiple bindings per action = Dual / Alt keys. Supported bindings:
  - `key:<KeyboardEvent.code>` (arrows, Space, Enter, KeyX/Z/C, etc.)
  - `pad:button:<index>` (standard Gamepad API buttons; A/B/X/Y/LB/RB/Start/D-pad)
  - `pad:axis:<axis>:<+1|-1>` (left/right stick directions, triggers)
- Defaults preserve Up/Space hard drop, D-pad/stick Up hard drop, A/X rotate,
  Y/LB hold, Start play again. Assigning a binding removes it from other actions
  to avoid conflicts. Bindings persist in
  `localStorage["pi4agent_tetris_bindings_v2"]`. Reset defaults button; × removes
  binding; capture listens for next keyboard key or gamepad button/axis; Esc
  cancels capture or closes map before closing Tetris. Game update pauses while
  map is open.
- Bumped `tetris.js?v=6`, `tetris.css?v=3`, `mote.js?v=14`, `guest.js?v=9`.
- Verified map panel renders on 480×320 with all action rows, chips, + Add,
  Reset defaults, Done; capture status shows "Listening for Move Left…".
  (Remote wlrctl keyboard events are flaky across the two kiosk windows, so
  final physical key/controller capture should be confirmed on the actual
  keyboard/pad.)

### Tetris handling: DAS / ARR + release overshoot

- User observed holding Left/Right leaves one extra step after release. This is
  DAS/ARR release overshoot: the last auto-repeat fires just before the release
  is processed (especially with controller polling + display latency).
- Added MAP panel handling controls:
  - Hold delay (DAS): 60/80/100/120/160/200 ms (default 100 ms).
  - Repeat rate (ARR): 16/25/33/50/66 ms (default 33 ms); higher ms = slower
    repeat and fewer overshoots, lower = faster.
  - Saved in `localStorage["pi4agent_tetris_handling_v1"]`; Reset defaults resets
    bindings + handling.
- Stick axis bindings now use hysteresis (press > 0.55, release < 0.25, reset on
  no gamepad/clearHeld) so recentering stops movement sooner. Keyboard and
  D-pad button releases already stop immediately on keyup/poll.
- Bumped `tetris.js?v=7`, `tetris.css?v=4`. Verified MAP panel renders DAS/ARR
  selects above binding rows on 480×320; left open on SPI for tuning.

### Meadow desktop pet + guest/controller control

- Added `app/pet.py` shared `PetController`: tracks active movement sources
  (-1/0/1, 3s TTL, summed/clamped), action sequence, last action, boops count.
  API: `GET /api/pet/state`, `POST /api/pet/move`, `POST /api/pet/action`
  (actions: boop/hop/zoomies/sit/look); guest allowed under `/api/pet/`.
  Pet actions/moves touch a 25s game-active session so Mote/trivia generation
  pauses while someone is actively interacting.
- Meadow visuals: added drifting clouds (5, paused when idle), hill pan, trees
  (5+5 scrolling track), grass texture track, 9+9 flowers; scroll/track/flower/
  hill/cloud animations run only when stage has `pet-moving-left/right` or
  `pet-action-zoomies`; otherwise paused to reduce Pi GPU/CPU load (measured
  Chromium GPU/renderer dropping from ~108%/83% to ~50%/29% during idle).
- Mote pet UI (`pet.js`, shared local+guest): polls shared state ~350ms, syncs
  movement classes + action sequence; face expressions via mouth SVG paths and
  eye CSS (neutral/happy/curious/sleepy/surprised/cranky/sad); bubble emotes
  with SVG heart / ?, z, », !; animations for squish boop, hop, zoomies, sit,
  look; baseline expression follows night/mood; Mote click/tap = boop.
- Controls:
  - Local gamepad (Gamepad API): stick/dpad move, Up hop, Down sit, A boop,
    B Talk, X zoomies, Y look, Start Games, Back cycle scene. Keyboard fallback:
    arrows move/hop/sit, Space boop.
  - Guest `/guest`: floating pet control bar (◀ Hop Boop Zoom Sit Look ▶)
    posts same API; shared state mirrors on device screens.
- Responsiveness tweaks: launcher Chromium flags disable background timer
  throttling/backgrounding/occlusion; llama-server launched via `/usr/bin/nice
  -n 10` to keep UI priority. Remaining delay can occur while an in-progress
  thought/trivia generation finishes.
- Bumped `mote.css?v=11`, `pet.js?v=4`, `mote.js?v=15`, `guest.js?v=10`;
  updated meadow screenshot (`assets/screenshots/mote-meadow.png`). Tested
  shared API movement/boop, local/guest mirroring, face/action reactions on
  SPI + HDMI. Scene left on Meadow for testing.

### Auto walk, Talk auto-close, controller B debounce

- `PetController` now owns `auto_walk` (default true, synced to
  `mote_config.json:pet_auto_walk`). When no manual source is active and auto is
  on, it walks a direction for 3.5–8s then flips; pauses briefly for
  boop/hop/sit/look and for 1.5s after manual movement. `toggle_auto_walk` pet
  action toggles it from controller LB and persists via MoteEngine callback;
  Settings → Meadow pet checkbox also syncs it via `/api/mote/config`.
  Snapshot includes `auto_walk`; clients show ON/OFF emote.
- Mote page + guest page controller: LB (button 4) toggles auto walk; B Talk now
  requires ~180ms continuous press (3 polls) before opening, preventing
  controller spikes/brushes from popping Talk.
- Talk auto-close on local + guest pages: 12s idle timer closes the overlay when
  the input is empty; input/key/pointer activity resets it, non-empty draft and
  active chat streaming keep it open; after reply finishes timer restarts.
  Guest auto-close goes through closeChat (honours delete-on-close checkbox).
- Tested: default pet state auto_walk true/moving; toggle_auto_walk action
  turns config false/true and stops/starts motion; auto-walk tree scrolling
  visible across screenshots; Talk closed after idle. Bumped
  `pet.js?v=5`, `mote.js?v=16`, `guest.js?v=11`, `mote.css?v=12`.

### Optional cloud companion (local Qwen + Groq)

- User request: optional second layer where local Qwen 0.5B chats with a Groq
  cloud model (DaliCam AutoBot style). Strictly off by default in Settings; when
  enabled spawn a second Mote in a different color with its own bubble,
  alternating messages; dedicated side-by-side layout visible in all scenes
  (local + guest). Confirmed defaults: local-first starter, 5-minute pacing,
  `Cloud only` mode also available in settings, hatch/grow idea deferred.
- Added `app/companion.py` `CompanionService` (`data/companion_state.json`):
  - Pair mode local-first, strict turn gate: Groq is only called when the last
    stored message is `local`; local only when last is `cloud` (or no messages).
    One turn in flight; local failures keep turn local and never call Groq;
    cloud failures/429s failover or keep turn cloud without prompting local.
  - Cloud-only mode (Groq speaker only, no Qwen calls, no local model required).
  - Pacing: minimum gap between turns (`companion_min_gap_seconds`, default
    300s) scheduled after each stored message; daily cap is a ceiling, never a
    spending target; no catch-up after sleep/off; sleep + game overlays pause.
  - Groq quota: same 3 models/100 per day/90 switch cap as DaliCam, default
    300/day total (UTC day reset, persisted), failover on 429, headers update
    counts/limits; conservative mark-full if 429 without usage headers; daily
    counts do NOT reset on short retry/rate-limit windows. API key stored in
    `mote_config.json` (configurable in Settings; env `GROQ_API_KEY` fallback),
    stripped from all state payloads (`companion_groq_key_configured` only).
  - Local prompt: compact reply/opener prompt with Mote voice, mood, weather,
    last 4 lines, spark suggestion; Groq gets companion system prompt with
    transcript and DaliCam-compatible `reasoning_effort`/`reasoning_format`.
    Cleaner strips prompt leaks/echoes, rejects duplicates/repeated lines.
  - State payload exposes mode, messages, active/thinking/next speaker, quota
    models/used/cap/reason, timestamps, last error; guest payload gets slim
    companion state (messages/active/thinking) without quota/key info.
- Frontend: new shared `companion.js` renders optional layout; local + guest
  markup wrap existing local Mote/thought in `.presence-local` (`display:
  contents` normally) and add `.presence-cloud` (violet Cloud Mote + bubble).
  Companion mode switches `.scene` to two-column grid layout in every scene
  with scene-specific bubbles (dark classic, cream/pale-violet window,
  translucent meadow), active speaker highlight, ellipsis when thinking,
  bubble pop animation. Cloud-only hides local column + pet controls. Local
  Mote reuses existing DOM so pet expressions/actions/controller still work.
  Normal thought playback/random replay is paused while companion owns turns;
  setting off restores solo Mote. Settings section added with enable/mode/model/
  key/clear/gap/cap/status; Think now queues companion turn.
- `MoteEngine` defaults/normalization updated (`companion_*`); companion owns
  conversation while enabled (solo loop waits); server creates/starts/stops
  `CompanionService`; `/api/mote/think` allows cloud-only without local model;
  `get_payload` includes companion state; config handler wakes companion.
- Tests: unit tests with mocked urllib cover local-first gate, no Groq before
  local reply, local failure doesn't spend Groq, strict alternation, 429 model
  failover, daily cap, persistence/reload, key redaction/clear flow, cloud-only
  with model not ready, worker no-burst/games-pause/missing-key behavior; all
  pass. Headless Chromium screenshots at 480×320 and 800×480 verified pair and
  cloud-only layouts across classic/window/meadow + guest layout.
- Asset versions bumped: `mote.css?v=13`, `mote.js?v=17`, `guest.css?v=3`,
  `guest.js?v=12`, `companion.js?v=1`.

### Companion pacing + single bubble layout

- User feedback after first live pair test: wanted single full-width bubble
  (labeled Mote or Groq, alternating) like normal mode, toggleable with the two
  side-by-side bubbles; the 5-minute gap was meant only as local Qwen generation
  time, so Groq should reply **immediately** after Mote while Groq quota is
  ample, switching to timed division only when requests dip too low.
- Investigation of pending first reply: live state showed local message #1
  stored at 18:37:13 and old `next_at = last + 300s`; check at 18:41 left ~54s
  on the flat timer. No Groq error/key issue (`key_configured=True`, quota
  unused 0/271; user had set daily cap 271).
- Backend pacing rewrite in `app/companion.py`:
  - Removed flat per-turn `next_at = now + gap`; scheduling is computed
    dynamically from quota + speaker.
  - Pair mode above threshold: cloud gate = 0 → Groq replies after local reply
    (2s worker poll + ~1s API). Local turn after Groq starts on next poll and
    pays only Qwen's natural generation time.
  - Capacity = min(daily_cap, sum model soft limits). Default low-quota
    threshold 25% (`companion_low_quota_percent`, 0–90). Below/equal threshold,
    Groq gate uses timed division: awake seconds until UTC reset (sleep-aware)
    / remaining requests, floored by `companion_min_gap_seconds` (default 5m).
    Local turns still generate; only Groq's reply is paced.
  - Cloud-only mode always uses the low-quota min gap between Groq messages
    (never hammers back-to-back without local).
  - `pacing` payload added (mode immediate/quota/cloud_only/exhausted,
    capacity/remaining/reserve/interval/next_at); UI status shows remaining,
    threshold, and pacing mode; `next_at` payload computed dynamically (stale
    persisted next_at no longer blocks).
- Bubble layout setting `companion_bubble_mode` (`single` default, `double`):
  - Added shared `.companion-shared` bubble inside scene (local + guest) with
    speaker label Mote/Groq; single mode hides individual bubbles and shows
    both Motes side by side below full-width bubble; double keeps previous
    layout. Cloud bubble label changed Cloud Mote → Groq.
  - `companion.js` renders both layouts, toggles stage classes
    `companion-bubble-single/double`, labels shared bubble speaker and updates
    only on new message id. Single mode works in cloud-only (centered Groq).
- Settings: added Bubble layout and Timed division below % inputs; relabeled
  min gap as low-quota min gap; updated hints/status/meta.
- Tests: updated mocked unit + worker tests for immediate pair replies, ample
  vs low-quota gate, cloud-only min gap, threshold clamp, bubble-mode config;
  headless Chromium screenshots verified single/double layouts in all scenes,
  3.5"/HDMI, guest, cloud-only. Bumped `mote.css?v=14`, `mote.js?v=18`,
  `companion.js?v=2`; guest HTML bumped to new CSS/companion versions.

- Live verification after deploy (Pi, Qwen3.8 27B selected for Groq, single
  bubble, sleep off, cap 271): old timer had already produced cloud reply #2 at
  18:42:13 before deploy (39/270 quota used reported by headers). After restart
  local #3 generated at 18:46:15 and Groq #4 replied at 18:46:18 — **3 seconds**
  once Mote's reply existed; next speaker local with `next_at=0`, pacing mode
  `immediate`. Live single-bubble layout verified on SPI + HDMI.

### PixelJoy BLE scanner/connect + Bluetooth power toggle

- User request: add simplified DaliCam PixelJoy scanner — scan/connect and save
  for persistent reboots, plus disable / turn-off Bluetooth; omit upside-down
  FLIP; keep DaliCam colors and text sizes. PixelJoy powered on.
- Installed `python3-bleak` 0.22.3 (+ `python3-dbus-fast`) via apt on the Pi
  (PIL already present); `app/pixeljoy` vendored from DaliCam (MIT license
  included) and `app/pixeljoy_send.py` simplified from DaliCam helper (no flip,
  always font_mode=1, same 9 colors incl. Mixed/Rainbow, sizes 10/12/16 px,
  speeds 12/25/50).
- Added `app/pixeljoy_service.py`: scan subprocess parsing `name/address/model/
  RSSI`, connect saving address/model/name + enabling in `mote_config.json`,
  live helper spawning with `data/pixeljoy_live.json` + `data/pixeljoy_status.json`
  and `logs/pixeljoy.log`, monitor loop auto-restarting helper on boot/service
  restart, one-shot test stopping/restarting live helper, enable/disable
  persisted, Pi Bluetooth power toggle via `bluetoothctl power off/on`
  persisted as `bluetooth_enabled` and applied on service startup. PixelJoy
  state added to `/api/mote/state`; new local-only endpoints
  `/api/pixeljoy/{scan,connect,enabled,bluetooth,test}`; MoteEngine thought and
  companion local/cloud messages push latest text to the panel.
- UI: Settings → PixelJoy LED panel (BLE) with Enable, connected panel,
  Scan/Send test/Disable buttons, scan result rows with Connect, Color, Text
  size, Scroll speed, Bluetooth On/Off toggle, status line; settings meta line.
  No FLIP control.
- Live verification on Pi:
  - Scan found `P0AD_2207` at `5D:8A:CE:21:63:CF` (P0AD 96x16, RSSI -36) while
    powered on; one-shot `MOTE TEST` succeeded (MTU 512, write=514, 10 glyphs).
  - Connect saved address/model and started live helper: connected, uploaded
    chunks (149 chars -> 2 chunks; 83 glyphs, 12.5s next), status
    `Connected — streaming`.
  - Test endpoint sent `MOTE TEST` and restarted live helper; changed settings
    to cyan/Medium/Fast updated live text (`height=12, speed=50`) then restored
    red/Small/Normal; Disable stopped helper and Enable restarted.
  - Bluetooth off via endpoint: powered off (`Powered: no`), helper stopped,
    status `Bluetooth is off`, persisted; service restart kept Bluetooth off
    and helper stopped. Bluetooth on endpoint powered on and auto-started
    helper (connected). Service restart with saved panel/Bluetooth on
    auto-started helper and reconnected (`Connected — streaming`).
  - Relaunched both Mote windows; settings PixelJoy section rendered cleanly on
    480×320.
- Tests: `/tmp/test_pixeljoy.py` mocks subprocess/BT/Popen to cover scan parse,
  connect persistence, helper spawn/stop, live-state color/size/speed updates
  (no flip key), send_text, test/disable/enable, Bluetooth off/on guard,
  persistence config normalization; all companion/worker tests still pass.
- Bumped `mote.css?v=15`, `mote.js?v=19`.

### PixelJoy play-once/repeat, replay key, and Mote/Groq icons

- Added `pixeljoy_repeat` config/settings checkbox (default false): live helper
  tracks `done`; off sends each message's chunks once then waits (BLE connection
  stays open); on loops chunks as before. Live state now includes `speaker`,
  `repeat`, and monotonic `trigger`; helper signature includes them so config
  changes and replays restart playback from chunk 0.
- Speaker icons: custom 14×16 pixel glyphs rendered by `pixeljoy_send.py` and
  prepended/appended around every message chunk — round Mote face (eyes/mouth
  cutouts) for Mote/thoughts/local companion, cloud shape for Groq companion.
  Icons use private-use marker glyphs so `mixed` color runs and glyph counting
  stay 1:1; chunks reserve 4 chars for prefix/suffix (icon + space each).
  MoteEngine thought hook sends `speaker="mote"`; companion local `mote`, cloud
  `groq`; `_latest_message()` recovers latest text+speaker after restart.
- Replay: `PixelJoyService.replay()` increments `trigger` and writes live state
  (validates enabled/configured/Bluetooth); new `POST /api/pixeljoy/replay`;
  UI `Replay last` button; controller **RB** (button 5) and local **R** key
  call `onReplayPixelJoy` → `replayPixelJoy()` (guest pages have no callback).
- Settings PixelJoy section updated: Repeat checkbox + Replay last button;
  save/open wiring; meta/status unaffected. Bumped `mote.css?v=16`,
  `mote.js?v=20`, `pet.js?v=6` (HTML updated for cache bust).
- Live verification: with repeat off, 125-char Groq message sent chunks 1/2
  and 2/2 once then stopped; Replay API returned trigger 1 and helper
  re-sent from chunk 1 (`repeat=no trigger=1`); with repeat on helper looped
  chunk 1→2→1 (`repeat=yes`); restored repeat off. Current config left repeat
  off, color mixed (user setting), speaker groq, PixelJoy connected/streaming.
- Tests: updated `/tmp/test_pixeljoy.py` for speaker/repeat live state, replay
  trigger increments, icon glyph rendering/prefix/suffix in mixed mode, config
  repeat normalization; all companion/worker/PixelJoy tests pass.

### Qwen-only mode omits PixelJoy speaker icons

- User reported icons appearing at odd places (chunk boundaries) and asked to
  omit them in Qwen-only mode, keeping them for companion mode for a later
  investigation (cause: icons wrap every chunk; a long message split into
  chunks puts icons between chunks).
- PixelJoy service `normalize_speaker` now returns empty for unknown/empty;
  `_write_live` and `state_payload` force empty speaker unless
  `companion_enabled`; `_latest_message` returns speaker `mote` only in
  companion mode, otherwise empty; `test_text`/`replay` follow the same rule.
  MoteEngine thought hook passes `speaker=""` when companion is off (companion
  local still `mote`, cloud `groq`). Helper already treats empty speaker as no
  icons and defaults missing `speaker` to empty.
- Settings hint updated: icons in companion mode only. Bumped `mote.js?v=21`
  (HTML cache bust).
- Tests extended: Qwen-only thought sets live `speaker=""` despite caller
  speaker; latest-message recovery omits speaker when companion off; companion
  speaker restored when enabled; all PixelJoy/companion/worker tests pass.

### Thought threads + varied length (threads_enabled)

- User wanted occasional subject holding, gradual movement, varied length
  (brief/more), never stuck, past-memory returns, while keeping rambling.
  Implemented single settings toggle **Thought threads & varied length**
  (`threads_enabled`, default true in `DEFAULT_CONFIG`; off restores old
  behavior).
- `app/mote.py`:
  - Constants: `THREAD_LENGTH_OPTIONS` {1:35%,2:30%,3:20%,4:15%},
    `THREAD_COOLDOWN_THOUGHTS=24`, `THREAD_RETURN_PERCENT=10`,
    `THREAD_HISTORY_MAX=120`, length profiles brief/normal/longer with
    word targets 6–14/20–45/45–65 and max_tokens 60/100/160.
  - Helpers: `weighted_choice`, `thread_phase_for` (open→hold→drift→release),
    `content_word_set`/`thought_too_similar` (>62% overlap with last 4 thoughts).
  - Planner `_plan_thought`: source selection unchanged (`_pick_content_block`);
    internal thoughts use active thread phases or start a new weighted thread
    from spark pool (avoiding 24-thought cooldown) or 10% returning old subject
    when distant memory enabled and subject older than
    max(distant_memory_min_age, 24). Feed/memory wildcards leave active thread
    paused; threads off bypasses thread directives and uses fixed normal/100.
  - `build_thought_prompt` now takes `length_words`, `thread_subject`,
    `thread_phase`, `thread_kind`; injects compact phase directive and no prior
    thought text. Returning opening says "A subject from long ago returns".
  - `_generate_thought_locked`: up to 2 attempts; if threads enabled and thought
    too similar to recent, retry with fresh seed (force_new bypasses active
    thread and content sources), accept second attempt if still similar; only
    commits state/messages on accepted thought. Persists `active_thread`,
    `subject_last_used` (trim newest 120); clears thread on release/one-off;
    archive/history entries include `thread`, `thread_phase`, `length_mode`.
    Thread metadata logged `[thread phase: subject]`; PixelJoy sends plain text
    (icons still companion-only).
  - State sanitization for active_thread/subject_last_used; config normalization
    includes threads_enabled; update_config clears active_thread when threads
    disabled.
- UI: Settings toggle next to Thought interval + hint; JS open/save wiring;
  settings meta shows `Thought threads: on/off` and active thread progress
  `(step+1/length)`. Bumped `mote.js?v=22`.
- Tests: `/tmp/test_threads.py` covers phase mapping, similarity guard,
  weighted choices, prompt directives, integration open→hold→drift→clear,
  L=1 standalone, wildcard pauses thread, returning old subject, similarity
  retry commits only final thought, threads-off old behavior, config normalize;
  all companion/pixeljoy/thread tests pass.
- Live verification: deployed; `threads_enabled=True` with companion off.
  Thought #307 was a wiki wildcard (paused/none active); #308 internal,
  length `longer`, logged `[thread open: a loose thread]`, archive/history
  include `thread`/`thread_phase`/`length_mode`, and PixelJoy streamed it with
  `speaker=''` (no icons). That open was a weighted one-off so active_thread
  cleared; #309 hit a quotes wildcard (`longer`) and left active_thread empty.
  Multi-turn hold/drift/release verified in `/tmp/test_threads.py` (live
  probability will show multi-turn threads over time). Small follow-up
  `c401cf0` restores original spark-only selection when threads are off.

### Auto walk re-enabled, autonomous pet actions, no night-sleep face

- Diagnosis for "looks like he's sleeping just sitting there":
  1. `mote_config.json` had `pet_auto_walk=False` (likely toggled off by LB or
     Settings), so `PetController` returned `moving=False`.
  2. `pet.js baseExpression()` forced `sleepy` whenever local time label was
     `Night` (20:00–05:30); at 20:41 Mote had closed sleepy eyes even awake.
- Fixes:
  - Set `pet_auto_walk=True` live via `/api/mote/config` (persisted); default
    already true. Mote now moving on his own; guest/keyboard/controller input
    still overrides temporarily and delays next auto action.
  - Added server-side autonomous actions to `app/pet.py`: every 8–18s when
    auto-walk enabled and no manual source is active, `PetController` triggers
    a self action with weights look 40/hop 30/zoomies 20/sit 10; increments
    `seq`/`auto_actions`, sets `last_action`/`last_source="auto"`, pauses auto
    walk for the action duration (look 3.5s, hop 0.7s, zoomies 1.8s, sit 7s),
    then resumes walking. Manual moves delay next auto action by 4s; manual
    actions reschedule next auto action 8–18s out. Enabling auto walk resets
    schedule; disabling stops both movement and auto actions.
  - Removed Night `sleepy` override in `pet.js baseExpression()`; sleepy remains
    only for actual `.stage.sleeping` and `sit` action. Mood now drives the face
    at night too.
  - Settings label updated to **Auto walk & actions** with hint; meta line
    updated; `pet.js?v=7`, `mote.js?v=23`.
- Tests: `/tmp/test_pet.py` verifies auto-walk movement, manual override +
  resume delay, autonomous look/zoomies actions, action pauses, boop scheduling
  delay, toggle off/on behavior; all other test scripts pass.
- Live verification: after deploy/restart and enabling `pet_auto_walk`, pet
  state showed `auto_walk=True`, `moving=True` (direction -1 then +1),
  `auto_actions` incremented with `zoomies` then `look` from source `auto`;
  screenshot shows open awake eyes, no night-sleep face. Relaunched both Mote
  windows with `pet.js?v=7` / `mote.js?v=23`.

### Meadow sky: real sun/time-of-day, moon phase/size, live NWS weather FX

- User request: weather + time-of-day in Meadow matching real time with sun
  setting; simple snow, cloudy clouds, rain, wind if visualizable; at night a
  centered/visible moon showing actual real-time moon phase/size.
- Backend `app/celestial.py` (stdlib only): NOAA fractional-year solar position
  using configured `weather_lat`/`weather_lon` (fallback 40,-105) giving phase
  day/dawn/dusk/night, elevation, sun progress/x/y; lunar phase from synodic
  month anchored to 2000-01-06 18:14 UTC new moon, illumination, phase name;
  approximate distance series (363k–405k km), angular diameter arcmin,
  `size_scale` (~0.85–1.15), hemisphere `north`. Added `celestial` to
  `MoteEngine.get_payload` and forwarded in guest state.
- Frontend shared `app/static/scene_env.js` (`MoteScene`): timeInfo from
  celestial phase (local+guest currentTimeInfo uses it; fallback fixed MST),
  updates CSS `--sun-x/--sun-y`, `--moon-scale`, builds moon lit SVG path from
  phase/hemisphere (crescent/gibbous/quarter/full/new; dark earthshine disc),
  sets moon tooltip (phase/illumination/angular size), classifies NWS
  `short_forecast` + `wind_speed` into weather classes (rain/snow/cloudy/
  overcast/partly/fog/wind/storm; wind ≥12 mph max value or wind/breez text),
  seeds low-count rain/snow/wind particles once.
- HTML local+guest: Meadow decor adds stars, sun id, centered moon SVG, 8
  clouds (3 extra hidden until cloudy), weather fx containers (rain/snow/fog/
  wind); script scene_env.js loaded before page JS; bumped `mote.css?v=17`,
  `mote.js?v=24`, `guest.js?v=13`, `guest.css?v=4`, `scene_env.js?v=1`.
- CSS: time-of-day meadow sky/decor gradients (dawn warm, dusk purple/orange,
  night navy stars), darkening filters on landscape, sun arc via vars with
  per-phase colors, night sun hidden even under weather-partly/cloudy
  (`opacity:0 !important` fix), moon centered top 13% with size scale/phase,
  cloud density/grey for cloudy/overcast and faster clouds under wind, rain
  streaks, snow particles with two sway paths, wind gust streaks + faster
  flower sway, fog drift; weather particle animations paused unless active
  (saves CPU); night header/weather light contrast and light thought bubble.
- Tests: `/tmp/test_scene.js` checks weather classification (clear/rain/snow/
  partly/overcast/mostly sunny/storm/wind parsing), moon path distinctness and
  southern mirror, timeInfo; Python checks known new/full/quarter moon dates,
  solar noon/midnight season dates, payload. Existing thread/companion/pixeljoy
  /pet tests pass.
- Mock headless renders verified day/dusk/dawn/night, partly/overcast, rain,
  snow, wind, night rain, guest night. Live data: Mostly Clear 29°F 5 mph,
  night (sun elev -47.1°), moon Waning Crescent 33.6% lit / 30.14′ / scale
  0.971 at 396,333 km. Live SPI+HDMI screenshots verified night meadow: stars,
  centered left-lit waning moon, dark clouds, sun hidden, readable header and
  thought bubble; both Mote windows relaunched.

### Meadow ground props: little plants + tetriminos

- User request: simple ambient things for Mote to come across — random little
  plants passing by on the ground like clouds, plus some tetriminos; no
  reactions/interaction needed.
- Added a `.meadow-props` foreground layer in local + guest Meadow (after
  flowers, before weather effects) with a standard `.meadow-track`/two
  `.meadow-set` pair, so it automatically shares tree/grass ground scroll
  speed/direction (`--pet-scroll-duration`, `--pet-scroll-direction`) and runs
  while Mote walks/zoomies (auto walk is on).
- Shared `scene_env.js` `seedMeadowProps()` clones deterministic prop lists into
  both halves of the seamless track: 6 plants (sprouts, tufts, mushroom,
  flower) and all 7 tetriminoes (I/O/T/S/Z/J/L) in classic colors, positioned
  at different bottoms/heights and slight tilts. Plants are CSS-only (stem/
  leaves, layered green tuft, red mushroom cap with white spots, pink/yellow
  flower); tetriminoes are CSS grid clusters of 4 inset-shaded cells sized
  `clamp(6px,1.7vmin,9px)`.
- CSS applies day/dusk/night brightness/saturation filters like the grass;
  props stay behind Mote and weather particles. No interaction hooks.
- Tests: `scene_env.js` Node test remains green; mock headless day/HDMI/night
  renders show plants + tetriminoes in the foreground grass and dimmed at
  night. Bumped `scene_env.js?v=3`, `mote.css?v=19`.

### Story mode Phase 1 — Mote the quantum explorer

- User approved plan: third-person story narration, first-person journal/chat,
  autonomous beats, quantum principles + sci-fi, persistent world state
  separate from conversation, journal, returning visitor greeting, endless
  except sleep, top Story mode selector.
- Backend:
  - `app/story_concepts.py`: 12 quantum concepts each with real principle,
    3 manifestations, 3 objects, 2 character seeds (superposition, entanglement,
    tunneling, observation, probability/interference, decoherence, uncertainty,
    no-cloning, quantum Zeno, time dilation, wave interference, vacuum
    fluctuations).
  - `app/story.py` `StoryService`: persistent `data/story_state.json`,
    `data/story_journal.jsonl`, `data/story_presence.json`; seeded opening
    anomaly/portal; Director `_plan_beat` rotates concepts (avoid recent 3),
    beat kinds (explore/encounter/discovery/complication/decision/mystery),
    weighted events/characters/objects/mysteries, 5-beat chapters that pick a
    new location/title, branch universe, timeline active/behind, chapter
    summaries, alternate versions, future hooks; state caps. Qwen call writes
    only 2-3 sentences of third-person narration (max_tokens 85, condensed by
    sentence-overlap to ≤3 sentences/420 chars); Director supplies choice,
    next plan, and first-person journal templates (private detail/fear/
    curiosity added, not in main narration). Opening fallback story/journal if
    model reply unusable; errors persist last_error and retry.
  - Autonomous worker respects story_mode/sleep/games/model ready/inference
    lock; default interval 180s (configurable 60–1800). Story mode pauses solo
    MoteEngine loop and Cloud Companion; PixelJoy receives story text with
    speaker="" (no icons).
  - Story chat: new `story_chats` table in `guest.db` + GuestStore methods;
    separate from world state and normal guest chats. `chat_system_prompt`
    includes world card (location/universe/condition/plan/recent events/
    inventory/characters/mysteries/discoveries) with explorer rules, no AI/
    machinery mention, 1–2 sentences <30 words; max_tokens 75; saved replies
    condensed to 2 sentences/240 chars. Presence check-in track last seen per
    session; after >=10 min away appends “You're back! Something rather unusual
    happened while you were away: <latest beat summary>.” to story chat.
  - Endpoints: GET `/api/story/state`, `/api/story/journal`, `/api/story/chat`;
    POST `/api/story/mode` (local-only), `/api/story/beat` (local-only),
    `/api/story/presence`, `/api/story/chat`, `/api/story/chat/delete`; guest
    allowlist `/api/story/`; guest state includes `story`; Mote payload includes
    `story`; config `story_mode_enabled` (false default),
    `story_interval_seconds` (180 default, clamp 60–1800).
- Frontend:
  - `app/static/story_ui.js` shared: header Story button behavior (local:
    disabled→toggle on, enabled→open panel; guest: open read-only panel),
    Story panel overlay (summary, Journal/World tabs, Disable story local),
    journal fetch/render, world sections, story strip, bubble render,
    `onPayload` callback.
  - Local+guest HTML: header Story button, story-strip, story overlay; scripts
    story_ui.js; local settings Story mode checkbox + beat interval; bumped
    `story_ui.js?v=1`, `mote.js?v=25`, `guest.js?v=14`, `mote.css?v=22`.
  - Local/guest sync: story mode hides companion layout visually, suppresses
    thought playback/random replay, renders latest beat in bubble + strip,
    updates world UI; toggling off restores normal thoughts. Story chat branches
    in openChat/sendChat; local uses session `local`, guest uses guest session
    and delete-on-close includes story chats. Escape closes Story panel.
  - CSS: Story button active, story strip, Story panel summary/tabs/journal/
    world sections, story-mode bubble padding so strip does not overlap bubble;
    compact header under 520px so 6 buttons fit on 3.5" without hiding stats.
- Qwen 0.5B tuning journey (live):
  - First beat with 220 max_tokens/long prompt took 213.8s (too slow) and
    echoed prompt/journal; then shorter prompt 130 tokens produced placeholder
    junk; a concrete four-line example was copied verbatim; final approach:
    plain narration only + Director fields + journal templates + condense.
  - Final live opening beat: 99.4s, 3 condensed sentences, choice/next from
    Director, journal entry; beat generates ~97–100s, 180s cadence. Story chat
    live test: 57.2s, in-character reply, condensed saved 2-sentence history;
    world state unchanged by chat (separate conversation). “You're back!”
    presence test verified using 1000s-old timestamp and appended to story
    chat. PixelJoy received story text with speaker='' (no icons).
  - Story mode enabled live; beat #1 state/journal retained; test chat and
    presence cleared for the user; service active; both Mote windows relaunched.
- Tests: `/tmp/test_story.py` covers concepts, parser/clean, opening beat
  commit/journal/PixelJoy, custom encounter+object+mystery+alternate commit,
  chapter transition/timelines/summaries, journal endpoint order, presence
  welcome, chat prompt/rules, config normalization, state payload; all
  existing thread/companion/pixeljoy/pet/scene tests pass. Mock headless panels
  verified at 480×320/800×480 and guest; live SPI screenshot verified story
  strip, bubble, awake Mote, compact header.

### Phase 2 start — manual playback + sequential auto playback

- User asked to start Phase 2 and specified playback:
  - Header Playback selection plays messages from last local playback click up
    to the current snapshot, old→new; generation continues but display does not
    jump to new messages during playback; after playback resumes live.
  - If last playback is too old/never, start at a set point — beginning of the
    current local day.
  - Normal automatic playback between generated messages should no longer be
    random; it should read archived thoughts newest→oldest until a new message
    arrives. Manual playback old→new, auto playback new→old.
- Backend:
  - `app/message_store.py`: added `previous_thought(before_id, exclude_sources)`
    and `latest_thought(exclude_sources)` using paged reverse reads.
  - `app/story.py`: added `story_events.jsonl` archive, migration from
    `recent_events` when the file is missing, append per beat, `latest_event_id`,
    `playback_events(start_ts, boundary_id)`.
  - `app/playback.py` `PlaybackService`: per-mode persisted
    `playback_state.json` (`last_playback_at`); start = last click if within
    `PLAYBACK_MAX_LOOKBACK_SECONDS=12h`, else local day start; captures snapshot
    boundary id; story events normalized from archive, mote events collected
    backward from archive up to boundary and reversed old→new (cap 500); updates
    last_playback_at when button is hit; returns `events`, `used_day_start`,
    `start_ts`, boundary. MoteEngine wrappers added.
  - Server: `POST /api/playback` local-only; GET
    `/api/mote/messages/previous` + `/api/guest/messages/previous` (wrap to
    latest when no older); existing `/random` endpoints kept for typing game;
    PlaybackService created in main.
- Frontend:
  - New `app/static/playback_ui.js`: header Playback button (full label on
    HDMI, compact ▶ under 520px), `POST /api/playback` with current mode
    (`story` if Story mode on else `mote`), snapshot playback queue old→new,
    typewriter + scaled hold, `▶ PLAYBACK n/total` strip (story chapter/location
    or thought #id/time), progress preserved while new events arrive, second
    click stops and resumes live, finish calls poll/sync. Page JS skips normal
    bubble updates while playback active; onActiveChange stops/resets live
    playback; Story mode toggle stops playback.
  - Local+guest auto playback `playRandomPastThought` now fetches
    `/api/(mote|guest)/messages/previous?before_id=` and falls back sequentially
    through the history array newest→oldest (no random); typing game retains
    `/random`.
  - HTML: local Playback button + playback strip + playback_ui.js; bumped
    `mote.css?v=23`, `mote.js?v=26`, `guest.js?v=15`,
    `story_ui.js?v=2`, `playback_ui.js?v=1`; compact header CSS keeps 7 buttons
    + stats fitting on 480px.
- Tests: `/tmp/test_playback.py` covers sequential previous/latest skipping
  weather/chat, story event archive/playback filtering, PlaybackService story
  old→new and last-click incremental + 12h day-start fallback, mote playback
  old→new/incremental, story-disabled error; all existing story/thread/
  companion/pixeljoy/pet/scene tests pass. Mock headless playback screenshot on
  480×320 verified compact ▶ header, playback strip, bubble, stats fit.
- Live verification: deployed/restarted; story events archive size 7.7KB
  (7 beats at test time, later story reached ch.2 A Door Made of Tomorrow /
  The Hall of Frozen Chances); previous local/guest endpoints returned correct
  older thought; `POST /api/playback mode=mote` returned 348 archived thoughts
  ascending id 1→348 with day-start fallback; story playback returned 7 story
  events ascending; playback state reset afterward so user's first playback
  starts from day start. Both Mote windows relaunched (`playback_ui.js?v=1`,
  `mote.js?v=26`, `mote.css?v=23`).
- Phase 2 continues: playback is in; richer branch/timeline visualizations and
  story-specific visual backdrops remain future options.

### Phase 2 continuation — backdrops, Timeline reader, consequences/mystery tuning

- Added story-condition visual backdrops for Story mode (`story-backdrop` in
  local+guest HTML with layers/rings/particles; `MoteStoryUI.updateStoryUI`
  sets `data-story-condition` from `quantum_condition_id` and location-hash CSS
  vars `--story-shift-x`/`--story-hue`; 12 condition-specific CSS visuals +
  keyframes; hidden/off outside Story mode, paused while sleeping, reduced
  motion respected). Existing state infers `quantum_condition_id` from latest
  event if missing. Mock probability backdrop screenshot verified on 480×320.
- Timeline & branch reader:
  - Backend `StoryService.chapters_payload()` reads `story_events.jsonl`,
    groups beats by chapter, merges chapter summaries, alternate versions,
    timelines, current chapter; `GET /api/story/chapters` (guest allowed).
  - Story panel now has **Journal / Timeline / World** tabs. Timeline tab shows
    active/behind timeline branch cards, alternate versions, chapter cards with
    summary/beat counts, and a chapter reader selecting any chapter to read its
    beats (story, location, concept, choice, next plan, narration flavor) plus
    alternate notes. World tab adds resolved mysteries and decision
    consequences.
- Director tuning:
  - `NARRATION_STYLES` list; excludes recent 3 styles, stores `recent_styles`
    and per-event `style`; injected as "Narration flavor" + prompt reminder
    fresh images. Prompt max_tokens stays 85; condense ≤3 sentences.
  - Decision consequences: 22% or decision/complication beats echo an earlier
    decision into the prompt; after beat, summary stored as `consequence` +
    `consequence_chapter` on that decision (or appended consequence record if
    original aged out). Event includes `echo_choice`.
  - Mystery resolution: 12% general / 55% mystery beats / 75% chapter
    transitions can resolve an open mystery (old enough preferred); prompt says
    reveal answer; commit removes from open mysteries and appends to
    `resolved_mysteries` with resolution summary/chapter/location; event has
    `resolved_mystery`; new mystery suppressed when resolving. World tab shows
    resolved list. Expanded caps (24 decisions/chars, 16 inventory, 24
    discoveries, 10 open/12 resolved mysteries, 12 timelines/alternates, 10
    summaries) while prompt card stays compact.
  - Backend `quantum_condition_id` stored; state payload includes resolved
    mysteries, condition id. Config unchanged.
  - HTML/CSS/JS versions bumped: `mote.css?v=24`, `story_ui.js?v=3`.
- Tests: `test_story.py` extended for chapters_payload, mystery resolution,
  decision consequences, new state fields; all story/playback/thread/companion/
  pixeljoy/pet/scene tests pass. Mock Timeline panel tab renders branch cards
  (screenshot verified); live deployment checked `/api/story/chapters`: chapters
  1–3 with events/alternates, timelines Q-0/Q-2-40 behind + Q-3-56 active.
  Live beat #13 (113.9s) included `style='a small object behaving impossibly'`,
  resolved mystery `What opened the shimmering doorway in the meadow...` into
  resolved_mysteries, and echo_choice; story reached 13 beats, ch.3 The Weather
  Between Atoms / The Branching Archive. Existing live state will accumulate
  resolved mysteries/consequences as new beats generate.

### Deeper branch consequences + timeline history

- Director (`app/story.py`):
  - Ghost branch creation: on non-opening beats (always decision/complication,
    else ~32% chance when not echoing a branch), planner builds a ghost fork
    with parent universe, fork chapter/beat/location/concept, original choice,
    alternate choice (other CHOICE_SEED), generated alternate story/outcome
    template, fork event history; `fork_branch` commit assigns
    `Ghost-Q-{chapter}-{beat}`, stores branch in `timelines` (`kind='ghost'`,
    `status='ghost'`, `events=[fork event]`), appends a compatibility
    alternate version with `branch_id`, and adds `fork_branch` to the beat
    event. Timeline cap 16 preserves active branch; sanitize keeps active.
  - Ghost branch leakage: if ghost branches exist, planner chooses a branch
    not echoed in the previous chapter (always on decision/complication, else
    ~24%) and clears echo_choice; prompt injects "Ghost branch leakage: in
    another timeline (label, where ...)" plus alternate outcome and asks for a
    trace to intrude. Commit increments `echo_count`, sets `last_echo_chapter`,
    stores summary as branch `consequence` (first echo) and in `echoes`
    (last 6), and event records `echo_branch`.
  - Natural choice phrasing: added `choice_sentence()`; prompts/echo/leakage/
    journal no longer produce "Mote decides to steps..." / "chose to Mote..." /
    "chose to refuses..." grammar. Fixed alt story template capitalization.
  - `/api/story/chapters` now returns `branches`: each timeline enriched with
    `kind` and its `events` (main branches filter archived events by universe;
    ghost branches use stored fork events), plus chapters/timelines/alternates.
- UI (`story_ui.js`, `mote.css`, local+guest HTML):
  - Timeline tab branch cards are clickable buttons: active/behind main
    branches and dashed ghost branches (ghost/echo count, fork chapter,
    location, concept, alternate story). Added selected branch state, auto-
    follow active branch, and high-contrast selected styling (ghost purple).
  - Branch reader section: kind, parent, fork chapter/beat/location, original
    choice, alternate choice, alternate outcome, consequence, echoed-into
    links, and branch event history cards (uses chapterReaderText with
    resolved/echo/fork meta). Chapter reader remains below; World tab timelines
    show ghost/fork/echo info.
  - Assets bumped `mote.css?v=25`, `story_ui.js?v=4`; mock `/api/story/chapters`
    updated with branches and ghost-event fixture.
- Tests: `test_story.py` now asserts ghost fork creation/storage, chapters
  branch payload events, ghost echo prompt leakage + natural phrasing, branch
  consequence/echo history, and event echo_branch. All story/playback/thread/
  companion/pixeljoy/pet/scene tests pass. Headless mock screenshots verified
  timeline branch cards + ghost branch reader at 800×480/800×1200.

### Qwen Story output polish — truncation, repetition, narration quality

- Beat payload (`app/story.py`): `STORY_BEAT_MAX_TOKENS = 110` (was 85),
  `temperature 0.8`, `frequency_penalty 0.35`, `presence_penalty 0.15`, stop
  sequences `\n\n`, `\nSTORY:`, `\nJOURNAL:`, `\nCHOICE:`, `\nNEXT:`.
  Prompt asks exactly two complete third-person sentences (28–42 words), end
  with a period, no mid-sentence stop, one concrete action + one strange
  physical detail, fresh imagery, no prompt/note wording, no jargon/rules.
- Parsing/post-processing:
  - `parse_story_reply` strips prompt-leak lines (Quantum seed, Plan:, Recent:,
    Beat:, Choice Mote makes:, Narration flavor:, Continue the story, etc.),
    returns `truncated` flag and condenses to max 2 sentences/420 chars.
  - `condense_story` now splits sentences, keeps only sentences ending in
    `.`/`!`/`?` (drop unfinished trailing fragments), collapses repeated
    adjacent words and repeated 3–7 word phrases (`_collapse_repeats`), removes
    exact/near-duplicate sentences using word-set overlap + Jaccard, and builds
    within `max_chars` without cutting mid-sentence. If no complete sentence
    survives, returns empty and `_generate_beat` uses the complete director
    fallback.
  - `summarize_story` keeps complete sentence boundaries under the char cap or
    cuts at a word with `...`; `clean_story_text` strips leading STORY/JOURNAL/
    CHOICE/NEXT labels.
  - `_generate_beat` logs `model reply ended mid-sentence; keeping complete
    sentences only` when the `STORY` field was truncated.
- Story chat (`app/server.py` + `chat_system_prompt`): max_tokens 110 (was 75),
  temperature 0.8, frequency/presence penalties, stop `\n\n`; prompt demands
  1–2 complete sentences under 30 words ending in a period, no repeated
  wording; stored answers still run through complete-sentence `condense_story`.
- Tests: `/tmp/test_story.py` extended for truncated drops, duplicate sentence
  removal, adjacent word/phrase repetition collapse, label stripping, beat
  payload constraints (max_tokens/stop/penalties) and stricter prompt wording.
  All story/playback/thread tests pass.

### PixelJoy reset cause #2 (restart loaded regular thought) + stop-once hardening

- Found why panel played an old "regular rambling" thought after a service
  restart: `PixelJoyService._latest_message()` only considered Mote history and
  companion messages, ignoring Story mode. On restart it loaded history[0]
  ("A cold storm on the horizon...", ts 1798868725) into `pixeljoy_live.json`
  even though Story mode was active and beat #20 was newer. Fixed: when
  `story_mode_enabled` is true, include Story `recent_events[-1].story` as a
  candidate (speaker empty); candidate selection by ts now picks the story beat.
- PixelJoy panel also stops BLE advertising while looping its marquee; a
  service restart then cannot reconnect (`BleakDeviceNotFoundError`) until a
  physical power cycle. Play-once now clears via `CLEAR_DRAWING_BOARD` and then
  uploads/shows a single static blank glyph (`font_mode=0`, black) so firmware
  cannot keep looping the final chunk. Live connect scan fallback added
  previously remains. Test added for Story-mode latest-message precedence.
- Cross-beat Story echo guard from previous commit kept: `Recent:` removed from
  beat world card, `story_echoes_recent()` fallback, protagonist prompt; live
  beats #19/#20 now mention Mote and are complete (no repeat of The Quiet Twin).

### Story images (Meta) — weekly engraving gallery + local popup

- Backend `app/story_images.py` (`StoryImageService`, state dir
  `data/story_images_state.json`, images under `data/story_images/<ISO-week>/`):
  - Meta request copied from DaliCam: `POST
    https://api.meta.ai/v1/images/generations`, `Authorization: Bearer
    <meta_api_key>`, model default `muse-image-2.0` (option `muse-image-1.0`),
    `n:1`, `output_format:"jpeg"`, `response_format:"b64_json"`,
    `size:"1024x1024"`, timeout 180s; response `data[0].b64_json` decoded and
    saved as `.jpg`.
  - Style prompts copied **exactly** from DaliCam `prompt_presets.cpp`
    (Vector Sheet and Salvador Dali); user prompt appended with `"\n\n"` like
    DaliCam `build_prompt`. `story_images_style`: vector_sheet default,
    salvador_dali, or alternate (25% Dali via random). Subject prompt built
    from image-worthy story events: new_character (with state character kind/
    note/status), new_object, place_changed/chapter_transition, or
    encounter/discovery/portal/mystery kind, plus Qwen's story moment, location
    and concept. New story event fields added: `new_character`,
    `character`, `new_object`, `chapter_transition`, `place_changed`.
  - Random daily scheduling: `_prepare_locked` creates `per_day` (1–25 clamp)
    random sorted slots across remaining local day (packed with spacing if late);
    state persists slots/completed/retry/illustrated event ids; day rollover
    resets count/schedule; missed slots catch up with 45s min gap; failures
    backoff retry (30s doubling to 300s) and redact key from errors/logs.
    Selection scans last 120 story events, skips illustrated_event_ids, prefers
    latest image-worthy beat else latest unused beat.
  - Metadata sidecars include week/file/event/chapter/location/concept/kind/
    style/style_name/model/label/subject/full prompt/story excerpt; gallery
    scanner builds weeks newest first; `week_zip` returns JPGs + JSON sidecars;
    `image_path` validates ISO week + `.jpg` basename and blocks traversal.
  - `generate_now` local-only manual generation respects enabled/story/key/
    daily limit/generating and consumes next slot/quota.
- Config (`app/mote.py`): new defaults `story_images_enabled=False`,
  `story_images_per_day=5` (clamp 1–25), `story_images_style="vector_sheet"`,
  `story_images_popup_minutes=5` (clamp 0–60), `meta_image_model="muse-image-2.0"`,
  `meta_api_key=""`; validation for style/model; `meta_clear_api_key`; key
  stripped from `/api/mote/state` config with `meta_api_key_configured`;
  `MoteEngine.update_config` wakes `story_images`; local payload includes
  `story_images`; guest payload builder omits it. `story_images` generating
  contributes to local `generating`.
- Server (`app/server.py`): instantiate/start/stop `StoryImageService`; log
  status; local-only routes `/api/story/images`, `/api/story/images/file/...`,
  `/api/story/images/week/....zip`, `POST /api/story/images/generate`; `/gallery`
  static route; guests redirect `/gallery`→`/guest` and get 403 on
  `/api/story/images*` (before existing `/api/story/` guest allowlist).
- UI:
  - Local settings HTML/JS: Story images (Meta) section with enable, Meta key/
    remove key, model, style, per-day, popup minutes, Generate now, status
    line; settings meta includes story images line; key field cleared/placeholder
    after save. Config saved/reloaded; popup script local-only.
  - `story_images_ui.js`: local Mote popup thumbnail with label/CH/location/
    style, shown for `story_images_popup_minutes` remaining window, click to
    dismiss, keyed by image id; included only in `mote.html` (not guest).
  - `mote.css?v=26` popup styles; `mote.js?v=27`.
  - Main WebUI `index.html` header Gallery link; `/gallery` page
    (`gallery.html`, `gallery.js`, `gallery.css`) shows status, weekly
    sections, cards, full prompt `<details>`, Download JPG and week ZIP;
    auto-refresh 30s.
- Tests: `/tmp/test_story_images.py` covers config clamp/validation/key clear,
  MoteEngine key redaction, exact style prompts, subject prompt from creature/
  object, schedule slot count/range/sort, style alternate selection, mocked Meta
  request URL/headers/body/response decode, file+sidecar storage, state/
  illustrated ids, gallery/zip/path traversal, daily cap, day rollover, error
  response + key redaction + retry backoff, missing key; all existing tests pass.

### Story persistence verification, header Gallery overlay, sleep-aware images

- Persistence test (`/tmp/test_story.py`): reloads `StoryService` from the same
  state dir and verifies total_beats/chapter/title/location/universe/
  journal_count/next_beat_at/timelines/recent event IDs and journal entries
  survive; verifies `on_config_updated()` while Story mode off/on does not
  reset `next_beat_at` or beat count. Story state/events/journal are already
  persisted with atomic saves/fsync.
- Local Mote header **Gallery** button (`gallery-btn`; full label HDMI, `Gal`
  under 600px) added to `mote.html` (local only; not guest). It opens
  `#gallery-overlay` managed by `story_images_ui.js` (`v=3`): fetch
  `/api/story/images`, status line, weekly sections with Download week ZIP,
  thumbnail cards, metadata, prompt details, Download JPG, and a link to the
  WebUI `/gallery` page. Escape/backdrop closes; `mote.js` (`v=28`) treats the
  overlay like other overlays for Escape, f-key/fullscreen, ripple/touch, and
  pet/controller pause. Popup hides while overlay is open and while sleeping.
  CSS appended for header button responsive label + overlay; `mote.css=v=27`.
- Sleep-aware image service (`app/story_images.py`): daily random slots are
  restricted to awake intervals (sleep window subtracted from remaining day;
  handles same-day and overnight wrap sleep schedules; recalculates when sleep
  config changes via `sleep_key`); worker skips generation while
  `is_sleeping(config)`; `generate_now` returns "Mote is sleeping". State
  payload scheduling and tests cover awake intervals and overnight wrap.
- Tests: all story, story_images, playback, threads, companion, pixeljoy, pet,
  scene tests pass. Mock screenshots verified header button (480×320), gallery
  overlay with cards/downloads, local popup, settings section.

### Sleep night messages + wake 09:00 + Meta enabled

- New `app/night_messages.py` (`NightMessageService`, state
  `data/night_messages.json`, max `MAX_NIGHT_MESSAGES=100` FIFO):
  - Persistent pool `{messages:[{id,text,ts,alert}], next_id, current_id,
    next_rotate_at, next_generate_at, last_error}`; sanitize dedupes/caps,
    reload preserves pool/current. Fallback message until first generated line.
  - Worker runs only while `sleep_enabled` and `is_sleeping(config)`; rotates
    current message every `ROTATE_SECONDS=60` by cycling pool (reuses old
    lines); generates new lines with Qwen through llama-server
    (`max_tokens=65`, temperature 0.9, stop `\n\n`) using
    `manager.inference_lock`; generation interval 120s while pool <5 then 480s;
    failures backoff 120s; prevents near-duplicate lines (word overlap >=70%);
    Qwen output cleaned (strip Night message:/quotes/markdown, first complete
    sentence, 4-28 words, ASCII, max 170 chars, reject prompt leaks/questions).
  - Prompt: Mote quiet presence beside sleeper; one gentle pleasant 8-18 word
    night message; includes local time, weather snapshot (temp/forecast), recent
    messages to avoid, and active NWS alert strings ("gently acknowledge
    without alarm"). Stored message keeps alert metadata.
  - `state_payload()` exposes sleeping/message/message_id/alert/count/
    generating/last_error/next times; included in local `/api/mote/state`
    (`night`) and slim in `/api/guest/state`; local `MoteEngine` notifies
    service on config updates; server starts/stops/logs service.
- UI: local+guest `sleep-layer` now wraps breathing dot + `#sleep-message`
  (dark blue-gray `rgba(146,168,194,0.78)`, centered, readable at 480×320);
  `mote.js` v29 / `guest.js` v16 update message only while sleeping; CSS
  `mote.css` v28; guest CSS version bumped. Settings sleep hint updated.
- Tests: `/tmp/test_night.py` covers cleaning, prompt weather/alerts, mocked
  Qwen call, save/persist/rotate reuse, duplicate rejection, 100-item FIFO cap,
  MoteEngine payload integration; all tests pass.

### MOTE: Quantum Odyssey description added to README

- Added the full MOTE: Quantum Odyssey description (quantum portal, living AI
  character, Meta visual discoveries, evolving quantum universe, core
  philosophy) as a top-level README section above Screenshots, plus a mapping
  section noting tonight's implementation and gaps.
- Description notes / future ideas:
  - Salvador Dali is implemented as the Meta image alternative (and Alternate
    mode), though the original description didn't mention it.
  - "Mysterious civilizations" is a noted gap: Story director seeds individual
    characters/creatures, not civilizations/factions/societies yet.
  - Alternate realities currently exist as main timelines, alternate versions,
    and ghost branches/echoes, not separate fully playable storylines.
  - Daily Meta image limit is local-calendar-day based (with awake-hours
    scheduling), not a rolling 24h window.
  - Story chat persists per session but sends last 8 turns + world card, not
    unbounded chat history.
  - README also documents extras implemented beyond the description: weekly
    gallery/downloads/popup, sleep night messages + NWS alerts, Meadow
    sky/weather/moon, PixelJoy, controller, guest app.
