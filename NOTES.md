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

## Day 2 — Phase 2 (3.5" HAT enablement) — in progress

Software probe results:
- Only `HDMI-A-1` (800x480) is registered; no DSI/SPI DRM output.
- No `/dev/spidev*`, no `/dev/i2c-1` (only i2c-20/21 for HDMI DDC), no touch input.
- SPI and I2C are commented out in `/boot/firmware/config.txt`; no HAT ID EEPROM.
- Available overlays include `piscreen`, `piscreen2r`, `pitft35-resistive`,
  `tinylcd35`, `fbtft`, `ads7846`, `ads7846` touch, `goodix`, `ilitek251x`,
  `vc4-kms-dsi-generic`, `vc4-kms-dsi-waveshare-panel*`.
- Kernel modules present: fbtft + fb_ili9486/ili9481/ili9341/ili9325, ads7846,
  edt-ft5x06, goodix_ts, DRM ili9486/ili9341/panel-mipi-dbi.
- `autotouch` package installed (automatic touch-to-display mapping for labwc).
- Waveshare DSI overlays do not list a 3.5" 480x320 panel -> likely SPI display
  (ILI9486/HX8357D + resistive XPT2046/ADS7846 or capacitive FT6236).

Blocked on physical identification: user to power off, remove HAT and report
back-label text/model, connector type (40-pin GPIO vs DSI ribbon), touch type
(resistive vs capacitive), and photos if available.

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
