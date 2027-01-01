# Pi4Agent

A tiny, dependency-free chat WebUI for running local GGUF models with
[llama.cpp](https://github.com/ggml-org/llama.cpp) on a Raspberry Pi 4 (4 GB).

V1 includes:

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
- Models downloaded with `scripts/download-models.py`.

## Mote (autonomous presence) — `/mote`

V1 of the art-piece mode, adapted from DaliCam's AutoBot to run on the local
model instead of Groq:

- Open `http://<pi-ip>:8000/mote` (or click **Mote** in the chat header).
- A small presence thinks privately on a loop (`MOOD / THOUGHT / WONDER`), keeps
  mood, recent thoughts, wonderings, thought count, birth/boot time and pending
  touches in `data/mote_state.json`, and replays its last 12 thoughts while
  waiting for the next one.
- **Tap/click the glass** to count touches; the next thought can notice them.
- **Sleep schedule** (settings ⚙) pauses thoughts and switches to a near-black
  screen. Defaults are **01:00–10:00 (MST)**, enabled by default; both the toggle
  and times are editable in settings. Touches still count while sleeping.
- **Talk** opens a detached in-character chat overlay using the existing
  `/api/chat` endpoint and model switcher.
- **⛶** or `F` toggles fullscreen; `Esc` closes overlays. Designed to fit the
  3.5" 480×320 touch screen as well as HDMI.
- Uses whichever model is currently active (Qwen 0.5B default). Thought
temperature/token budget are tuned for the Pi (`max_tokens=180`).

Mote settings live in `data/mote_config.json` (`enabled`, `interval_seconds`,
`sleep_enabled`, `sleep_start`, `sleep_end`). API:
`GET /api/mote/state`, `POST /api/mote/touch`, `POST /api/mote/config`,
`POST /api/mote/think`. Set `PI4AGENT_MOTE=0` to disable the background loop,
or `PI4AGENT_MOTE_STATE_DIR` to move the state files.

The thought prompt uses a compact few-shot version of Mote's voice tuned for
Qwen 0.5B on the Pi 4 (~255 prompt tokens, 100 max output tokens). At 2 CPU
threads a thought takes about 70s; at 4 threads it is roughly half that.

Weather/wiki content feeds are stubbed as prompt hooks in `app/mote.py` and
planned next.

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
| `GET` | `/api/mote/state` | Mote state, config, sleeping/ready flags, history |
| `POST` | `/api/mote/touch` | Count a touch on the glass |
| `POST` | `/api/mote/config` | Update Mote interval / pause / sleep schedule |
| `POST` | `/api/mote/think` | Ask Mote to think now (when awake and ready) |

## Project layout

```
Pi4Agent/
├── mote                   # CLI launcher / kiosk wrapper
├── assets/mote.svg        # desktop icon
├── app/
│   ├── server.py          # stdlib HTTP server + llama-server supervisor
│   ├── mote.py            # Mote presence engine (prompt, state, loop, sleep)
│   └── static/            # chat UI + mote.html/mote.css/mote.js
├── scripts/
│   ├── download-models.py     # model fetcher/verifier
│   ├── start-webui.sh         # start the app on the Pi
│   ├── deploy.sh              # rsync/tar deploy from dev machine to Pi
│   ├── install-launchers.sh   # mote command, desktop icon, hotkey, autostart
│   ├── mote-autostart.sh      # launch Mote on non-HDMI display at login
│   └── mote-screensaver.py    # swayidle controller for HDMI Mote screensaver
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
- Conversation history is in the browser only (not persisted server-side).
- No authentication yet.
