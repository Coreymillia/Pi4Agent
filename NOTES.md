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
