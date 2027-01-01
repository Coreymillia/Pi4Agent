#!/usr/bin/env python3
"""HDMI idle screensaver controller for Mote.

Started from the labwc session autostart. Reads the Mote config file and keeps
`swayidle` running with the configured idle timeout:

    idle -> launch Mote fullscreen in the "screensaver" Chromium profile
    activity -> close the screensaver Mote window

Settings come from data/mote_config.json:
    screensaver_enabled (bool, default true)
    screensaver_minutes (int, default 10)
"""

from __future__ import annotations

import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "data" / "mote_config.json"
LAUNCHER = ROOT / "mote"
RESUME = ROOT / "scripts" / "mote-screensaver-resume.sh"

DEFAULTS = {
    "screensaver_enabled": True,
    "screensaver_minutes": 10,
}


def log(message: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] screensaver: {message}", flush=True)


def read_desired_minutes() -> int | None:
    config = dict(DEFAULTS)
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            config.update(raw)
    except (OSError, json.JSONDecodeError):
        pass

    if not bool(config.get("screensaver_enabled", True)):
        return None
    try:
        minutes = int(config.get("screensaver_minutes", 10))
    except (TypeError, ValueError):
        minutes = 10
    if minutes <= 0:
        return None
    return max(1, min(minutes, 720))


def stop_process(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    if proc.poll() is None:
        try:
            proc.terminate()
        except OSError:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass


def main() -> int:
    state_dir = (
        Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state")))
        / "pi4agent-mote"
    )
    state_dir.mkdir(parents=True, exist_ok=True)
    lock_path = state_dir / "screensaver.lock"
    lock_fh = lock_path.open("w", encoding="utf-8")
    try:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("already running; exiting")
        return 0
    lock_fh.write(str(os.getpid()) + "\n")
    lock_fh.flush()

    stopping = False

    def handle_signal(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    log(f"started (config: {CONFIG_PATH})")
    proc: subprocess.Popen | None = None
    bound_minutes: int | None = None
    last_start_attempt = 0.0

    while not stopping:
        desired = read_desired_minutes()

        if desired is None:
            if proc is not None or bound_minutes is not None:
                stop_process(proc)
                proc = None
                bound_minutes = None
                log("disabled")
                try:
                    subprocess.run(
                        [str(LAUNCHER), "--close-screensaver"],
                        check=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=10,
                    )
                except Exception:
                    pass
        else:
            if proc is not None and (bound_minutes != desired or proc.poll() is not None):
                if proc.poll() is None:
                    sleep_seconds = desired * 60
                    log(f"timeout changed to {sleep_seconds}s; restarting swayidle")
                else:
                    log(f"swayidle exited with code {proc.returncode}")
                stop_process(proc)
                proc = None

            if proc is None and (time.monotonic() - last_start_attempt) >= 3.0:
                last_start_attempt = time.monotonic()
                seconds = desired * 60
                cmd = [
                    "swayidle",
                    "timeout",
                    str(seconds),
                    f"{LAUNCHER} --screensaver",
                    "resume",
                    str(RESUME),
                ]
                try:
                    proc = subprocess.Popen(cmd)
                    bound_minutes = desired
                    log(f"swayidle running: idle {seconds}s -> Mote screensaver")
                except OSError as exc:
                    log(f"failed to start swayidle: {exc}")
                    proc = None
                    bound_minutes = None

        time.sleep(1.0)

    stop_process(proc)
    log("stopping")
    try:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
        lock_fh.close()
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
