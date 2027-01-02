# Mote — An Autonomous AI Art Experiment

**A little machine with a mind of its own.**

Mote is an experimental autonomous AI presence running entirely on a Raspberry Pi 4 (4GB RAM). Powered by a locally hosted Qwen 2.5 0.5B language model, it spends its time generating an ongoing stream of strange thoughts, random observations, peculiar questions, shifting moods, and occasionally incomprehensible nonsense.

Mote doesn't wait for someone to ask it a question. It thinks on its own, continuously creating new material without human prompting. Every thought becomes part of an ever-growing archive that can be revisited, replayed, or explored.

This isn't an attempt to build a particularly useful AI assistant. It's an exploration of what happens when you give a small local language model a personality, a little autonomy, and somewhere to exist.

### What makes Mote interesting?

- **Autonomous thinking:** Generates new thoughts on its own, roughly every couple of minutes.
- **Local AI:** Runs Qwen 2.5 0.5B locally through llama.cpp. No cloud AI API required for its thoughts.
- **An evolving personality:** Develops different moods, observations, and recurring curiosities.
- **Endless archive:** Saves its thoughts and conversations for random playback and exploration.
- **Interaction:** Visitors can touch, talk to, and interact with Mote.
- **Living display:** An animated visual presence with multiple scenes, moods, and environmental awareness.

Mote is part art installation, part AI experiment, and part digital oddity.

It doesn't have a mission. It doesn't need to solve problems. It just keeps thinking.

**Sometimes what it comes up with is interesting. Sometimes it's completely ridiculous. That's the point.**

## MOTE: Quantum Odyssey

**An endless AI-generated adventure through a strange and unpredictable quantum universe.**

MOTE: Quantum Odyssey is an experimental AI-powered adventure that sends MOTE through a mysterious quantum portal into a universe governed by strange physical phenomena, impossible environments, and unpredictable realities.

Once inside, MOTE becomes an explorer in a continuously evolving world. It encounters unusual creatures, mysterious civilizations, alternate realities, strange objects, and phenomena inspired by quantum physics. There is no predetermined storyline or fixed ending. Adventures develop dynamically as MOTE explores, discovers, and interacts with its surroundings.

### A Living AI Character

MOTE isn't simply narrating a story. It is the central character living inside it.

Users can communicate directly with MOTE wherever its adventures take it. Ask questions, discuss discoveries, offer suggestions, or simply have a conversation. MOTE maintains its personality and stays in character, responding based on its current circumstances and experiences.

Its world, discoveries, encounters, and important events are maintained through persistent memory, allowing adventures and conversations to continue across sessions.

### AI-Generated Visual Discoveries

When MOTE encounters strange creatures, unusual objects, or other interesting discoveries, it can generate original images using Meta AI image generation.

Images are generated using a custom vector-sheet-inspired prompt system, giving MOTE a way to visually document the things it encounters during its travels. The current implementation uses DaliCam's exact **Vector Sheet** prompt as the default, with **Salvador Dali** available as an alternative style (and an Alternate mode that mixes mostly Vector Sheet with occasional Dali).

A configurable daily image-generation limit controls how many images MOTE can create within a 24-hour period.

### An Evolving Quantum Universe

The adventure draws inspiration from real quantum physics concepts, including:

- **Superposition:** Multiple possible versions of events and realities.
- **Quantum Entanglement:** Strange connections between distant entities and locations.
- **Quantum Tunneling:** Passing through seemingly impossible barriers.
- **Probability:** Events and outcomes influenced by uncertainty.
- **Alternate Realities:** Worlds and timelines that may differ from MOTE's own experiences.

Scientific concepts provide the foundation for a much larger science-fiction universe where imagination can take over.

### Core Philosophy

MOTE: Quantum Odyssey is designed to be an ongoing experience rather than a traditional game with a beginning and an ending.

MOTE explores, encounters things, develops experiences, remembers its adventures, and remains available for conversation.

**The universe is unpredictable. MOTE is curious. And the adventure never really ends.**

### How tonight's build maps to the Odyssey

- **Implemented and live:** persistent Story mode with 12 quantum concepts, rotating narration, image-worthy creatures/objects/machines/places, an ongoing director with no fixed ending, story chat in character with a live world card, and persistence across restarts, mode switches, and power-down. Story mode pauses during games/sleep and resumes where it left off.
- **Visual discoveries:** Meta image generation (`muse-image-2.0` default) with exact DaliCam Vector Sheet prompt + Salvador Dali alternate, 1–25 images/day (default 5) on a randomized awake-hours schedule, weekly WebUI **Gallery** (`/gallery`) with JPG/week ZIP downloads, and a local Mote header **Gallery** overlay + thumbnail popup. Guests never receive these images.
- **Extra world features beyond this description:** ghost/alternate timelines and decision consequences, resolved mysteries, real-time Meadow sky/weather/moon, PixelJoy LED status, local sleep mode with a dark breathing-dot screen and Qwen-generated night messages (including NWS alert awareness), controller support, and the guest app.
- **Future notes / slight gaps:** "mysterious civilizations" is not yet a dedicated world category (the director currently seeds individual characters/creatures, not societies/factions); alternate realities are recorded and echoed as timelines/ghost branches rather than fully separate playable storylines; the daily image quota resets on the local calendar day and schedules only awake hours rather than a rolling 24-hour window; story chat sends the latest 8 turns plus the compact world card rather than unlimited conversation history.

## Screenshots

| Classic | Window Scene |
| --- | --- |
| ![Mote classic dark scene](assets/screenshots/mote-classic.png) | ![Mote Window scene](assets/screenshots/mote-window.png) |

| Meadow Scene | Held Mood — Cranky (3.5" SPI screen) |
| --- | --- |
| ![Mote Meadow scene](assets/screenshots/mote-meadow.png) | ![Mote cranky mood on the 3.5 inch screen](assets/screenshots/mote-mood-cranky.png) |

| Guest Page (`/guest`) | Typing Game |
| --- | --- |
| ![Guest page on MOTEGuestWiFi](assets/screenshots/guest-page.png) | ![Typing game overlay](assets/screenshots/typing-game.png) |

| Trivia with Mote | Tetris vs CPU |
| --- | --- |
| ![Trivia question overlay](assets/screenshots/trivia-game.png) | ![Tetris vs CPU game](assets/screenshots/tetris-vs-cpu.png) |

## The Pi4Agent stack

Mote runs on **Pi4Agent**, a tiny, dependency-free local AI stack for running
local GGUF models with [llama.cpp](https://github.com/ggml-org/llama.cpp) on a
Raspberry Pi 4 (4 GB). It includes:

- A local chat interface served from the Pi (plain HTML/CSS/JS).
- A Python 3 standard-library server — no pip installs needed on the device.
- One supervised `llama-server` process at a time, with a **model switcher** in
  the UI (restarts the engine with the selected model).
- Streaming responses, default system prompt, temperature / max-token controls.
- A model download script that verifies size + GGUF header and supports resume.
- Reasoning output support for DeepSeek-R1 models (collapsible "Reasoning" box).

## Models

Model definitions live in [`models.json`](models.json). By default files are
expected under `~/AI/models` on the Pi.

| ID | Model | Quant | Size | Purpose |
|---|---|---|---|---|
| `qwen-0.5b` | Qwen2.5 0.5B Instruct | Q4_K_M | 469 MiB | General chat (default, best quality) |
| `smollm2-360m` | SmolLM2 360M Instruct | Q4_K_M | 258 MiB | Faster chat, lower quality |
| `smollm2-135m` | SmolLM2 135M Instruct | Q4_K_M | 101 MiB | Tiny / very fast, very simple replies |
| `falcon-h1-tiny-90m` | Falcon-H1 Tiny 90M Instruct | Q4_K_M | 56 MiB | Ultra-tiny / experimental (fastest) |
| `qwen-coder-1.5b` | Qwen2.5 Coder 1.5B Instruct | Q4_K_M | 1.04 GiB | Code |
| `deepseek-coder-1.3b` | DeepSeek Coder 1.3B Instruct | Q4_K_M | 833 MiB | Code |
| `deepseek-r1-1.5b` | DeepSeek R1 Distill Qwen 1.5B | Q4_K_M | 1.04 GiB | Reasoning |

Download or check models on the Pi:

```bash
./scripts/download-models.py --list
./scripts/download-models.py                 # all missing models
./scripts/download-models.py qwen-0.5b       # just one
./scripts/download-models.py --force qwen-0.5b
```

Only **one model is loaded at a time** because of the Pi's 3.7 GB RAM. Switching
models from the UI restarts `llama-server` with the new GGUF.

## Requirements on the Pi

- Built `llama.cpp` with `llama-server` at `~/llama.cpp/build/bin/llama-server`
  (or set `PI4AGENT_LLAMA_BIN`).
- Python 3 (present on Debian/Raspberry Pi OS) and `curl`.
- Optional PixelJoy BLE panel support: `python3-bleak` and `python3-pil`
  (`sudo apt-get install -y python3-bleak python3-pil`; already present on the
  current Pi).
- Models downloaded with `scripts/download-models.py`.

## WiFi Guest AP and `/guest` web app

- Dedicated USB dongle **wlan1** (Alfa AWUS036ACM / MediaTek MT7612U, `mt76x2u`)
  broadcasts open SSID **`MOTEGuestWiFi`** on 2.4 GHz channel 6.
- Onboard **wlan0** stays connected to home WiFi for internet (NWS/Wiki/Quotes).
- NetworkManager `ipv4.method shared` provides DHCP/NAT; gateway is
  **`10.42.0.1`** (`http://10.42.0.1:8000`).
- AP management helper: `sudo pi4agent-ap status|up|down|recreate|captive`
  (`scripts/guest-ap.sh`). The connection autoconnects on boot.
- **Captive portal:** `/etc/NetworkManager/dnsmasq-shared.d/pi4agent-captive.conf`
  sets `address=/#/10.42.0.1` (every DNS name resolves to the Pi), and the server
  listens on port 80 (systemd `CAP_NET_BIND_SERVICE`) to redirect any probe /
  browser request to `http://10.42.0.1:8000/guest`. Joining `/ clicking
  MOTEGuestWiFi` should open the guest page automatically. `sudo pi4agent-ap
  captive` rewrites the DNS config and restarts the AP connection.
- Clients on `10.42.0.0/24` (configurable `PI4AGENT_GUEST_CIDRS`) are sent to
  `/guest`; admin/settings APIs are blocked (403) for them. Guest app endpoints
  live under `/api/guest/*` and `/api/typing/scores`.
- Guest page mirrors Mote (thoughts, random replay, weather) with header
  **Games** + **Talk**, a visitor counter, a **NEW / past** playback
  indicator, and a **Guestbook** section at the bottom. No settings/sleep/exit
  controls are exposed.
- Guest chat history is stored per browser session in `data/guest.db`; the
  **Delete chat history on close** checkbox next to the chat input deletes that
  session's chat turns when the chat panel or tab closes.

## Games menu

- Header **Games** button on local Mote and `/guest` opens a compact menu with
  **Typing Speed Test**, **Trivia with Mote**, and **Tetris vs CPU** (keeps the
  3.5" header uncrowded).
- Escape closes the open game/overlay first; local Mote exits to desktop only
  when no overlay is open.

### Typing Speed Test

- Uses a random archived Mote thought (filtered to a sensible length), tracks
  live WPM / accuracy / time, and shows top scores from `data/guest.db`.
- Scores saved through `GET/POST /api/typing/scores` (`source: local|guest`).

### Trivia with Mote

- 10-question multiple-choice rounds with instant feedback, final score, and a
  local/guest leaderboard stored in `data/trivia.db`.
- **Background bank:** while no trivia game is open, a generator fills a bank
  of up to **100** unused questions. It pauses generation while a game is
  active (unless the bank is empty, so play can still make progress), and does
  nothing when the bank is full. After 20 have been used (unused reaches 80) it
  refills back to 100 in the background, with a ~28s pause between questions
  while sharing the inference lock with Mote thoughts.
- **Used once:** each question is marked used when served and kept as memory so
  it is not regenerated until storage pruning deletes it. Oldest used questions
  are deleted first when `data/trivia.db` reaches the **1 GB** storage limit
  (configurable); unused questions are kept as long as possible.
- **Accuracy guard:** Qwen 0.5B alone invented wrong facts/answers, so the
  generator draws from 113 simple verified facts in `app/trivia_facts.py` and
  makes two short model calls: rewrite the question, then list three wrong
  answers. The correct answer is inserted server-side, choices are shuffled,
  and a quick self-check rejects questions the model disagrees with.
- **Settings → Trivia:** toggle question generation, bank target (default
  100), refill threshold (default 80), and game storage limit (default 1 GB).
  Settings meta shows ready/used counts, storage, and generator status.

### Tetris vs CPU — Normal / Attack

- Browser/canvas port of `SystemScreensavers/savers/tetris_vs_cpu.py`: human
  board on the left vs CPU on the right, 7-bag randomizer, NEXT/HOLD preview,
  ghost piece, wall kicks, T-spins, levels, line/level panels, win/loss overlay.
- **Normal / Attack modes:** header buttons restart into either mode. Normal is
  a straight line race; **Attack** sends gray garbage rows to the opponent on
  every line clear (1 row per line, +1 for a T-spin; both human and CPU attack).
  Each garbage row has one gap and pushes the opponent’s board/active piece up;
  top-out loses.
- Starts directly as a player-vs-CPU game when opened; **Restart** / **Play
  again** resets the round in the selected mode. Closing stops the loop.
- T-spin detection is enabled; a successful T-spin flash updates the header to
  `T-SPIN!` and adds +1 garbage in Attack mode.
- **Performance / lag:** opening any game overlay pauses background Mote thoughts
  and trivia generation (game activity heartbeat via `/api/game/active`) so
  llama-server stops competing with Chromium; they resume after all game
  overlays close. The stale screensaver Chromium process can also be closed
  with `mote --close-screensaver` to free CPU.
- **Control map (MAP button in header):** remap any action for your play style.
  Each action accepts **multiple bindings (Dual / Alt)**: click **+ Add**, then
  press a keyboard key or controller button/stick direction; click **×** to
  remove; **Reset defaults** restores defaults. Bindings are saved per browser
  in `localStorage` (`pi4agent_tetris_bindings_v2`). Keyboard keys, controller
  buttons (A/B/X/Y/LB/RB/Start/D-pad/etc.), and stick axes are supported.
- **Handling (DAS / ARR):** adjustable hold delay (DAS, default 100 ms) and
  auto-repeat rate (ARR, default 33 ms), saved in `localStorage`
  (`pi4agent_tetris_handling_v1`). Release overshoot (one extra repeat just
  after letting go) is normal DAS/ARR release latency; a higher ARR value
  (slower repeat) reduces it. Stick axes also use release hysteresis
  (press > 0.55, release < 0.25) to stop sooner as the stick recenters.
- **Default keyboard:** ←/→ move, ↑ or Space hard drop, ↓ soft drop, X rotate
  CW, Z rotate CCW, C hold, Enter play again; Escape cancels capture/closes map
  or overlay.
- **Default controller (Gamepad API):** HORI pad via USB or Bluetooth: D-pad
  left/right and left stick move, D-pad Down / left stick Down soft drop,
  **D-pad Up / left stick Up hard drop**, A (Cross) rotate CW, X (Square) rotate
  CCW, Y (Triangle) / LB hold, Start play again (B / RB also hard drop).
  Header shows `PAD …` when Chromium detects a controller (press PS to wake the
  HORI if it is off).
- **Guest page:** shows touch controls (move, soft/hard drop, rotate, hold).
- Bluetooth note: controller is paired/trusted as `HORI Wireless Controller
  Light` (`D0:27:9D:A7:45:6D`). Plugging in USB switches it to USB/xpad mode
  and drops Bluetooth; unplug USB to use it wirelessly. Both USB and Bluetooth
  expose the same Gamepad API controls, so if one feels laggy compare the other
  while checking Pi CPU load (`top` / `/api/mote/state`).

## Meadow desktop pet & Mote controller

- **Meadow world:** parallax drifting clouds, rolling hills, scrolling trees and
  flowers, foreground grass; scroll motion runs only when Mote is walking or in
  zoomies so idle CPU stays low. Mote stays centered while the world moves.
- **Mote pet:** current blob with bounce/walk/lean, hop, sit, look, zoomies,
  boop squish and face expressions (neutral, happy, curious, sleepy, surprised,
  cranky, sad) plus small emote bubbles (heart, ?, z, etc.). Pure ambient
  personality — no hunger/stat decay/death in this first pass.
- **Auto walk & autonomous actions:** on by default (`pet_auto_walk` config /
  Settings → Meadow pet → **Auto walk & actions**); Mote wanders on his own,
  pausing briefly for actions, and does **self-initiated actions** every ~8–18s
  (weighted look 40%, hop 30%, zoomies 20%, occasional sit 10%). Autonomous
  actions and walking are server-side, so they continue with no keyboard/mouse
  attached. Keyboard, controller, or guest web input temporarily overrides
  movement/actions and postpones the next autonomous action; guest/local actions
  mirror on all screens. Turn **Auto walk & actions** off (or press LB on a
  connected controller) to stop autonomous behavior and steer manually.
- **No time-of-day sleep face:** Mote no longer forces sleepy eyes just because
  it is evening/night — the face follows mood (sleepy only for the actual sleep
  schedule or sit action).
- **Local controls:** HORI controller (Gamepad API) or keyboard:
  - Left stick / D-pad left-right or keyboard ←/→: walk (overrides auto walk)
  - D-pad Up / stick Up or ↑: hop
  - D-pad Down / stick Down or ↓: sit
  - A/Cross or Space: boop; X/Square: zoomies; Y/Triangle: look
  - LB: toggle auto walk (shows ON/OFF emote)
  - RB: replay the last PixelJoy message (local **R** key also works)
  - B/Circle: Talk (requires ~180ms solid press to reject controller spikes);
    Start/Options: Games menu; Back/Share: cycle scene
- **Guest controls:** `/guest` has a floating control bar (◀, Hop, Boop, Zoom,
  Sit, Look, ▶). Guests and local controls post to the same shared pet state
  (`/api/pet/*`), so a visitor's boops/movement are mirrored on the installation
  screens and vice versa. Clicking/tapping Mote also boops.
- **Responsiveness:** pet interactions briefly pause background thought/trivia
  generation and llama-server now starts at `nice -n 10`; the launcher also
  disables Chromium background timer throttling so the unfocused SPI window
  still polls and mirrors guest interactions. An in-progress generation may
  still delay the first reaction until it finishes.

## Optional Cloud Companion (local Qwen + Groq)

Mote can optionally be joined by a second, violet **Cloud Mote** in a dedicated
side-by-side chat layout. It is **off by default** — no Groq calls, API key
needed, or second Mote appear until enabled in **Settings → Cloud companion**.

- **Pair mode (default when enabled):** local Qwen Mote starts, then Groq
  replies, alternating messages. The layout appears in every scene (Original,
  Window, Meadow) and is mirrored on `/guest`.
- **Bubble layout (setting):**
  - **Single bubble (default):** one full-width bubble above the two Motes,
    labeled **Mote** or **Groq** for each alternating reply. This gives every
    reply the same wide window as normal Mote mode.
  - **Two bubbles:** side-by-side Mote / Groq bubbles above each Mote.
- **Strict turn-taking:** Groq is never called again until the local Mote has
  produced and stored its reply; local Qwen is not prompted again until Groq has
  replied. If local generation fails, the turn stays with local and no Groq
  request is spent. One request in flight at a time; active games/sleep pause
  the conversation.
- **Cloud only mode:** Groq speaks alone without local Qwen (for demo/testing
  without the slow local generation). In this mode the local Mote and pet
  controls are hidden, and the low-quota min gap always paces Groq.
- **Quota-aware pacing:**
  - While remaining Groq/day capacity is **above the timed-division threshold**
    (default **25%** of effective capacity), **Groq replies immediately after
    Mote** — no fixed 5-minute wait (local Qwen's own generation time is the
    only delay before Mote's message appears).
  - Once remaining capacity drops to/below that threshold, Groq replies switch
    to **timed division** across the remaining awake time until the UTC daily
    reset (honoring the sleep schedule), never faster than the **low-quota min
    gap** (default 5 minutes). Local Mote can still generate its next reply;
    only Groq's response is held to the paced slot.
  - The daily cap and minimum gap are ceilings, not targets: unused requests
    are never spent to catch up. Live status shows quota remaining, threshold,
    and whether pacing is immediate or timed.
- **Groq quota / failover:** shares DaliCam AutoBot's rules — 3 models
  (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`), 100/day
  each with a **90/model switch cap**, total daily cap default **300** (UTC day
  reset), and automatic failover on HTTP 429. Usage persists across restarts in
  `data/companion_state.json`. The stored API key is never returned by state
  APIs; `GROQ_API_KEY` in the environment works as a fallback.
- **Settings → Cloud companion:** enable toggle, mode (`Local + Cloud` /
  `Cloud only`), bubble layout (`Single` / `Two bubbles`), Groq model selector,
  API key (leave blank to keep saved key, or use **Remove saved key**),
  low-quota min gap, daily request cap, timed-division threshold %, and live
  status (key saved/missing, Groq used/cap today, pacing, thinking/next turn,
  last error).
- **Prompts:** local Qwen gets a compact 1–2 sentence conversational prompt
  with Mote's mood/weather and the last few lines; Groq uses a companion voice
  prompt with the recent transcript. Messages are stored in
  `data/companion_state.json` (last 24) and shown on local + guest screens.
- Config keys: `companion_enabled` (default `false`), `companion_mode`
  (`pair`/`cloud`), `companion_bubble_mode` (`single`/`double`, default
  `single`), `companion_groq_model`, `companion_groq_api_key`,
  `companion_min_gap_seconds` (low-quota floor, default `300`, clamp 30–86400),
  `companion_daily_cap` (default `300`), `companion_low_quota_percent`
  (default `25`, clamp 0–90). While the companion is enabled it owns
  conversation turns instead of the solo thought loop.

## Story mode — Mote the quantum explorer

Selectable at the top with the header **Story** button (and in Settings → Story
mode). Off by default; when turned on, Story mode replaces regular solo thoughts
with an endless, persistent quantum adventure and pauses the Cloud Companion.

- **Opening:** Mote finds an unexplained shimmering anomaly in the meadow — a
  patch of grass and air existing in two places at once — and steps through a
  doorway of folded light into the quantum world.
- **Quantum foundation:** a curated library of 12 real principles
  (`app/story_concepts.py`) — superposition, entanglement, tunneling,
  observation/measurement, probability & interference, decoherence, uncertainty,
  no-cloning, quantum Zeno effect, time dilation, wave interference, and vacuum
  fluctuations — each with one-sentence real grounding plus strange
  manifestations, objects, and characters. The Director rotates concepts so
  they don't repeat too quickly, then lets science fiction take over.
- **How it runs:** a Python **Story Director** owns a persistent world state in
  `data/story_state.json`; Qwen 0.5B narrates one beat at a time in a compact
  call (two sentences, third person about Mote). The Director records the
  decision/choice, next plan, discoveries, characters, objects, unresolved
  mysteries, timelines, alternate versions, and chapter summaries. A new beat
  is generated autonomously every **3 minutes by default** (configurable 1–5
  min in Settings), paused during sleep and active game overlays.
- **Continuity state (separate from chat):** chapter/title, current location,
  universe/branch, quantum condition, plan, inventory, discoveries, characters
  (status/notes/last seen), unresolved mysteries with clues, decisions,
  timelines (active/behind), alternate versions of events, recent events,
  future hooks, chapter memories, used concepts. Lists are capped and chapters
  compress into summaries so the prompt stays compact.
- **Never acknowledges machinery:** prompts define Mote as an explorer (not an
  AI assistant), ban mention of AI/models/prompts/chapters/story generation,
  and allow Mote to be confused, surprised, or mistaken.
- **Visual backdrops (by quantum condition + location):** while Story mode is
  active, a `story-backdrop` layer draws condition-specific ambient visuals
  behind the Mote/bubble in any scene: superposition (doubled flickering
  possibilities), entanglement (paired linked lights), tunneling (pulsing
  portal rings), observation (watching iris/vignette), probability (unlikely
  objects drifting upward), decoherence (settling dust/haze), uncertainty
  (wavering bands), no-cloning (imperfect twin shapes), Zeno (frozen rings),
  time dilation (warped rings/light), interference (moving wave bands), and
  vacuum fluctuations (borrowed bubbles). The location string also hashes into
  a per-location shift/hue so the same condition varies by place. Animations
  pause when Story mode is off or sleeping, and respect reduced-motion.
- **Journal:** every beat appends a first-person private entry to
  `data/story_journal.jsonl` (chapter, title, location, universe, concept, and
  personal thought/detail). The Story panel has three tabs:
  - **Journal:** newest-first private entries.
  - **Timeline:** clickable branch cards for main timelines (active/behind)
    and **ghost branches** — paths Mote did not take — followed by a **branch
    reader** and a **chapter reader**. Ghost branches record a fork point
    (parent timeline, chapter/beat, location, concept), the original and
    alternate choice, a short alternate outcome/story, any consequence/echo
    history, and their own branch event history. Selecting any branch shows its
    metadata and recorded events; selecting a chapter shows every archived main
    beat (story, location, concept, choice, next plan, narration flavor,
    mystery resolution, echoed choice/branch, fork created) plus alternate
    notes. Backed by `GET /api/story/chapters` (returns both `chapters` and
    enriched `branches`).
  - **World:** current situation, inventory, characters, unresolved and
    **resolved mysteries** with answers, discoveries, decisions (including
    recorded consequences), timelines, alternate versions, and chapter memories.
- **Narration tuning, consequences & branch history:** each beat gets a
  rotating narration flavor (quiet wrong detail, sudden light/air change,
  wrong-direction sound, impossible object, uncertain perception, etc.) to
  diversify Qwen's prose; choice phrasing in prompts/journals is natural
  ("Mote chooses to…", not "Mote decides to Mote…"). Story beats now use a
  110-token budget with stop sequences and frequency/presence penalties, and
  the prompt asks for exactly two complete sentences (28–42 words) with no
  repeated phrases and no mid-sentence stop. Post-processing strips prompt-leak
  lines, drops unfinished trailing sentences, collapses repeated words/phrases,
  removes duplicate/near-duplicate sentences, omits prior-beat prose from the
  beat world card, detects cross-beat echo (word overlap or repeated 8-word
  sequences) and falls back to a complete director beat, and falls back to a
  complete director beat if no complete sentence remains. Story chat uses the same
  complete-sentence cleanup with a 110-token budget and blank-line stop. Decisions can echo into
  later beats: an earlier choice is injected as a consequence prompt and the
  resulting story summary is stored on that decision. Ghost branches are
  created on decision/complication beats (or by chance): they capture an
  alternate choice + short alternate outcome and are stored with fork
  metadata and branch events. Later beats can suffer **ghost branch leakage**
  (a trace of an unchosen branch intrudes into the main narrative); the result
  is saved as the branch's consequence and echo history, and the beat records
  `echo_branch`. Open mysteries gain clues and are resolved periodically
  (higher chance on mystery beats/chapter transitions), moving to
  `resolved_mysteries` with their answer. Caps: 24 decisions/characters, 16
  inventory, 24 discoveries, 10 open/12 resolved mysteries, 16 timelines
  (active branch preserved), 12 alternates, 10 chapter summaries; prompt world
  cards stay compact.
- **Story chat:** when Story mode is on, **Talk** switches to Story Mote. The
  prompt gets the live world card plus separate per-session story chat history
  (stored in `guest.db`'s `story_chats` table, never merged into world state).
  Mote answers in first person about adventures, discoveries, fears, and
  curiosities; story chat outputs are condensed to two sentences. Guest chat
  deletions respect the delete-on-close checkbox for story chats too.
- **Return greeting:** presence timestamps are tracked per session
  (`data/story_presence.json`). Returning to Talk after ≥10 minutes away appends
  a “You’re back! Something rather unusual happened while you were away: …”
  message using the latest story beat summary.
- **Header/UI:** header **Story** button toggles Story mode on when off; once
  on, it opens the Story panel (Journal / World / **Disable story** for local;
  guest gets the read-only reader). A compact strip shows
  `CH n · title · location`; the main bubble shows the latest story beat.
  Story chat has its own history and ignores normal thought playback/random
  replay until Story mode is disabled (state persists).
- **PixelJoy:** newest story beat is sent as plain text (no speaker icons in
  Story mode).
- **Sleep mode (Story + Meadow):** when `sleep_enabled` is on during the
  local schedule (default **01:00–09:00** when enabled), all Mote screens enter
  a near-black sleep screen (`#010203`) with a small centered breathing dot and
  a dim-but-readable Qwen-generated night message. The meadow/sky/weather/pet,
  story backdrop, HUD, thought/Story bubble, and playback all hide; header
  controls stay faintly available on hover. Story, regular Mote thoughts,
  Cloud companion, trivia generation, and Story image generation all pause
  (image slots are scheduled only in awake hours; manual Generate is blocked),
  and Story/PixelJoy stay quiet. Touches are still counted. At wake
  (**09:00**) Meadow returns with the current real-time sky, the latest beat
  reappears, and the overdue Story beat generates shortly after (then normal
  3-minute cadence).
- **Night messages:** a persistent pool in `data/night_messages.json` (max
  **100**, oldest deleted FIFO once full) is rotated every **60 seconds** on the
  sleep screen. Qwen slowly generates new calm night lines in the background
  during sleep (faster while the pool has fewer than 5 lines, then roughly
  every 8 minutes), saved for reuse; the prompt includes current time/weather
  and any active **NWS alerts** so lines can gently acknowledge them without
  alarm. A built-in fallback line ("The meadow is quiet. The stars keep
  watch.") shows until the first line is available. Both local Mote and guest
  sleep screens display the same current night message in dark blue-gray text.
- **Persistence:** Story progress lives in `data/story_state.json`
  (`next_event_id`, beat count, chapter/beat count, location, universe,
  plan, characters, inventory, mysteries, discoveries, decisions, timelines,
  recent events, `next_beat_at`), with append-only journals/events and fsync;
  restarting the service, switching Story mode off/on, or powering down
  resumes from the last committed beat instead of starting over. A beat that
  was interrupted before commit is simply regenerated on the next run. When
  Story mode is switched off, Story pauses and regular Mote thoughts resume;
  switching it back on resumes the saved adventure. During sleep the Story
  loop pauses and `next_beat_at` is preserved; on wake the overdue beat
  generates and the normal cadence continues.

### Playback (Story + normal Mote stream)

The local header has a **Playback** button (shows a compact ▶ on the 3.5"
screen; full label on HDMI). Clicking it starts an old → newest playback of
messages generated since the last time Playback was pressed; pressing it again
stops playback and returns to live.

- **Snapshot semantics:** at click time the server returns messages up to the
  current event/message id and saves `last_playback_at`. Generation continues
  normally in the background, but the bubble does not jump to new messages
  during playback. Once playback reaches the snapshot end, the UI resumes live
  streaming at the newest message automatically.
- **Start point:** normally the timestamp of the previous Playback click
  (messages strictly after it). If Playback has never been pressed, or the last
  press was more than **12 hours** ago, playback falls back to the beginning of
  the current local day (00:00) instead. State lives in
  `data/playback_state.json` per mode (`story`/`mote`).
- **Story mode playback:** replays archived story beats (full narration with
  chapter/location progress strip). Story beats are archived in
  `data/story_events.jsonl` (migrated from existing recent events on upgrade).
- **Normal Mote playback:** replays archived thoughts old → new. **Automatic
  playback between new thoughts is now sequential newest → oldest** (via
  `/api/mote/messages/previous` / `/api/guest/messages/previous`), skipping
  weather/NWS-sourced thoughts like before, instead of picking random archive
  thoughts. New thoughts still interrupt and become the newest live message.
- **Playback UI:** typewriter text, hold time scaled to message length,
  `▶ PLAYBACK n/total` strip (chapter/location for story, message id/time for
  thoughts), active button highlight, stop on second press. New events keep
  arriving silently until playback finishes, then normal streaming continues.
- **Endpoints:** `POST /api/playback` (`{"mode":"story|mote"}`, local only),
  `GET /api/mote/messages/previous?before_id=`,
  `GET /api/guest/messages/previous?before_id=`. The old `/random` endpoints
  remain for the typing game only.

### Story mode APIs & config

- `GET /api/story/state` — current story payload
- `GET /api/story/journal?limit=100` — journal entries newest first
- `GET /api/story/chapters` — chapters/beats, timeline branches, alternate versions for the Timeline reader
- `GET /api/story/chat?session_id=` — story chat history
- `POST /api/story/chat` — stream story chat (`session_id`, `message`)
- `POST /api/story/chat/delete` — clear a story conversation
- `POST /api/story/presence` — check-in / returning-visitor greeting
- `POST /api/story/mode` — enable/disable Story mode (local admin only)
- `POST /api/story/beat` — queue next beat immediately (local admin/test)
- Config keys: `story_mode_enabled` (default `false`),
  `story_interval_seconds` (default `180`, clamp 60–1800).

### Story images (Meta) & weekly gallery

Optional engraving-reference image generation during Story mode using Meta's
image API (same request pattern as DaliCam):

- **Settings → Story images (Meta):** enable, Meta API key (stored server-side;
  never returned in API payloads — only `meta_api_key_configured`), Meta model
  (`muse-image-2.0` default, `muse-image-1.0` option), image style
  (**Vector Sheet** default, **Salvador Dali**, or **Alternate** — mostly
  Vector Sheet with occasional Dali), images per day (default **5**, clamp
  **1–25**), local popup minutes (default **5**, clamp **0–60**), and a
  **Generate one now** button (counts toward the daily quota). Requires Story
  mode on and a saved Meta key.
- **Prompting:** the Vector Sheet and Salvador Dali style prompts are copied
  **exactly** from DaliCam's `prompt_presets.cpp`; the beat's subject prompt is
  appended after a blank line (matching DaliCam's `style_prompt + "\n\n" +
  subject`). Subjects come from image-worthy Story beats (new creature /
  character, new object or machine, place/chapter changes, encounter/discovery/
  portal/mystery beats) using the beat's `new_character`/`new_object`/location/
  concept fields plus Qwen's narration.
- **Random daily schedule:** each local calendar day gets a randomized set of
  time slots spread across the remaining **awake** day (when sleep is enabled,
  slots exclude the sleep window) for the configured 1–25 image count. Slots
  are persisted in `data/story_images_state.json`; missed slots are caught up
  (with a small minimum gap), failures retry with backoff, and the cap is
  strictly enforced. Story events already illustrated are tracked
  (`illustrated_event_ids`) so the same beat is not reused. Manual **Generate
  one now** consumes the next slot/quota and is blocked while Mote is sleeping.
  The image worker pauses during sleep and resumes on wake.
- **Storage:** `data/story_images/<ISO-week>/<timestamp>-beat<id>-<style>.jpg`
  plus `.json` sidecar metadata (subject, full prompt, style, model, chapter,
  location, event id, story excerpt). Files are never auto-deleted.
- **Local Mote popup + header Gallery button:** when Story images are enabled,
  a local-only thumbnail popup appears for the newest image (default 5 minutes,
  configurable 0–60; click to dismiss). The local Mote header now has a
  **Gallery** button (`Gal` on the narrow 3.5" screen) that opens an in-Mote
  weekly gallery overlay with thumbnails, prompt details, **Download JPG**, and
  **Download week ZIP**; it also links to the full WebUI `/gallery` page.
  Guests never receive `story_images` payloads or the button/overlay. The
  popup is suppressed while Mote is sleeping or the gallery overlay is open.
- **WebUI weekly gallery:** main WebUI header link **Gallery** → `/gallery`
  (local-only; guests are redirected to `/guest` and image APIs return 403).
  Shows status (enabled/key/model/style/today count/next slot/error), weekly
  sections, thumbnail cards with metadata and full prompt, **Download JPG**,
  and **Download week ZIP** (JPGs + sidecar JSONs). Backed by local-only
  `GET /api/story/images`, `GET /api/story/images/file/<week>/<file>`,
  `GET /api/story/images/week/<week>.zip`, and
  `POST /api/story/images/generate`.
- **Config keys:** `story_images_enabled` (default `false`),
  `meta_api_key`, `meta_image_model` (`muse-image-2.0`), `story_images_style`
  (`vector_sheet`), `story_images_per_day` (`5`), `story_images_popup_minutes`
  (`5`).

## PixelJoy LED panel (BLE)

Optional BLE LED marquee panel support, simplified from DaliCam's PixelJoy
bridge. The tested panel is **`P0AD_2207`** (96×16, address
`5D:8A:CE:21:63:CF`), but any panel in the bundled `devices.json` model table
works.

- **Settings → PixelJoy LED panel (BLE):**
  - **Enable PixelJoy** checkbox (saved; off by default if never configured).
  - **Repeat last message** checkbox (default **off**): off plays each new
    message once (all chunks), then clears the display / shows a static blank
    glyph so the panel marquee does not keep looping the final chunk; on loops
    the last message until a new one arrives.
  - **Scan panels** finds nearby PixelJoy panels (BLE scan ~8s), lists name,
    address, model/size, and RSSI; **Connect** saves address + model PID + name
    and starts the live stream.
  - **Connected panel** shows the saved panel; the address/model/name persist
    in `data/mote_config.json` and the helper auto-connects after service
    restarts/reboots.
  - **Replay last** re-sends the last message; the controller **RB** button
    (and local **R** key) also triggers replay. A replay restarts all chunks
    from the beginning even when Repeat is off.
  - **Send test** sends `MOTE TEST` to the saved panel.
  - **Disable PixelJoy** stops/ disconnects the BLE stream while keeping the
    saved panel and Bluetooth on.
  - **Color:** Red, Green, Blue, Cyan, Yellow, Orange, Purple, White, or
    Mixed / Rainbow (same 9 presets as DaliCam).
  - **Text size:** Small (10px), Medium (12px), Large (16px) — same as DaliCam.
  - **Scroll speed:** Slow (12), Normal (25), Fast (50) — same as DaliCam.
  - Upside-down **FLIP is intentionally omitted** (text always scrolls left in
    `font_mode=1`, mounted upright).
  - **Bluetooth** shows On/Off and toggles the Pi Bluetooth radio
    (`bluetoothctl power off/on`). The desired state persists across reboots;
    turning Bluetooth off also pauses PixelJoy and wireless controllers (USB
    controllers still work). Turning Bluetooth on restarts PixelJoy if enabled.
- **Content + speaker icons:** the panel shows the latest Mote thought and,
  when the Cloud Companion is enabled, the latest local/Groq companion message.
  **In companion mode** each message chunk is wrapped with a custom pixel icon:
  a round **Mote** face for Mote/local companion lines and a **Groq** cloud for
  Groq companion replies. **In Qwen-only mode (companion off) the icons are
  omitted.** Long messages are split into panel-sized chunks (reserving room
  for icons + seam spacer when active) on the live BLE connection; chunks are
  sent once per new message by default (or looped when Repeat is on). Minimum
  visible length is ~99 text chars per chunk on non-600 panels. A blank spacer
  glyph keeps the scroll seam clean. Mote/companion updates replace the live
  text immediately; surviving a restart shows the latest Story beat when Story
  mode is active, otherwise the latest Mote/companion message. The helper
  falls back to scanning by panel name when the saved address is not found.
- **Implementation:** `app/pixeljoy_service.py` manages scanning, Bluetooth
  power, the persistent live-state file (`data/pixeljoy_live.json`), status
  (`data/pixeljoy_status.json`) and the helper subprocess (log:
  `logs/pixeljoy.log`). `app/pixeljoy_send.py` is a simplified copy of
  DaliCam's helper (MIT); `app/pixeljoy/` contains the vendored PixelJoy
  protocol/client package (`LICENSE` included, MIT, Rob Gray). The helper keeps
  one BLE connection open, forces large write chunks (MTU 512), fits glyphs to
  the panel height, and reconnects automatically.
- **Dependency on the Pi:** `python3-bleak` (already installed via apt); Pillow
  (`python3-pil`) is also required. The server does not run BLE itself — it
  only launches the helper for scan/test/live modes, and pauses the live helper
  while scanning/testing.
- **Config keys:** `pixeljoy_enabled`, `pixeljoy_repeat` (default `false`),
  `pixeljoy_address`, `pixeljoy_model`, `pixeljoy_name`, `pixeljoy_color`,
  `pixeljoy_font_size`, `pixeljoy_speed`, `bluetooth_enabled` (default `true`).
  API: `POST /api/pixeljoy/scan`, `/api/pixeljoy/connect`,
  `/api/pixeljoy/enabled`, `/api/pixeljoy/bluetooth`, `/api/pixeljoy/test`,
  `/api/pixeljoy/replay` (local/admin only; guest clients are blocked).
  PixelJoy state is included in `GET /api/mote/state` under `pixeljoy`.

## Mote (autonomous presence) — `/mote`

V1 of the art-piece mode, adapted from DaliCam's AutoBot to run on the local
model instead of Groq:

- Open `http://<pi-ip>:8000/mote` (or click **Mote** in the chat header).
- A small presence thinks privately on a loop (`MOOD / THOUGHT / WONDER`), keeps
  mood, recent thoughts, wonderings, thought count, birth/boot time and pending
  touches in `data/mote_state.json`. New thoughts arrive roughly every 2 minutes
  (default 90s pause after a ~30s thought).
- **Message library:** every thought and Mote chat turn is saved to segmented
  JSONL files under `data/messages/`. Default storage limit is **50 GB**
  (configurable in settings); oldest segments are auto-deleted above the limit.
- **Random playback:** between new thoughts, Mote plays a random archived
  thought from the past (avoiding the current one) instead of cycling only the
  last 12. Archived weather-feed thoughts (`source: nws` / `weather`) are
  skipped so stale weather messages are not replayed (new live thoughts still
  show normally; `include_weather=1` on the random API overrides this for
  debugging).
- **Read chat:** settings → **Read chat** opens a scrollable reader over the
  whole archive, newest first, with a **Load older** button.
- **Weather (NWS):** set latitude/longitude in settings; a visual weather icon
  + temperature/conditions shows bottom-left, active NWS alerts show in red,
  and weather/alerts are included in the thought prompt. Refresh defaults to
  30 minutes. US locations only.
- **Thought threads & varied length** (settings → **Thought threads & varied length**, default **on**):
  - Controls subject momentum without feeding prior thought text back to Qwen
    (which caused verbatim echoing). A new thought may open a small subject
    thread from the spark pool (or occasionally an old subject from memory) for
    a weighted 1–4 thoughts: **35% one-off**, **30% two**, **20% three**,
    **15% four**.
  - Thread phases: **open** (notice the subject) → **hold** (stay, add a new
    concrete detail, no repeated wording) → **drift** (let the subject lead to a
    nearby association) → **release** (leave it behind for a fresh small thing;
    used for 4-thought threads). After the final turn the thread clears.
  - Feed/weather/distant-memory sources act as wildcards: they generate a
    standalone source-based thought and pause any active thread for that turn.
  - **Varied length:** each thought picks Brief (6–14 words, max 60 tokens;
    30%), Normal (20–45 words, max 100 tokens; 50%), or Longer (45–65 words,
    max 160 tokens; 20%). Threads disabled restores the original fixed 20–45
    word, 100-token free-association behavior.
  - **Never stuck:** subjects go on a 24-thought cooldown (`subject_last_used`,
    capped at 120 subjects), threads hard-cap at 4 thoughts, and a cheap
    content-word overlap check (>62% overlap with the last 4 thoughts) triggers
    one retry with a fresh seed.
  - **Returning old subjects:** when distant memory is enabled, a new thread has
    a 10% chance to bring back a subject older than `distant_memory_min_age`
    (minimum 24 thoughts old) with a “subject from long ago returns” opening —
    a fresh angle, not a copied thought.
  - State persists in `mote_state.json` (`active_thread`,
    `subject_last_used`); history/archive entries include `thread`,
    `thread_phase`, and `length_mode` for inspection. Settings meta shows the
    active thread and progress. Config: `threads_enabled` (default `true`).
- **Feed mix:** Wiki, Quotes, and NWS feed can each be toggled on/off with a
  per-source chance-per-thought percentage. Jokes are intentionally omitted.
- **Distant memory** (settings → **Distant memory**): a separate per-thought
  chance (default **12%**) to draw an archived thought older than a chosen age
  (default **50 thoughts**). Small models copied full old thoughts verbatim, so
  the prompt receives only a sparse four-word trace from the old thought (for
  example `light, shadows, cold, window`) and is told to let it subtly color a
  new thought rather than repeat or list it. Source is shown as `memory`.
- **Cosmetics / header:** Mote has a sinewave mouth; top-left **MST clock**;
  a compact hardware line (`temp · RAM used/total · load`) from the Pi
  (hover/title shows detailed temp, RAM %, load 1/5/15, disk free, uptime); a
  **visitor bell** when someone is connected to `MOTEGuestWiFi` or active on
  the guest page; and a playback badge showing **★ NEW #id** when a brand-new
  thought is playing vs a history-icon **#id · time** badge for archived
  replays (with full timestamp in the tooltip; older dates show the date).
- **Scenes** (settings → Display → **Scene**, also mirrored on `/guest`):
  - **Original (dark)** — the default starfield screen.
  - **Window Scene** — Mote sitting on a table, cream thought bubble in the top
    half, and a window showing the MST time-of-day sky (dawn/day/dusk/night)
    plus current NWS weather icon/condition/alerts.
  - **Meadow** — rolling hills, parallax trees and flowers, and Mote centered
    on the grass as a desktop pet (expressions, autonomous/guest/controller
    actions). The sky follows the **real local solar time and lat/lon**
    (day/dawn/dusk/night gradients) with the sun moving across the sky and
    setting on the west side; at night the scene turns to a starry sky with a
    centered **moon showing the actual lunar phase and apparent size** (phase
    and distance/size approximated from the current date, e.g. waning crescent
    with its true illumination side). Live NWS conditions add simple weather
    effects: extra/grey clouds for cloudy/overcast, rain streaks, snowflakes,
    fog, and wind gusts (plus swaying flowers/faster clouds); wind is inferred
    from NWS wind speed ≥12 mph or wind/breeze text. Both local and `/guest`
    render the same sky/weather from the shared `/api/mote/state` celestial
    payload. Night boosts header/weather contrast and keeps the thought bubble
    light for readability.
  - **Ground props:** tiny plant variants (sprouts, tufts, mushrooms, flowers)
    and all seven tetrimino shapes (I/O/T/S/Z/J/L, in classic Tetris colors)
    sit in the foreground grass and scroll by with the existing ground track
    as Mote walks (no interaction or reactions; just ambient scenery). They
    follow the same dawn/dusk/night lighting tint.
- **Mood hold** (settings → **Mood**): off by default (**Normal** — Mote chooses its own mood each thought). Turn **Hold a mood** on to select a mood (Casual / Neutral, Happy, Excited, Curious, Calm, Sad, Cranky / Bad Day, Uneasy / Anxious, Playful, Wistful / Dreamy) and hold it for 1–8 hours (default **2 hours**); it is injected into the thought prompt, forced on saved thoughts, and automatically returns to Normal when the timer expires. A countdown and **Return to Normal** button appear while held. Mood changes the Mote glow, cursor, and button accents; the Window and Meadow scenes only receive subtle border/hover accents so text stays readable.
- **Tap/click the glass** to count touches; the next thought can notice them.
- **Sleep schedule** (settings ⚙) pauses thoughts and switches to a near-black
  screen. Defaults are **01:00–10:00 (MST)**, enabled by default; both the toggle
  and times are editable in settings. Sleep/Wake times are dropdowns in
  30-minute increments. Touches still count while sleeping.
- **Talk** opens a detached in-character chat overlay using the existing
  `/api/chat` endpoint and model switcher; Talk turns are archived too. Talk
  auto-closes after **12 seconds** of idle empty input (and does the same on the
  guest page); typing/clicking resets the timer, and an in-progress reply is
  never cut off.
- **Exit / Restart:** corner **Exit** button or `Esc` (when no overlay is open)
  closes the current Mote window to the desktop. Settings also has **Restart
  Mote** (reloads the UI) and **Exit to desktop**.
- **⛶** or `F` toggles fullscreen; `Esc` closes overlays first. Designed to fit
  the 3.5" 480×320 touch screen as well as HDMI.
- **3.5" screen ignore:** settings → Display → **Use 3.5" screen** disables the
  3.5" Mote without rebooting (useful if the HAT is disconnected).
- Uses whichever model is currently active (Qwen 0.5B default). Prompt
  temperature/token budget are tuned for the Pi (`max_tokens=100`).

Mote settings live in `data/mote_config.json` (enabled, interval, sleep,
interval/screensaver, device_screen_enabled, scene, mood_hold_enabled,
mood_hold, mood_hold_hours, message_storage_gb, weather_*, wiki_*, quotes_*,
nws_feed_*, distant_memory_enabled, distant_memory_percent,
distant_memory_min_age, trivia_enabled, trivia_bank_target,
trivia_refill_below, trivia_storage_gb, threads_enabled, pet_auto_walk, companion_enabled,
companion_mode, companion_groq_model, companion_groq_api_key,
companion_min_gap_seconds, companion_daily_cap, companion_low_quota_percent,
companion_bubble_mode, story_mode_enabled, story_interval_seconds,
story_images_enabled, story_images_per_day, story_images_style,
story_images_popup_minutes, meta_image_model, meta_api_key,
pixeljoy_enabled, pixeljoy_repeat, pixeljoy_address,
pixeljoy_model, pixeljoy_name, pixeljoy_color, pixeljoy_font_size,
pixeljoy_speed, bluetooth_enabled). Set `PI4AGENT_MOTE=0` to disable the background
loop, or `PI4AGENT_MOTE_STATE_DIR` to move the state files.

The thought prompt uses a compact few-shot version of Mote's voice tuned for
Qwen 0.5B on the Pi 4 (~1000 chars; 60/100/160 max output tokens for
brief/normal/longer thoughts when threads are on, fixed 100 when off). At 4 CPU
threads a thought takes about 30s; the default 90s pause gives the ~2 minute
cadence. Thread mode stays compact by passing only a 2–4 word subject seed and
phase directive, never previous thought text.

### 3.5" SPI touchscreen (ILI9486 + XPT2046)

Tested HAT: 480×320 SPI display with XPT2046 resistive touch (generic
Waveshare-3.5-compatible pinout). Enabled in `/boot/firmware/config.txt`:

```ini
[all]
# Pi4Agent 3.5in SPI LCD (ILI9486 + XPT2046 touch)
dtparam=spi=on
dtoverlay=piscreen,drm
```

What this gives on boot:
- `card2` / DRM output **`SPI-1`** at 480×320 (`fb0` = `ili9486drmfb`);
  HDMI stays on `card1` / **`HDMI-A-1`** at 800×480.
- Touch input device **`ADS7846 Touchscreen`** (`/dev/input/event*`).
- Original `config.txt` backups were left at `/boot/firmware/config.txt.pi4agent-pre-hat`
  and `~/config.txt.pi4agent-pre-hat`.

The HAT is optional. `scripts/hat.sh` (installed as `pi4agent-hat`) toggles the
overlay lines in `/boot/firmware/config.txt`:

```bash
sudo pi4agent-hat status
sudo pi4agent-hat off    # reboot -> HDMI-only setup
sudo pi4agent-hat on     # reboot -> re-enable 3.5" display
```

Without the overlay/boot config, autostart skips the 3.5" screen and the launcher
falls back to HDMI automatically. The Mote setting **Use 3.5" screen** can also
ignore a present `SPI-1` output without rebooting.

Mote placement on this two-display setup:
- `labwc` uses `<placement><policy>cursor</policy></placement>`.
- The `mote` launcher uses `wlrctl`/`wlr-randr` to park the pointer on the target
  output (`SPI-1` for main Mote, `HDMI-A-1` for the screensaver), then Chromium
  kiosk opens there. (Install `wlrctl` if missing: `sudo apt install wlrctl`.)
- Touch is mapped to `SPI-1` in `~/.config/labwc/rc.xml`:
  `<touch deviceName="ADS7846 Touchscreen" mapToOutput="SPI-1" mouseEmulation="yes" />`.
- The HDMI screensaver's `swayidle` resume handler ignores the first ~5s after
  launch so the launcher's virtual pointer move does not immediately dismiss it.

### Launcher, shortcut, hotkey and HDMI screensaver

Run `scripts/install-launchers.sh` on the Pi (as the desktop user) to install:

- `mote` command on `PATH` (also `./mote` in the repo) — opens Chromium kiosk at
  `http://127.0.0.1:8000/mote` with a dedicated profile.
  Default targets the 3.5" screen; `--hdmi` opens fullscreen on HDMI.
  Flags: `--hdmi`, `--toggle`, `--close`, `--toggle-hdmi`, `--close-hdmi`,
  `--windowed`, `--wait N`, `--screensaver`, `--close-screensaver`, `--profile NAME`.
- **Desktop icon** (`~/Desktop/Mote.desktop`) and app-menu entry — opens Mote
  on the HDMI display (`mote --hdmi --wait 10`). PCManFM's `quick_exec=1` is set
  in `~/.config/pcmanfm/default/pcmanfm.conf` (and `~/.config/libfm/libfm.conf`)
  so the executable-entry popup is skipped.
- **Hotkey `Super+M`** toggles the main Mote window on the 3.5" screen;
  **`Super+H`** toggles Mote on HDMI (labwc `rc.xml`).
- **labwc autostart:** persistent Mote on a non-HDMI display when one is
  enabled; on HDMI, Mote runs as an **idle screensaver** (default **10 minutes**,
  configurable in Mote settings). The screensaver helper reads
  `data/mote_config.json`, keeps `swayidle` running, launches Mote in a separate
  screensaver profile after idle, and closes it on activity. Single-instance
  locked so it cannot double-start.

Reload labwc config with `kill -HUP $(pgrep -x labwc)` or reboot after
installing. Requires `wlrctl` and `wlr-randr` for multi-display targeting.

> **Power stability:** check `vcgencmd get_throttled`. `0x50005` means the Pi is
> actively under-voltage/throttling and has been throttled. On this Pi that
> caused crashes and lost recent files on the SD card. Use a solid 5V 3A supply
> and short cable. The service now runs at the default 4 threads; adjust via
> `PI4AGENT_THREADS` if needed.

## Run the WebUI on the Pi

```bash
cd ~/Pi4Agent
./scripts/start-webui.sh
```

Then open `http://<pi-ip>:8000` from your laptop/phone on the same network.

Useful overrides (flags or environment variables):

| Flag | Env | Default | Meaning |
|---|---|---|---|
| `--host` | `PI4AGENT_HOST` | `0.0.0.0` | WebUI bind address |
| `--port` | `PI4AGENT_PORT` | `8000` | WebUI port |
| `--llama-bin` | `PI4AGENT_LLAMA_BIN` | `~/llama.cpp/build/bin/llama-server` | Engine binary |
| `--llama-port` | `PI4AGENT_LLAMA_PORT` | `8080` | Internal engine port |
| `--models-dir` | `PI4AGENT_MODELS_DIR` | `~/AI/models` | GGUF directory |
| `--threads` | `PI4AGENT_THREADS` | `4` | CPU threads |
| `--ctx-size` | `PI4AGENT_CTX` | `2048` | Context window |
| `--model` | `PI4AGENT_MODEL` | manifest default | Model to auto-start |

The WebUI talks to `llama-server` on `127.0.0.1` and proxies chat requests, so
the engine is not exposed directly on the network.

> **Security note:** the WebUI has no authentication. Keep it on a trusted local
> network (or put it behind a reverse proxy / SSH tunnel) and change the Pi's
> default password.

## Run without the WebUI (direct CLI on the device)

```bash
cd ~/llama.cpp/build/bin
./llama-cli -m ~/AI/models/qwen-general/qwen-0.5b.gguf -c 2048 -t 4 -cnv
```

Or run the engine directly and use any OpenAI-compatible client:

```bash
./llama-server -m ~/AI/models/qwen-general/qwen-0.5b.gguf \
  -c 2048 -t 4 --host 127.0.0.1 --port 8080 --jinja
```

## HTTP API

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/models` | Manifest + installed/active status |
| `GET` | `/api/status` | Engine state, active model, load time, log-derived error |
| `POST` | `/api/models/select` | `{"id": "qwen-0.5b"}` — load a model |
| `POST` | `/api/chat` | `{"messages": [...], "stream": true, ...}` — proxy to llama-server |
| `GET` | `/api/mote/state` | Mote state, config, weather, celestial (sun/moon/time phase), archive stats, optional companion state/quota |
| `POST` | `/api/mote/touch` | Count a touch on the glass |
| `POST` | `/api/mote/config` | Update Mote settings (sleep, weather, feeds, storage, etc.) |
| `POST` | `/api/mote/think` | Ask Mote to think now (when awake and ready) |
| `GET` | `/api/mote/messages?before_id=&limit=&kind=` | Paginated message archive (newest first) |
| `GET` | `/api/mote/messages/random?exclude_id=` | Random archived thought for replay |
| `POST` | `/api/mote/chatlog` | Append a Mote Talk message (`role`, `content`) to archive |
| `POST` | `/api/mote/close-window` | Close a Mote window by profile (`main`/`hdmi`/`screensaver`) |
| `GET` | `/api/guest/state` | Public read-only Mote state for guest page (includes companion messages and celestial sky data when enabled) |
| `GET` | `/api/guest/messages/random` | Random archived thought for guest replay/typing |
| `POST` | `/api/guest/visit` | Record guest visitor session/count |
| `GET/POST` | `/api/guest/guestbook` | List/sign guestbook |
| `GET/POST` | `/api/guest/chat` | Load guest chat history / stream guest chat |
| `POST` | `/api/guest/chat/delete` | Delete a guest session's chat history |
| `GET/POST` | `/api/typing/scores` | Typing game top scores / save score |
| `GET` | `/api/pet/state` | Shared Mote pet movement/action state |
| `POST` | `/api/pet/move` | Set direction (`-1`/`0`/`1`) for a pet source |
| `POST` | `/api/pet/action` | Trigger `boop`/`hop`/`zoomies`/`sit`/`look`/`toggle_auto_walk` |
| `GET` | `/api/story/state` | Story world state, latest beat, journal count |
| `GET` | `/api/story/journal` | Story journal entries (newest first) |
| `GET/POST` | `/api/story/chat` | Story chat history / stream story chat |
| `POST` | `/api/story/chat/delete` | Delete a story chat session |
| `POST` | `/api/story/presence` | Returning visitor check-in / welcome greeting |
| `POST` | `/api/story/mode` | Enable/disable Story mode (local admin only) |
| `POST` | `/api/story/beat` | Queue next story beat immediately (local admin) |
| `GET` | `/api/story/images` | Local-only weekly Story image gallery + status |
| `GET` | `/api/story/images/file/<week>/<file>` | Local-only story image JPG (`?download=1` attachment) |
| `GET` | `/api/story/images/week/<week>.zip` | Local-only weekly ZIP (JPGs + metadata JSON) |
| `POST` | `/api/story/images/generate` | Local-only manual Meta image generation (counts toward quota) |
| `POST` | `/api/playback` | Snapshot messages since last playback/day start for manual playback (local only) |
| `GET` | `/api/mote/messages/previous?before_id=` | Sequential previous thought (newest→oldest auto playback) |
| `GET` | `/api/guest/messages/previous?before_id=` | Guest sequential previous thought |
| `POST` | `/api/pixeljoy/scan` | Scan nearby PixelJoy BLE panels |
| `POST` | `/api/pixeljoy/connect` | Save/connect a scanned panel (`address`, `model`, `name`) |
| `POST` | `/api/pixeljoy/enabled` | Enable/disable PixelJoy stream (`{"enabled": true|false}`) |
| `POST` | `/api/pixeljoy/bluetooth` | Turn Pi Bluetooth radio on/off (`{"enabled": true|false}`) |
| `POST` | `/api/pixeljoy/test` | Send `MOTE TEST` to the saved panel |
| `POST` | `/api/pixeljoy/replay` | Replay the last PixelJoy message (also controller RB / key R) |
| `GET` | `/api/trivia/state` | Trivia bank counts, storage, generator status |
| `GET` | `/api/trivia/next?session_id=` | Serve the next unused trivia question |
| `POST` | `/api/trivia/answer` | Check a trivia answer |
| `POST` | `/api/trivia/session` | Trivia game open/close heartbeat (pauses generation) |
| `GET/POST` | `/api/trivia/scores` | Trivia leaderboard / save round score |

## Project layout

```
Pi4Agent/
├── mote                   # CLI launcher / kiosk wrapper
├── assets/mote.svg        # desktop icon
├── app/
│   ├── server.py          # stdlib HTTP server + llama-server supervisor
│   ├── mote.py            # Mote presence engine (prompt, state, loop, sleep)
│   ├── feeds.py           # NWS weather cache + Wikipedia/quote fetchers
│   ├── message_store.py   # segmented archive with GB limit/pruning
│   ├── guest_store.py     # SQLite: visitors, guestbook, guest chats, scores
│   ├── trivia.py          # background trivia generator + game service
│   ├── trivia_store.py    # SQLite trivia bank/scores + GB pruning
│   ├── trivia_facts.py    # curated simple facts for reliable trivia
│   ├── pet.py             # shared Mote pet movement/action state
│   ├── companion.py       # optional local+Groq dual-Mote conversation engine
│   ├── pixeljoy_service.py # BLE PixelJoy scanner/stream + Bluetooth power
│   ├── pixeljoy_send.py   # simplified PixelJoy helper (scan/test/live stream)
│   ├── pixeljoy/          # vendored PixelJoy protocol/client (MIT, Rob Gray)
│   ├── celestial.py       # low-precision solar position + moon phase/size
│   ├── story.py           # Story mode director, state, journal, presence, loop
│   ├── story_concepts.py  # curated quantum principles + strange seeds
│   ├── playback.py        # manual snapshot playback (story beats / thoughts)
│   ├── hw_stats.py        # Pi temperature/RAM/load/disk helper
│   └── static/            # chat/mote/guest pages + games/pet/companion/scene_env/story_ui/playback_ui
├── scripts/
│   ├── download-models.py     # model fetcher/verifier
│   ├── start-webui.sh         # start the app on the Pi
│   ├── deploy.sh              # rsync/tar deploy from dev machine to Pi
│   ├── install-launchers.sh   # mote command, desktop icon, hotkey, autostart
│   ├── mote-autostart.sh      # launch Mote on non-HDMI display at login
│   ├── mote-screensaver.py    # swayidle controller for HDMI Mote screensaver
│   ├── mote-screensaver-resume.sh
│   ├── hat.sh                 # enable/disable 3.5" SPI overlay
│   └── guest-ap.sh            # MOTEGuestWiFi AP status/up/down/recreate
├── deploy/
│   └── pi4agent.service   # optional systemd unit
└── models.json            # model manifest (single source of truth)
```

## Development / deploy workflow

Develop in this repo on the laptop, then push to the Pi:

```bash
PI_HOST=coreymillia@10.160.0.130 ./scripts/deploy.sh
```

`deploy.sh` excludes `.git`, `logs/`, `models/`, `*.gguf`, and `llama.cpp/`.
SSH key auth is recommended; `PI_HOST` and `PI_DIR` can be overridden.

### Optional: start on boot with systemd

```bash
sudo cp ~/Pi4Agent/deploy/pi4agent.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pi4agent.service
sudo systemctl status pi4agent.service
journalctl -u pi4agent.service -f
```

## Known limitations / next steps

- CPU-only performance on the Pi 4 is modest (a few tokens/sec). Responses can
  take a while; use the **Stop** button to cancel.
- Single model loaded at a time; switching takes several seconds to restart the
  engine.
- Main chat page (`/`) history is still browser-only; Mote thoughts and Mote
  Talk overlay messages are archived on the Pi.
- No authentication yet.
