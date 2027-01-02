"""Optional PixelJoy BLE LED panel service for Pi4Agent.

Simplified from DaliCam's PixelJoy live-stream bridge:
- scan panels and save/connect one panel persistently in mote_config.json
- stream Mote thoughts / companion messages to the panel over BLE
- colors (9 presets incl. Mixed/Rainbow), font sizes (10/12/16 px), and scroll
  speeds (12/25/50) match DaliCam; upside-down FLIP is intentionally omitted
- Bluetooth radio can be powered off/on and the desired state persists across
  reboots.
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

try:
    from mote import _atomic_write_json, log
except ImportError:  # imported as app.pixeljoy_service
    from .mote import _atomic_write_json, log

COLOR_OPTIONS = [
    ("red", "Red"),
    ("green", "Green"),
    ("blue", "Blue"),
    ("cyan", "Cyan"),
    ("yellow", "Yellow"),
    ("orange", "Orange"),
    ("purple", "Purple"),
    ("white", "White"),
    ("mixed", "Mixed / Rainbow"),
]
COLOR_IDS = [item[0] for item in COLOR_OPTIONS]
COLOR_LABELS = dict(COLOR_OPTIONS)
FONT_SIZES = {"small": 10, "medium": 12, "large": 16}
FONT_LABELS = {
    "small": "Small (10px)",
    "medium": "Medium (12px)",
    "large": "Large (16px)",
}
SPEED_VALUES = {"slow": 12, "normal": 25, "fast": 50}
SPEED_LABELS = {"slow": "Slow", "normal": "Normal", "fast": "Fast"}
MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")
MODEL_RE = re.compile(r"^[A-Za-z0-9]{2,16}$")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", str(text or ""))


def normalize_color(value: str) -> str:
    v = str(value or "red").strip().lower()
    return v if v in COLOR_LABELS else "red"


def normalize_font(value: str) -> str:
    v = str(value or "small").strip().lower()
    return v if v in FONT_LABELS else "small"


def normalize_speed(value: str) -> str:
    v = str(value or "normal").strip().lower()
    return v if v in SPEED_LABELS else "normal"


def normalize_model_pid(value: str) -> str:
    raw = str(value or "").strip().split("_", 1)[0].split(" ", 1)[0]
    return raw.upper()


def normalize_speaker(value: str) -> str:
    raw = str(value or "").strip().lower()
    if raw in ("groq", "cloud"):
        return "groq"
    if raw in ("mote", "local", "thought"):
        return "mote"
    return ""


class PixelJoyService:
    def __init__(self, manager, state_dir: str | Path) -> None:
        self.manager = manager
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.live_path = self.state_dir / "pixeljoy_live.json"
        self.status_path = self.state_dir / "pixeljoy_status.json"
        self.log_path = Path(__file__).resolve().parent.parent / "logs" / "pixeljoy.log"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.helper_path = Path(__file__).resolve().parent / "pixeljoy_send.py"

        self._lock = threading.RLock()
        self._op_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._proc: subprocess.Popen | None = None
        self._log_handle = None
        self._suspended = False
        self._last_text = ""
        self._last_speaker = ""
        self._trigger = 0
        self._last_error = ""
        self._last_scan: list[dict] = []
        self._last_scan_at = 0
        self._bt_cache = {"available": False, "powered": False, "error": ""}
        self._bt_checked_at = 0.0
        self._last_desired_bt: bool | None = None

    # ---- config / helpers ----------------------------------------------

    def _config(self) -> dict:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return {}
        with mote._lock:
            return dict(mote.config)

    def _set_last_error(self, message: str) -> None:
        with self._lock:
            self._last_error = str(message or "")[:300]

    def _is_suspended(self) -> bool:
        with self._lock:
            return self._suspended

    def _set_suspended(self, value: bool) -> None:
        with self._lock:
            self._suspended = bool(value)

    def _helper_alive(self) -> bool:
        with self._lock:
            proc = self._proc
        return bool(proc is not None and proc.poll() is None)

    def _read_status_file(self) -> dict:
        try:
            data = json.loads(self.status_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _read_log_tail(self, lines: int = 4) -> list[str]:
        try:
            with self.log_path.open("rb") as fh:
                fh.seek(0, os.SEEK_END)
                size = fh.tell()
                fh.seek(max(0, size - 2048))
                data = fh.read().decode("utf-8", errors="replace")
            cleaned = [strip_ansi(line).strip() for line in data.splitlines() if line.strip()]
            return cleaned[-lines:]
        except OSError:
            return []

    # ---- bluetooth power -----------------------------------------------

    def _set_bt_cache(self, powered: bool, available: bool = True, error: str = "") -> None:
        with self._lock:
            self._bt_cache = {
                "available": bool(available),
                "powered": bool(powered),
                "error": str(error or ""),
            }
            self._bt_checked_at = time.time()

    def bluetooth_status(self, force: bool = False) -> dict:
        now = time.time()
        with self._lock:
            if not force and now - self._bt_checked_at < 8.0:
                return dict(self._bt_cache)
        try:
            proc = subprocess.run(
                ["bluetoothctl", "show"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            output = strip_ansi((proc.stdout or "") + (proc.stderr or ""))
            available = proc.returncode == 0 and (
                "Powered:" in output or "Controller " in output
            )
            powered = bool(re.search(r"Powered:\s*yes", output))
            error = ""
            if not available:
                lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
                error = lines[-1] if lines else "bluetoothctl unavailable"
            self._set_bt_cache(powered if available else False, available, error)
        except Exception as exc:  # noqa: BLE001
            self._set_bt_cache(False, False, str(exc))
        with self._lock:
            return dict(self._bt_cache)

    def _run_bt_power(self, enabled: bool) -> tuple[bool, str]:
        action = "on" if enabled else "off"
        try:
            proc = subprocess.run(
                ["bluetoothctl", "power", action],
                capture_output=True,
                text=True,
                timeout=10,
            )
            output = strip_ansi((proc.stdout or "") + (proc.stderr or ""))
            lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
            detail = lines[-1] if lines else f"bluetoothctl power {action}"
            ok = proc.returncode == 0 and "failed" not in output.lower()
            if ok:
                self._set_bt_cache(enabled, True, "")
            return ok, detail
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)

    def _apply_bluetooth_desired(self, config: dict, force: bool = False) -> None:
        desired = bool(config.get("bluetooth_enabled", True))
        with self._lock:
            if not force and self._last_desired_bt == desired:
                return
        status = self.bluetooth_status()
        if status["available"] and status["powered"] != desired:
            ok, detail = self._run_bt_power(desired)
            if ok:
                log(f"pixeljoy: bluetooth powered {'on' if desired else 'off'}")
            else:
                self._set_last_error(f"Bluetooth power {'on' if desired else 'off'} failed: {detail}")
                log(f"pixeljoy: bluetooth power {'on' if desired else 'off'} failed: {detail}")
        with self._lock:
            self._last_desired_bt = desired

    # ---- live stream helper --------------------------------------------

    def _latest_message(self, config: dict) -> tuple[str, str]:
        candidates: list[tuple[int, str, str]] = []
        companion_enabled = bool(config.get("companion_enabled", False))
        mote_speaker = "mote" if companion_enabled else ""
        mote = getattr(self.manager, "mote", None)
        if mote is not None:
            try:
                with mote._lock:
                    history = list(mote.state.get("history") or [])
                for entry in history[:1]:
                    if isinstance(entry, dict) and entry.get("thought"):
                        candidates.append(
                            (
                                int(entry.get("ts") or 0),
                                str(entry.get("thought") or "").strip(),
                                mote_speaker,
                            )
                        )
            except Exception:  # noqa: BLE001
                pass
        story = getattr(self.manager, "story", None)
        if story is not None and config.get("story_mode_enabled", False):
            try:
                with story._lock:
                    events = list(story.state.get("recent_events") or [])
                for entry in events[-1:]:
                    if isinstance(entry, dict) and entry.get("story"):
                        candidates.append(
                            (
                                int(entry.get("ts") or 0),
                                str(entry.get("story") or "").strip(),
                                "",
                            )
                        )
            except Exception:  # noqa: BLE001
                pass
        companion = getattr(self.manager, "companion", None)
        if companion is not None and config.get("companion_enabled", False):
            try:
                with companion._lock:
                    messages = list(companion.state.get("messages") or [])
                if messages and messages[-1].get("text"):
                    msg = messages[-1]
                    speaker = "groq" if msg.get("speaker") == "cloud" else "mote"
                    candidates.append(
                        (
                            int(msg.get("ts") or 0),
                            str(msg.get("text") or "").strip(),
                            speaker,
                        )
                    )
            except Exception:  # noqa: BLE001
                pass
        candidates = [item for item in candidates if item[1]]
        if candidates:
            candidates.sort(key=lambda item: item[0], reverse=True)
            return candidates[0][1][:600], candidates[0][2]
        return "MOTE READY", ""

    def _settings_from_config(self, config: dict) -> dict:
        color = normalize_color(config.get("pixeljoy_color"))
        font = normalize_font(config.get("pixeljoy_font_size"))
        speed = normalize_speed(config.get("pixeljoy_speed"))
        return {
            "enabled": bool(config.get("pixeljoy_enabled", False)),
            "address": str(config.get("pixeljoy_address") or "").strip(),
            "model": normalize_model_pid(config.get("pixeljoy_model")),
            "name": str(config.get("pixeljoy_name") or "").strip(),
            "color": color,
            "font_size": font,
            "font_height": FONT_SIZES[font],
            "speed": speed,
            "speed_value": SPEED_VALUES[speed],
        }

    def _write_live(
        self, config: dict, text: str | None = None, enabled_override: bool | None = None
    ) -> None:
        if text is not None:
            with self._lock:
                self._last_text = str(text)[:600]
        settings = self._settings_from_config(config)
        enabled = settings["enabled"] if enabled_override is None else bool(enabled_override)
        if not self._last_text and enabled:
            self._last_text, self._last_speaker = self._latest_message(config)
        speaker = (
            self._last_speaker
            if config.get("companion_enabled", False)
            else ""
        )
        payload = {
            "enabled": enabled,
            "address": settings["address"],
            "model": settings["model"],
            "name": settings["name"],
            "text": self._last_text,
            "speaker": speaker,
            "repeat": bool(config.get("pixeljoy_repeat", False)),
            "trigger": int(self._trigger),
            "color": settings["color"],
            "font_height": settings["font_height"],
            "speed": settings["speed_value"],
        }
        _atomic_write_json(self.live_path, payload)

    def _should_run(self, config: dict, bt: dict | None = None) -> bool:
        settings = self._settings_from_config(config)
        if not settings["enabled"]:
            return False
        if not config.get("bluetooth_enabled", True):
            return False
        if not settings["address"] or not settings["model"]:
            return False
        bt = bt or self.bluetooth_status()
        return bool(bt.get("available") and bt.get("powered"))

    def _spawn_helper(self) -> None:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                return
            try:
                self.status_path.unlink(missing_ok=True)
            except OSError:
                pass
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            fh = self.log_path.open("ab")
            try:
                proc = subprocess.Popen(
                    [
                        sys.executable,
                        str(self.helper_path),
                        "--live-file",
                        str(self.live_path),
                        "--parent-pid",
                        str(os.getpid()),
                    ],
                    stdin=subprocess.DEVNULL,
                    stdout=fh,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            except Exception:
                fh.close()
                raise
            self._proc = proc
            self._log_handle = fh
        log(f"pixeljoy: helper started pid={proc.pid}")

    def _stop_helper(self) -> None:
        with self._lock:
            proc = self._proc
            fh = self._log_handle
            self._proc = None
            self._log_handle = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                try:
                    proc.kill()
                    proc.wait(timeout=1.0)
                except Exception:  # noqa: BLE001
                    pass
            except Exception:  # noqa: BLE001
                pass
        if fh is not None:
            try:
                fh.close()
            except Exception:  # noqa: BLE001
                pass

    def _sync_helper(self, config: dict | None = None) -> None:
        if self._is_suspended():
            return
        config = config or self._config()
        bt = self.bluetooth_status()
        if self._should_run(config, bt):
            with self._lock:
                if not self._last_text:
                    self._last_text, self._last_speaker = self._latest_message(config)
                text = self._last_text
            try:
                self._write_live(config, text, True)
            except OSError as exc:
                self._set_last_error(f"could not write PixelJoy live state: {exc}")
                return
            if not self._helper_alive():
                try:
                    self._spawn_helper()
                except Exception as exc:  # noqa: BLE001
                    self._set_last_error(f"could not start PixelJoy helper: {exc}")
                    log(f"pixeljoy: could not start helper: {exc}")
        else:
            try:
                self._write_live(config, None, False)
            except Exception:  # noqa: BLE001
                pass
            self._stop_helper()

    def send_text(self, text: str, speaker: str = "mote") -> bool:
        cleaned = " ".join(str(text or "").split())
        if not cleaned:
            return False
        with self._lock:
            self._last_text = cleaned[:600]
            self._last_speaker = normalize_speaker(speaker)
        if self._is_suspended():
            return False
        config = self._config()
        bt = self.bluetooth_status()
        if not self._should_run(config, bt):
            return False
        try:
            self._write_live(config, cleaned, True)
            if not self._helper_alive():
                self._spawn_helper()
            return True
        except Exception as exc:  # noqa: BLE001
            self._set_last_error(f"PixelJoy send failed: {exc}")
            return False

    # ---- lifecycle -----------------------------------------------------

    def start(self) -> None:
        config = self._config()
        with self._lock:
            self._last_text, self._last_speaker = self._latest_message(config)
        self._apply_bluetooth_desired(config, force=True)
        self._sync_helper(config)
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._monitor_loop, name="pixeljoy-monitor", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=2.0)
        try:
            self._write_live(self._config(), None, False)
        except Exception:  # noqa: BLE001
            pass
        self._stop_helper()

    def _monitor_loop(self) -> None:
        while not self._stop.is_set():
            if self._stop.wait(3.0):
                break
            try:
                if self._is_suspended():
                    continue
                config = self._config()
                self._apply_bluetooth_desired(config)
                if self._should_run(config):
                    if not self._helper_alive():
                        self._sync_helper(config)
                elif self._helper_alive():
                    self._sync_helper(config)
            except Exception as exc:  # noqa: BLE001
                log(f"pixeljoy: monitor error: {exc}")

    def on_config_updated(self) -> None:
        config = self._config()
        self._apply_bluetooth_desired(config)
        if not self._is_suspended():
            self._sync_helper(config)

    # ---- public actions / state ----------------------------------------

    def state_payload(self) -> dict:
        config = self._config()
        settings = self._settings_from_config(config)
        bt = self.bluetooth_status()
        helper_alive = self._helper_alive()
        helper_status = self._read_status_file()
        connected = bool(
            helper_alive
            and helper_status.get("connected")
            and not self._is_suspended()
        )
        if not bt.get("available"):
            status = "Bluetooth unavailable"
        elif not bt.get("powered") or not config.get("bluetooth_enabled", True):
            status = "Bluetooth is off"
        elif not settings["enabled"]:
            status = "Disabled"
        elif not settings["address"] or not settings["model"]:
            status = "Scan and connect a PixelJoy panel"
        elif connected:
            status = "Connected — streaming"
        elif helper_alive:
            detail = str(helper_status.get("message") or "").strip()
            status = f"Connecting… ({detail})" if detail else "Connecting…"
        else:
            status = "Stopped"
        log_tail = self._read_log_tail(4)
        return {
            "enabled": settings["enabled"],
            "configured": bool(settings["address"] and settings["model"]),
            "address": settings["address"],
            "model": settings["model"],
            "name": settings["name"],
            "color": settings["color"],
            "color_label": COLOR_LABELS[settings["color"]],
            "font_size": settings["font_size"],
            "font_label": FONT_LABELS[settings["font_size"]],
            "font_height": settings["font_height"],
            "speed": settings["speed"],
            "speed_label": SPEED_LABELS[settings["speed"]],
            "speed_value": settings["speed_value"],
            "colors": [{"id": cid, "label": label} for cid, label in COLOR_OPTIONS],
            "fonts": [
                {"id": fid, "label": FONT_LABELS[fid], "height": FONT_SIZES[fid]}
                for fid in ("small", "medium", "large")
            ],
            "speeds": [
                {"id": sid, "label": SPEED_LABELS[sid], "value": SPEED_VALUES[sid]}
                for sid in ("slow", "normal", "fast")
            ],
            "bluetooth": {
                "available": bool(bt.get("available")),
                "powered": bool(bt.get("powered")),
                "desired": bool(config.get("bluetooth_enabled", True)),
                "error": str(bt.get("error") or ""),
            },
            "helper_running": helper_alive,
            "connected": connected,
            "status": status,
            "last_error": self._last_error or (
                str(helper_status.get("message") or "") if helper_alive and not connected else ""
            ),
            "last_text": self._last_text,
            "repeat": bool(config.get("pixeljoy_repeat", False)),
            "speaker": (
                self._last_speaker
                if config.get("companion_enabled", False)
                else ""
            ),
            "trigger": int(self._trigger),
            "last_scan_at": self._last_scan_at,
            "devices": copy.deepcopy(self._last_scan),
            "log_tail": log_tail,
        }

    def scan(self, timeout: int = 8) -> dict:
        try:
            timeout = max(3, min(int(timeout or 8), 20))
        except (TypeError, ValueError):
            timeout = 8
        with self._op_lock:
            self._set_suspended(True)
            self._stop_helper()
            devices: list[dict] = []
            output = ""
            error = ""
            ok = False
            try:
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(self.helper_path),
                        "--scan",
                        "--timeout",
                        str(timeout),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=timeout + 10,
                )
                output = strip_ansi((proc.stdout or "") + (proc.stderr or "")).strip()
                for line in (proc.stdout or "").splitlines():
                    parts = line.strip().split("\t")
                    if len(parts) < 4:
                        continue
                    address = parts[1].strip()
                    if not MAC_RE.match(address):
                        continue
                    model_field = parts[2].strip()
                    pid = normalize_model_pid(model_field)
                    info = model_field[len(pid):].strip() if model_field.upper().startswith(pid) else model_field
                    rssi = -999
                    m = re.search(r"rssi=(-?\d+)", parts[3])
                    if m:
                        rssi = int(m.group(1))
                    devices.append(
                        {
                            "name": parts[0].strip(),
                            "address": address.upper(),
                            "model": pid,
                            "model_info": info,
                            "rssi": rssi,
                        }
                    )
                devices.sort(key=lambda item: item.get("rssi", -999), reverse=True)
                ok = bool(devices)
                if not ok:
                    error = output or "No PixelJoy panels found."
            except subprocess.TimeoutExpired:
                error = "PixelJoy scan timed out"
            except Exception as exc:  # noqa: BLE001
                error = f"PixelJoy scan failed: {exc}"
            with self._lock:
                self._last_scan = devices
                self._last_scan_at = int(time.time())
                if ok:
                    self._last_error = ""
                else:
                    self._last_error = error
            self._set_suspended(False)
            self._sync_helper(self._config())
            log(
                f"pixeljoy: scan found {len(devices)} panel(s)"
                + (f" ({error})" if error and not devices else "")
            )
            return {
                "ok": ok,
                "devices": devices,
                "output": output,
                "error": error,
                "pixeljoy": self.state_payload(),
            }

    def connect_device(self, address: str, model: str, name: str = "") -> dict:
        addr = str(address or "").strip().upper()
        pid = normalize_model_pid(model)
        label = str(name or "").strip()[:80]
        if not MAC_RE.match(addr):
            return {"ok": False, "error": "invalid PixelJoy address"}
        if not MODEL_RE.match(pid):
            return {"ok": False, "error": "invalid PixelJoy model PID"}
        with self._op_lock:
            bt = self.bluetooth_status(force=True)
            if not bt.get("available"):
                return {"ok": False, "error": "Bluetooth is unavailable"}
            if not bt.get("powered"):
                return {
                    "ok": False,
                    "error": "Bluetooth is off. Turn Bluetooth on before connecting.",
                    "pixeljoy": self.state_payload(),
                }
            self._set_suspended(True)
            try:
                with self._lock:
                    if not self._last_text:
                        self._last_text, self._last_speaker = self._latest_message(self._config())
                mote = getattr(self.manager, "mote", None)
                if mote is None:
                    return {"ok": False, "error": "Mote is not available"}
                mote.update_config(
                    {
                        "pixeljoy_enabled": True,
                        "pixeljoy_address": addr,
                        "pixeljoy_model": pid,
                        "pixeljoy_name": label,
                        "bluetooth_enabled": True,
                    }
                )
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
            finally:
                self._set_suspended(False)
            self._last_desired_bt = True
            self._set_last_error("")
            self._sync_helper(self._config())
            log(f"pixeljoy: connected/saved {label or pid} {addr} ({pid})")
            return {"ok": True, "pixeljoy": self.state_payload()}

    def set_enabled(self, enabled: bool) -> dict:
        with self._op_lock:
            mote = getattr(self.manager, "mote", None)
            if mote is None:
                return {"ok": False, "error": "Mote is not available"}
            try:
                mote.update_config({"pixeljoy_enabled": bool(enabled)})
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
            self._set_last_error("")
            if not self._is_suspended():
                self._sync_helper(self._config())
            return {"ok": True, "pixeljoy": self.state_payload()}

    def set_bluetooth(self, enabled: bool) -> dict:
        with self._op_lock:
            self._set_suspended(True)
            try:
                if not enabled:
                    try:
                        self._write_live(self._config(), None, False)
                    except Exception:  # noqa: BLE001
                        pass
                    self._stop_helper()
                    ok, detail = self._run_bt_power(False)
                else:
                    ok, detail = self._run_bt_power(True)
                if not ok:
                    self._set_last_error(f"Bluetooth power failed: {detail}")
                    return {
                        "ok": False,
                        "error": f"Bluetooth power failed: {detail}",
                        "pixeljoy": self.state_payload(),
                    }
                self._last_desired_bt = bool(enabled)
                mote = getattr(self.manager, "mote", None)
                if mote is not None:
                    try:
                        mote.update_config({"bluetooth_enabled": bool(enabled)})
                    except Exception as exc:  # noqa: BLE001
                        self._set_last_error(str(exc))
                        return {"ok": False, "error": str(exc)}
                self._set_last_error("")
            finally:
                self._set_suspended(False)
            self._sync_helper(self._config())
            log(f"pixeljoy: bluetooth turned {'on' if enabled else 'off'}")
            return {"ok": True, "pixeljoy": self.state_payload()}

    def replay(self) -> dict:
        with self._op_lock:
            config = self._config()
            settings = self._settings_from_config(config)
            if not settings["enabled"]:
                return {
                    "ok": False,
                    "error": "PixelJoy is disabled",
                    "pixeljoy": self.state_payload(),
                }
            if not settings["address"] or not settings["model"]:
                return {
                    "ok": False,
                    "error": "No PixelJoy panel connected",
                    "pixeljoy": self.state_payload(),
                }
            bt = self.bluetooth_status(force=True)
            if not bt.get("available") or not bt.get("powered"):
                return {
                    "ok": False,
                    "error": "Bluetooth is off or unavailable",
                    "pixeljoy": self.state_payload(),
                }
            with self._lock:
                if not self._last_text:
                    self._last_text, self._last_speaker = self._latest_message(config)
                self._trigger += 1
                trigger = self._trigger
                speaker = (
                    self._last_speaker
                    if config.get("companion_enabled", False)
                    else ""
                )
            try:
                self._write_live(config, self._last_text, True)
            except Exception as exc:  # noqa: BLE001
                self._set_last_error(f"PixelJoy replay failed: {exc}")
                return {
                    "ok": False,
                    "error": str(exc),
                    "pixeljoy": self.state_payload(),
                }
            self._set_last_error("")
            if not self._helper_alive():
                self._sync_helper(config)
            log(f"pixeljoy: replay requested (trigger {trigger}, speaker {speaker})")
            return {"ok": True, "pixeljoy": self.state_payload()}

    def test_text(self) -> dict:
        with self._op_lock:
            config = self._config()
            settings = self._settings_from_config(config)
            if not settings["address"] or not settings["model"]:
                return {
                    "ok": False,
                    "error": "Scan and connect a PixelJoy panel first",
                    "output": "",
                    "pixeljoy": self.state_payload(),
                }
            bt = self.bluetooth_status(force=True)
            if not bt.get("available") or not bt.get("powered"):
                return {
                    "ok": False,
                    "error": "Bluetooth is off or unavailable",
                    "output": "",
                    "pixeljoy": self.state_payload(),
                }
            self._set_suspended(True)
            self._stop_helper()
            ok = False
            output = ""
            error = ""
            try:
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(self.helper_path),
                        "MOTE TEST",
                        "--address",
                        settings["address"],
                        "--model",
                        settings["model"],
                        "--color",
                        settings["color"],
                        "--font-height",
                        str(settings["font_height"]),
                        "--speed",
                        str(settings["speed_value"]),
                        "--speaker",
                        "mote" if config.get("companion_enabled", False) else "",
                        "--timeout",
                        "10",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=40,
                )
                output = strip_ansi((proc.stdout or "") + (proc.stderr or "")).strip()
                ok = proc.returncode == 0
                if not ok:
                    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
                    error = lines[-1] if lines else "PixelJoy test failed"
            except subprocess.TimeoutExpired:
                error = "PixelJoy test timed out"
            except Exception as exc:  # noqa: BLE001
                error = f"PixelJoy test failed: {exc}"
            with self._lock:
                self._last_error = "" if ok else error
            self._set_suspended(False)
            self._sync_helper(self._config())
            if ok:
                log("pixeljoy: test text sent")
            else:
                log(f"pixeljoy: test failed: {error}")
            return {
                "ok": ok,
                "output": output,
                "error": error,
                "pixeljoy": self.state_payload(),
            }
