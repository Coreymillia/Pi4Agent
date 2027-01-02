#!/usr/bin/env python3
"""Pi4Agent V1 server.

- Serves a small chat WebUI (static files in app/static).
- Starts and supervises one llama-server process at a time.
- Exposes a small JSON API used by the WebUI:
    GET  /api/models
    GET  /api/status
    POST /api/models/select   {"id": "qwen-0.5b"}
    POST /api/chat            {"messages": [...], "stream": true}
- Proxies /api/chat to llama-server's OpenAI-compatible endpoint.

Only Python's standard library is required on the device.
"""

from __future__ import annotations

import argparse
import http.client
import ipaddress
import json
import mimetypes
import os
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

try:
    from companion import CompanionService
    from guest_store import GuestStore
    from hw_stats import get_system_stats
    from mote import MoteEngine
    from pet import PetController
    from pixeljoy_service import PixelJoyService
    from playback import PlaybackService
    from night_messages import NightMessageService
    from story import StoryService, condense_story
    from story_images import StoryImageService
    from trivia import TriviaService
except ImportError:  # when imported as app.server from the repo root
    from .companion import CompanionService
    from .guest_store import GuestStore
    from .hw_stats import get_system_stats
    from .mote import MoteEngine
    from .pet import PetController
    from .pixeljoy_service import PixelJoyService
    from .playback import PlaybackService
    from .night_messages import NightMessageService
    from .story import StoryService, condense_story
    from .story_images import StoryImageService
    from .trivia import TriviaService

REPO_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = REPO_ROOT / "app" / "static"
MANIFEST_PATH = REPO_ROOT / "models.json"
LOG_DIR = REPO_ROOT / "logs"
LLAMA_LOG_PATH = LOG_DIR / "llama-server.log"
GGUF_MAGIC = b"GGUF"


def _load_guest_cidrs() -> tuple:
    raw = os.environ.get("PI4AGENT_GUEST_CIDRS", "10.42.0.0/24")
    networks = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            networks.append(ipaddress.ip_network(part, strict=False))
        except ValueError:
            pass
    return tuple(networks)


GUEST_CIDRS = _load_guest_cidrs()
GUEST_GATEWAY = os.environ.get("PI4AGENT_GUEST_GATEWAY", "10.42.0.1")
_AP_COUNT_LOCK = threading.Lock()
_ap_count_cache = {"ts": 0.0, "count": 0}


def _ap_client_count() -> int:
    now = time.monotonic()
    with _AP_COUNT_LOCK:
        if now - _ap_count_cache["ts"] < 3.0:
            return int(_ap_count_cache["count"])
    count = 0
    try:
        output = subprocess.check_output(
            ["/usr/sbin/iw", "dev", "wlan1", "station", "dump"],
            stderr=subprocess.DEVNULL,
            timeout=2,
        ).decode("utf-8", errors="replace")
        count = sum(
            1 for line in output.splitlines() if line.strip().startswith("Station ")
        )
    except Exception:
        count = 0
    with _AP_COUNT_LOCK:
        _ap_count_cache["ts"] = time.monotonic()
        _ap_count_cache["count"] = count
    return count


def log(message: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def load_manifest() -> dict:
    with MANIFEST_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def env_int(name: str, fallback: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return fallback
    try:
        return int(raw)
    except ValueError:
        return fallback


def is_valid_gguf(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size < 4:
            return False
        with path.open("rb") as fh:
            return fh.read(4) == GGUF_MAGIC
    except OSError:
        return False


class ModelManager:
    """Owns the models manifest and the single llama-server process."""

    def __init__(self, manifest: dict, args: argparse.Namespace) -> None:
        self.manifest = manifest
        self.models = manifest["models"]
        self.models_by_id = {m["id"]: m for m in self.models}
        defaults = manifest.get("defaults", {})

        models_dir = (
            args.models_dir
            or os.environ.get("PI4AGENT_MODELS_DIR")
            or defaults.get("models_dir")
            or "~/AI/models"
        )
        self.models_dir = Path(models_dir).expanduser().resolve()

        llama_bin = (
            args.llama_bin
            or os.environ.get("PI4AGENT_LLAMA_BIN")
            or "~/llama.cpp/build/bin/llama-server"
        )
        self.llama_bin = Path(llama_bin).expanduser().resolve()

        self.llama_port = int(
            args.llama_port
            if args.llama_port is not None
            else env_int("PI4AGENT_LLAMA_PORT", int(defaults.get("llama_port", 8080)))
        )
        self.host = args.host or os.environ.get("PI4AGENT_HOST") or "0.0.0.0"
        self.port = int(
            args.port
            if args.port is not None
            else env_int("PI4AGENT_PORT", int(defaults.get("app_port", 8000)))
        )
        self.threads = int(
            args.threads
            if args.threads is not None
            else env_int("PI4AGENT_THREADS", int(defaults.get("threads", 4)))
        )
        self.ctx_size = int(
            args.ctx_size
            if args.ctx_size is not None
            else env_int("PI4AGENT_CTX", int(defaults.get("ctx_size", 2048)))
        )
        self.load_timeout = env_int("PI4AGENT_LOAD_TIMEOUT", 180)
        self.default_max_tokens = int(defaults.get("max_tokens", 512))
        self.default_temperature = float(defaults.get("temperature", 0.7))
        self.initial_model = args.model or os.environ.get("PI4AGENT_MODEL")

        LOG_DIR.mkdir(parents=True, exist_ok=True)

        self._op_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._active_id: str | None = None
        self._ready = False
        self._starting = False
        self._error: str | None = None
        self._started_at: str | None = None
        self._switch_seconds: float | None = None
        self.inference_lock = threading.Lock()
        self._game_lock = threading.Lock()
        self._game_sessions: dict[str, float] = {}
        self.mote = None
        self.guest = None
        self.trivia = None
        self.companion = None
        self.pixeljoy = None
        self.story = None
        self.playback = None
        self.pet = None

    # ---- game activity (pauses background AI while a game is open) -------

    def touch_game_session(self, session_id: str, active: bool = True) -> None:
        sid = str(session_id or "local")
        now = time.time()
        with self._game_lock:
            for key, expires in list(self._game_sessions.items()):
                if expires <= now:
                    self._game_sessions.pop(key, None)
            if active:
                self._game_sessions[sid] = now + 25.0
            else:
                self._game_sessions.pop(sid, None)

    def games_active(self) -> bool:
        now = time.time()
        with self._game_lock:
            for key, expires in list(self._game_sessions.items()):
                if expires <= now:
                    self._game_sessions.pop(key, None)
            return bool(self._game_sessions)

    # ---- model paths / inspection -------------------------------------

    def model_path(self, model: dict) -> Path:
        return self.models_dir / model["file"]

    def is_installed(self, model: dict) -> bool:
        path = self.model_path(model)
        if not path.is_file():
            return False
        expected = model.get("size")
        if expected and path.stat().st_size != expected:
            return False
        return is_valid_gguf(path)

    def models_payload(self) -> list[dict]:
        status = self.status()
        out = []
        for m in self.models:
            path = self.model_path(m)
            installed = self.is_installed(m)
            out.append(
                {
                    "id": m["id"],
                    "name": m["name"],
                    "short": m.get("short", m["name"]),
                    "role": m.get("role", ""),
                    "quant": m.get("quant", ""),
                    "file": m["file"],
                    "path": str(path),
                    "size": m.get("size"),
                    "installed": installed,
                    "active": m["id"] == status["active_model"],
                }
            )
        return out

    # ---- llama-server process lifecycle --------------------------------

    def _log_tail(self, max_lines: int = 20) -> str:
        try:
            text = LLAMA_LOG_PATH.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        lines = text.splitlines()
        return "\n".join(lines[-max_lines:])

    def _stop_locked(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    proc.kill()
                except OSError:
                    pass
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        with self._state_lock:
            self._ready = False

    def _wait_for_health(self, proc: subprocess.Popen) -> tuple[bool, str]:
        deadline = time.monotonic() + self.load_timeout
        last_err = ""
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return False, f"llama-server exited with code {proc.returncode}"
            try:
                conn = http.client.HTTPConnection("127.0.0.1", self.llama_port, timeout=2)
                conn.request("GET", "/health")
                resp = conn.getresponse()
                body = resp.read()
                conn.close()
                if resp.status == 200:
                    try:
                        data = json.loads(body.decode("utf-8", errors="replace"))
                    except json.JSONDecodeError:
                        data = {}
                    if data.get("status") == "ok":
                        return True, ""
                last_err = f"health HTTP {resp.status}: {body[:200]!r}"
            except (OSError, http.client.HTTPException) as exc:
                last_err = str(exc)
            time.sleep(0.5)
        return False, f"timed out after {self.load_timeout}s waiting for health ({last_err})"

    def start_model(self, model_id: str) -> dict:
        if model_id not in self.models_by_id:
            raise ValueError(f"unknown model id: {model_id}")
        model = self.models_by_id[model_id]

        if not self.is_installed(model):
            path = self.model_path(model)
            raise RuntimeError(
                f"model {model_id} is not installed or is incomplete at {path}; "
                f"run scripts/download-models.py {model_id}"
            )
        if not (self.llama_bin.is_file() and os.access(self.llama_bin, os.X_OK)):
            raise RuntimeError(f"llama-server binary not found or not executable: {self.llama_bin}")

        with self._op_lock:
            with self._state_lock:
                if (
                    self._active_id == model_id
                    and self._proc is not None
                    and self._proc.poll() is None
                    and self._ready
                ):
                    return self.status()
                self._starting = True
                self._ready = False
                self._error = None
                self._active_id = model_id

            self._stop_locked()
            t0 = time.monotonic()
            cmd = [
                "/usr/bin/nice",
                "-n",
                "10",
                str(self.llama_bin),
                "-m",
                str(self.model_path(model)),
                "-c",
                str(self.ctx_size),
                "-t",
                str(self.threads),
                "--host",
                "127.0.0.1",
                "--port",
                str(self.llama_port),
                "--jinja",
            ]
            log(f"starting model {model_id}: {' '.join(cmd)}")
            try:
                log_fh = LLAMA_LOG_PATH.open("w", encoding="utf-8")
            except OSError as exc:
                with self._state_lock:
                    self._starting = False
                    self._error = f"cannot open llama-server log: {exc}"
                raise RuntimeError(self._error) from exc

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=log_fh,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    cwd=str(self.llama_bin.parent),
                    start_new_session=True,
                )
            except OSError as exc:
                log_fh.close()
                with self._state_lock:
                    self._starting = False
                    self._error = f"failed to start llama-server: {exc}"
                raise RuntimeError(self._error) from exc
            finally:
                try:
                    log_fh.close()
                except Exception:
                    pass

            with self._state_lock:
                self._proc = proc

            ok, detail = self._wait_for_health(proc)
            if not ok:
                self._stop_locked()
                tail = self._log_tail()
                message = f"failed to load {model_id}: {detail}"
                if tail:
                    message += f"\n--- llama-server log tail ---\n{tail}"
                with self._state_lock:
                    self._starting = False
                    self._ready = False
                    self._error = message
                raise RuntimeError(message)

            elapsed = round(time.monotonic() - t0, 1)
            with self._state_lock:
                self._starting = False
                self._ready = True
                self._error = None
                self._started_at = datetime.now(timezone.utc).isoformat()
                self._switch_seconds = elapsed
            log(f"model {model_id} ready in {elapsed}s (pid {proc.pid})")
            return self.status()

    def auto_start(self) -> None:
        candidates = []
        if self.initial_model:
            candidates.append(self.initial_model)
        default_id = self.manifest.get("default_model")
        if default_id:
            candidates.append(default_id)
        candidates.extend(m["id"] for m in self.models)

        chosen = None
        seen = set()
        for mid in candidates:
            if mid in seen or mid not in self.models_by_id:
                continue
            seen.add(mid)
            if self.is_installed(self.models_by_id[mid]):
                chosen = mid
                break

        if chosen is None:
            message = (
                "No installed models found in "
                f"{self.models_dir}. Run scripts/download-models.py to fetch them."
            )
            with self._state_lock:
                self._error = message
            log(message)
            return

        try:
            self.start_model(chosen)
        except Exception as exc:  # surfaced through /api/status
            log(f"auto-start failed: {exc}")

    def stop(self) -> None:
        with self._op_lock:
            self._stop_locked()
            with self._state_lock:
                self._starting = False

    def status(self) -> dict:
        with self._state_lock:
            proc = self._proc
            running = proc is not None and proc.poll() is None
            if self._ready and not running:
                self._ready = False
                if not self._error:
                    code = proc.returncode if proc is not None else None
                    self._error = f"llama-server stopped unexpectedly (exit code {code})"
            return {
                "active_model": self._active_id,
                "ready": bool(self._ready and running),
                "starting": bool(self._starting),
                "error": self._error,
                "pid": proc.pid if running and proc is not None else None,
                "started_at": self._started_at,
                "switch_seconds": self._switch_seconds,
                "llama_port": self.llama_port,
                "llama_bin": str(self.llama_bin),
                "llama_bin_exists": self.llama_bin.is_file() and os.access(self.llama_bin, os.X_OK),
                "models_dir": str(self.models_dir),
                "threads": self.threads,
                "ctx_size": self.ctx_size,
                "models": self.models_payload_unlocked(),
            }

    def models_payload_unlocked(self) -> list[dict]:
        """Models list without calling status() again (avoids re-entrant lock)."""
        out = []
        for m in self.models:
            path = self.model_path(m)
            installed = self.is_installed(m)
            out.append(
                {
                    "id": m["id"],
                    "name": m["name"],
                    "short": m.get("short", m["name"]),
                    "role": m.get("role", ""),
                    "quant": m.get("quant", ""),
                    "file": m["file"],
                    "path": str(path),
                    "size": m.get("size"),
                    "installed": installed,
                    "active": m["id"] == self._active_id,
                }
            )
        return out


class Pi4AgentHandler(BaseHTTPRequestHandler):
    manager: ModelManager  # set by make_server
    server_version = "Pi4Agent/0.1"

    # ---- helpers -------------------------------------------------------

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            self.close_connection = True

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > 1_000_000:
            raise ValueError("request body too large")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def log_message(self, fmt: str, *args) -> None:  # nicer logs
        log(f"{self.client_address[0]} {fmt % args}")

    # ---- GET -----------------------------------------------------------

    def _is_guest_client(self) -> bool:
        try:
            addr = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        return any(addr in network for network in GUEST_CIDRS)

    @staticmethod
    def _clean_session_id(value) -> str:
        if not isinstance(value, str):
            return ""
        value = value.strip()
        if not (1 <= len(value) <= 64):
            return ""
        if not all(ch.isalnum() or ch in "_-" for ch in value):
            return ""
        return value

    def _portal_redirect(self) -> None:
        port = getattr(self.manager, "port", 8000)
        location = f"http://{GUEST_GATEWAY}:{port}/guest"
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self) -> None:  # noqa: N802
        if getattr(self.server, "portal_only", False):
            self._portal_redirect()
            return
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if getattr(self.server, "portal_only", False):
            self._portal_redirect()
            return
        path = urlsplit(self.path).path
        guest_client = self._is_guest_client()
        if guest_client:
            if path in ("/", "/index.html", "/mote", "/mote/", "/gallery", "/gallery/"):
                self.send_response(302)
                self.send_header("Location", "/guest")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path.startswith("/api/story/images"):
                self._send_json(403, {"error": "guest mode"})
                return
            if path.startswith("/api/") and not (
                path.startswith("/api/guest/")
                or path.startswith("/api/trivia/")
                or path.startswith("/api/game/")
                or path.startswith("/api/pet/")
                or path.startswith("/api/story/")
                or path == "/api/typing/scores"
            ):
                self._send_json(403, {"error": "guest mode"})
                return

        if path == "/api/status":
            self._send_json(200, self.manager.status())
            return
        if path == "/api/pet/state":
            pet = getattr(self.manager, "pet", None)
            if pet is None:
                self._send_json(503, {"error": "pet is not available"})
                return
            self._send_json(200, pet.snapshot())
            return
        if path == "/api/story/state":
            story = getattr(self.manager, "story", None)
            if story is None:
                self._send_json(503, {"error": "Story mode is not available"})
                return
            self._send_json(200, story.state_payload())
            return
        if path == "/api/story/journal":
            story = getattr(self.manager, "story", None)
            if story is None:
                self._send_json(503, {"error": "Story mode is not available"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            try:
                limit = int((qs.get("limit") or ["100"])[0])
            except ValueError:
                limit = 100
            self._send_json(200, story.journal_entries(limit))
            return
        if path == "/api/story/chapters":
            story = getattr(self.manager, "story", None)
            if story is None:
                self._send_json(503, {"error": "Story mode is not available"})
                return
            self._send_json(200, story.chapters_payload())
            return
        if path == "/api/story/images":
            story_images = getattr(self.manager, "story_images", None)
            if story_images is None:
                self._send_json(503, {"error": "Story images are not available"})
                return
            self._send_json(200, story_images.gallery_payload())
            return
        if path.startswith("/api/story/images/file/"):
            story_images = getattr(self.manager, "story_images", None)
            if story_images is None:
                self._send_json(503, {"error": "Story images are not available"})
                return
            rest = path[len("/api/story/images/file/"):]
            parts = rest.split("/", 1)
            if len(parts) != 2:
                self._send_json(404, {"error": "not found"})
                return
            target = story_images.image_path(unquote(parts[0]), unquote(parts[1]))
            if target is None:
                self._send_json(404, {"error": "image not found"})
                return
            try:
                data = target.read_bytes()
            except OSError:
                self._send_json(500, {"error": "could not read image"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            download = (qs.get("download") or [""])[0].lower() in ("1", "true", "yes")
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            if download:
                self.send_header(
                    "Content-Disposition",
                    f'attachment; filename="{target.name}"',
                )
            self.end_headers()
            try:
                self.wfile.write(data)
            except BrokenPipeError:
                self.close_connection = True
            return
        if path.startswith("/api/story/images/week/") and path.endswith(".zip"):
            story_images = getattr(self.manager, "story_images", None)
            if story_images is None:
                self._send_json(503, {"error": "Story images are not available"})
                return
            week = unquote(path[len("/api/story/images/week/"):-4])
            result = story_images.week_zip(week)
            if result is None:
                self._send_json(404, {"error": "week not found"})
                return
            filename, data = result
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                self.wfile.write(data)
            except BrokenPipeError:
                self.close_connection = True
            return
        if path == "/api/story/chat":
            guest = getattr(self.manager, "guest", None)
            if guest is None:
                self._send_json(503, {"error": "chat store unavailable"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            session_id = self._clean_session_id((qs.get("session_id") or [""])[0])
            if self._is_guest_client() and not session_id:
                self._send_json(400, {"error": "invalid session_id"})
                return
            session_id = session_id or "local"
            self._send_json(200, {"messages": guest.story_chat_list(session_id, 50)})
            return
        if path == "/api/models":
            status = self.manager.status()
            self._send_json(
                200,
                {
                    "default_model": self.manager.manifest.get("default_model"),
                    "models": status["models"],
                    "status": {k: v for k, v in status.items() if k != "models"},
                    "defaults": {
                        "max_tokens": self.manager.default_max_tokens,
                        "temperature": self.manager.default_temperature,
                    },
                },
            )
            return
        if path == "/api/mote/state":
            mote = self.manager.mote
            if mote is None:
                self._send_json(503, {"error": "Mote is not available"})
                return
            payload = mote.get_payload()
            payload["guest"] = self._guest_activity_payload()
            payload["hardware"] = get_system_stats()
            trivia = getattr(self.manager, "trivia", None)
            if trivia is not None:
                payload["trivia"] = trivia.state_payload()
            self._send_json(200, payload)
            return
        if path == "/api/mote/messages":
            mote = self.manager.mote
            if mote is None:
                self._send_json(503, {"error": "Mote is not available"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            before_id = None
            if qs.get("before_id"):
                try:
                    before_id = int(qs["before_id"][0])
                except ValueError:
                    before_id = None
            try:
                limit = int(qs.get("limit", ["100"])[0])
            except ValueError:
                limit = 100
            kind = qs.get("kind", [None])[0]
            if kind not in ("thought", "chat"):
                kind = None
            self._send_json(
                200,
                mote.get_messages(before_id=before_id, limit=limit, kind=kind),
            )
            return
        if path == "/api/mote/messages/random":
            mote = self.manager.mote
            if mote is None:
                self._send_json(503, {"error": "Mote is not available"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            exclude_id = None
            if qs.get("exclude_id"):
                try:
                    exclude_id = int(qs["exclude_id"][0])
                except ValueError:
                    exclude_id = None
            min_len = 0
            max_len = 0
            for key, target in (("min_len", "min"), ("max_len", "max")):
                if qs.get(key):
                    try:
                        value = max(0, int(qs[key][0]))
                    except ValueError:
                        value = 0
                    if target == "min":
                        min_len = value
                    else:
                        max_len = value
            include_weather = qs.get("include_weather", [""])[0].lower() in (
                "1",
                "true",
                "yes",
            )
            record = mote.random_thought(
                exclude_id=exclude_id,
                min_len=min_len,
                max_len=max_len,
                exclude_sources=None if include_weather else ("nws", "weather"),
            )
            if record is None:
                self._send_json(404, {"error": "no archived thoughts"})
                return
            self._send_json(200, record)
            return
        if path in ("/api/mote/messages/previous", "/api/guest/messages/previous"):
            mote = self.manager.mote
            if mote is None:
                self._send_json(503, {"error": "Mote is not available"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            before_id = None
            if qs.get("before_id"):
                try:
                    before_id = int(qs["before_id"][0])
                except ValueError:
                    before_id = None
            include_weather = qs.get("include_weather", [""])[0].lower() in (
                "1", "true", "yes",
            )
            exclude = None if include_weather else ("nws", "weather")
            record = None
            if before_id is not None:
                record = mote.previous_thought(before_id, exclude_sources=exclude)
                if record is None:
                    record = mote.latest_thought(exclude_sources=exclude)
            else:
                record = mote.latest_thought(exclude_sources=exclude)
            if record is None:
                self._send_json(404, {"error": "no archived thoughts"})
                return
            if path.startswith("/api/guest/"):
                record = {
                    key: record.get(key)
                    for key in ("id", "ts", "mood", "source", "thought", "wonder")
                }
            self._send_json(200, record)
            return
        if path == "/api/trivia/state":
            trivia = getattr(self.manager, "trivia", None)
            if trivia is None:
                self._send_json(503, {"error": "Trivia is not available"})
                return
            self._send_json(200, trivia.state_payload())
            return
        if path == "/api/trivia/next":
            trivia = getattr(self.manager, "trivia", None)
            if trivia is None:
                self._send_json(503, {"error": "Trivia is not available"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            session_id = self._clean_session_id((qs.get("session_id") or [""])[0])
            question = trivia.next_question(session_id)
            self._send_json(
                200, {"question": question, "state": trivia.state_payload()}
            )
            return
        if path == "/api/trivia/scores":
            trivia = getattr(self.manager, "trivia", None)
            if trivia is None:
                self._send_json(503, {"error": "Trivia is not available"})
                return
            self._send_json(200, {"scores": trivia.scores(10)})
            return
        if path == "/api/guest/state":
            guest = self.manager.guest
            if guest is not None:
                qs = parse_qs(urlsplit(self.path).query)
                session_id = self._clean_session_id((qs.get("session_id") or [""])[0])
                if session_id:
                    guest.touch_visitor(session_id)
            payload = self._guest_state_payload()
            if payload is None:
                self._send_json(503, {"error": "Mote is not available"})
                return
            self._send_json(200, payload)
            return
        if path == "/api/guest/messages/random":
            mote = self.manager.mote
            if mote is None:
                self._send_json(503, {"error": "Mote is not available"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            exclude_id = None
            if qs.get("exclude_id"):
                try:
                    exclude_id = int(qs["exclude_id"][0])
                except ValueError:
                    exclude_id = None
            min_len = 0
            max_len = 0
            try:
                if qs.get("min_len"):
                    min_len = max(0, int(qs["min_len"][0]))
                if qs.get("max_len"):
                    max_len = max(0, int(qs["max_len"][0]))
            except ValueError:
                pass
            include_weather = qs.get("include_weather", [""])[0].lower() in (
                "1",
                "true",
                "yes",
            )
            record = mote.random_thought(
                exclude_id=exclude_id,
                min_len=min_len,
                max_len=max_len,
                exclude_sources=None if include_weather else ("nws", "weather"),
            )
            if record is None:
                self._send_json(404, {"error": "no archived thoughts"})
                return
            self._send_json(
                200,
                {
                    key: record.get(key)
                    for key in ("id", "ts", "mood", "source", "thought", "wonder")
                },
            )
            return
        if path == "/api/guest/guestbook":
            guest = self.manager.guest
            if guest is None:
                self._send_json(503, {"error": "guest store unavailable"})
                return
            self._send_json(
                200,
                {
                    "entries": guest.guestbook_list(50),
                    "stats": guest.stats(),
                },
            )
            return
        if path == "/api/guest/chat":
            guest = self.manager.guest
            if guest is None:
                self._send_json(503, {"error": "guest store unavailable"})
                return
            qs = parse_qs(urlsplit(self.path).query)
            session_id = self._clean_session_id((qs.get("session_id") or [""])[0])
            if not session_id:
                self._send_json(400, {"error": "invalid session_id"})
                return
            self._send_json(200, {"messages": guest.chat_list(session_id, 100)})
            return
        if path == "/api/typing/scores":
            guest = self.manager.guest
            if guest is None:
                self._send_json(503, {"error": "guest store unavailable"})
                return
            self._send_json(200, {"scores": guest.typing_scores(10)})
            return

        self._serve_static(path)

    def _serve_static(self, path: str) -> None:
        if path in ("/", ""):
            rel = "index.html"
        elif path in ("/mote", "/mote/"):
            rel = "mote.html"
        elif path in ("/guest", "/guest/"):
            rel = "guest.html"
        elif path in ("/gallery", "/gallery/"):
            rel = "gallery.html"
        else:
            rel = path.lstrip("/")

        try:
            target = (STATIC_DIR / rel).resolve()
            target.relative_to(STATIC_DIR.resolve())
        except (ValueError, OSError):
            self._send_json(404, {"error": "not found"})
            return

        if not target.is_file():
            self._send_json(404, {"error": "not found"})
            return

        content_type, _ = mimetypes.guess_type(str(target))
        if content_type is None:
            content_type = "application/octet-stream"
        if content_type.startswith("text/") or content_type in (
            "application/javascript",
            "application/json",
        ):
            content_type += "; charset=utf-8"

        try:
            data = target.read_bytes()
        except OSError:
            self._send_json(500, {"error": "could not read file"})
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self.wfile.write(data)
        except BrokenPipeError:
            self.close_connection = True

    # ---- POST ----------------------------------------------------------

    def _guest_activity_payload(self) -> dict:
        guest = self.manager.guest
        stats = guest.stats() if guest is not None else {}
        return {
            "visitors": int(stats.get("visitors", 0)),
            "total_visits": int(stats.get("total_visits", 0)),
            "today_visitors": int(stats.get("today_visitors", 0)),
            "active_visitors": int(stats.get("active_visitors", 0)),
            "ap_clients": _ap_client_count(),
        }

    def _guest_state_payload(self) -> dict | None:
        mote = self.manager.mote
        if mote is None:
            return None
        payload = mote.get_payload()
        config = payload.get("config") or {}
        state = payload.get("state") or {}
        history = []
        for item in (state.get("history") or [])[:12]:
            if not isinstance(item, dict):
                continue
            history.append(
                {
                    key: item.get(key)
                    for key in ("id", "ts", "mood", "source", "thought", "wonder")
                    if key in item
                }
            )
        companion_payload = None
        companion = payload.get("companion")
        if isinstance(companion, dict):
            guest_messages = []
            for item in (companion.get("messages") or [])[-6:]:
                if not isinstance(item, dict):
                    continue
                guest_messages.append(
                    {
                        key: item.get(key)
                        for key in ("id", "ts", "speaker", "text")
                        if key in item
                    }
                )
            companion_payload = {
                "enabled": bool(companion.get("enabled")),
                "mode": companion.get("mode", "pair"),
                "bubble_mode": companion.get("bubble_mode", "single"),
                "messages": guest_messages,
                "thinking_speaker": companion.get("thinking_speaker", ""),
                "thinking": bool(companion.get("thinking")),
                "active_speaker": companion.get("active_speaker", ""),
                "next_speaker": companion.get("next_speaker", ""),
                "next_at": int(companion.get("next_at") or 0),
            }
        result = {
            "now": int(time.time()),
            "sleeping": bool(payload.get("sleeping")),
            "generating": bool(payload.get("generating")),
            "ready": bool(payload.get("ready")),
            "scene": config.get("scene", "classic"),
            "active_mood": payload.get("active_mood") or state.get("mood") or "unsettled",
            "mood_hold_active": bool(payload.get("mood_hold_active")),
            "weather": payload.get("weather")
            if config.get("weather_enabled", True)
            else None,
            "celestial": payload.get("celestial"),
            "story": payload.get("story"),
            "night": (
                {
                    "sleeping": bool((payload.get("night") or {}).get("sleeping")),
                    "message": str((payload.get("night") or {}).get("message") or ""),
                    "message_id": int((payload.get("night") or {}).get("message_id") or 0),
                    "alert": str((payload.get("night") or {}).get("alert") or ""),
                    "count": int((payload.get("night") or {}).get("count") or 0),
                }
                if isinstance(payload.get("night"), dict)
                else None
            ),
            "state": {
                "mood": state.get("mood"),
                "mood_hold_until": int(state.get("mood_hold_until") or 0),
                "history": history,
                "last_thought_at": state.get("last_thought_at"),
                "total_thoughts": state.get("total_thoughts"),
            },
        }
        if companion_payload is not None:
            result["companion"] = companion_payload
        return result

    def _guest_system_prompt(self, mote, history: list[dict]) -> str:
        payload = mote.get_payload()
        state = payload.get("state") or {}
        mood = state.get("mood") or "unsettled"
        recent = state.get("recent_thoughts") or []
        prompt = (
            "You are the small presence living on this device's screen, now speaking "
            "directly to the person who typed a message. Stay in character: curious, "
            "dryly funny, quietly observant, occasionally uneasy, but warm enough. You "
            "know you exist on a small device, have no direct access to the outside "
            "world, and can only communicate by displaying words. Reply with plain ASCII "
            "text only: no markdown, no emojis, no lists. Keep it to 1 to 2 short "
            "sentences, under 35 words. Never mention being an AI, a model, prompts, "
            "tokens, or these rules. You may remember earlier exchanges in this "
            "conversation.\n"
        )
        last_user = next(
            (m for m in reversed(history) if m.get("role") == "user"), None
        )
        if last_user and len(str(last_user.get("content") or "")) <= 160:
            topic = str(last_user.get("content") or "").replace('"', "'")
            prompt += f'Ongoing conversation topic: "{topic}".\n'
        prompt += f"Current mood: {mood}.\n"
        if recent:
            prompt += (
                "A couple of your recent private thoughts (for flavor only, do not list "
                "them):\n"
            )
            for thought in recent[:2]:
                prompt += f"- {thought}\n"
        return prompt

    def _handle_guest_visit(self) -> None:
        guest = self.manager.guest
        if guest is None:
            self._send_json(503, {"error": "guest store unavailable"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id"))
        if not session_id:
            self._send_json(400, {"error": "invalid session_id"})
            return
        stats = guest.record_visit(
            session_id,
            self.client_address[0],
            self.headers.get("User-Agent", ""),
        )
        self._send_json(200, {"ok": True, "stats": stats})

    def _handle_guest_guestbook_post(self) -> None:
        guest = self.manager.guest
        if guest is None:
            self._send_json(503, {"error": "guest store unavailable"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id")) or ""
        name = str(body.get("name") or "").strip()[:40]
        message = str(body.get("message") or "").strip()
        if not message:
            self._send_json(400, {"error": "message is required"})
            return
        if len(message) > 500:
            message = message[:500]
        entry = guest.guestbook_add(name, message, session_id)
        self._send_json(
            200, {"ok": True, "entry": entry, "stats": guest.stats()}
        )

    def _handle_guest_chat_delete(self) -> None:
        guest = self.manager.guest
        if guest is None:
            self._send_json(503, {"error": "guest store unavailable"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id"))
        if not session_id:
            self._send_json(400, {"error": "invalid session_id"})
            return
        deleted = guest.chat_delete(session_id)
        self._send_json(200, {"ok": True, "deleted": deleted})

    def _handle_guest_chat(self) -> None:
        mote = self.manager.mote
        guest = self.manager.guest
        if mote is None or guest is None:
            self._send_json(503, {"error": "Mote is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id"))
        if not session_id:
            self._send_json(400, {"error": "invalid session_id"})
            return
        message = body.get("message")
        if not isinstance(message, str) or not message.strip():
            self._send_json(400, {"error": "message is required"})
            return
        message = message.strip()
        if len(message) > 1000:
            message = message[:1000]

        status = self.manager.status()
        if not status["ready"]:
            detail = status["error"] or (
                "model is loading" if status["starting"] else "no model is ready"
            )
            self._send_json(503, {"error": detail})
            return

        history = guest.chat_list(session_id, limit=10)
        guest.chat_append(session_id, "user", message)
        system_prompt = self._guest_system_prompt(mote, history)
        messages = [{"role": "system", "content": system_prompt}]
        for item in history[-8:]:
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str):
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": message})

        payload = {
            "model": status.get("active_model") or "local",
            "messages": messages,
            "stream": True,
            "max_tokens": 80,
            "temperature": 0.85,
        }

        self.manager.inference_lock.acquire()
        conn = http.client.HTTPConnection(
            "127.0.0.1", self.manager.llama_port, timeout=600
        )
        aborted = False
        content_parts: list[str] = []
        try:
            conn.request(
                "POST",
                "/v1/chat/completions",
                body=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream",
                },
            )
            resp = conn.getresponse()
            if resp.status != 200:
                detail = resp.read(4000).decode("utf-8", errors="replace")
                self._send_json(
                    502,
                    {
                        "error": f"llama-server returned HTTP {resp.status}",
                        "detail": detail,
                    },
                )
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            buffer = b""
            try:
                while True:
                    chunk = resp.read(1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        text = line.decode("utf-8", errors="replace").strip()
                        if not text.startswith("data:"):
                            continue
                        data = text[5:].strip()
                        if data == "[DONE]":
                            continue
                        try:
                            obj = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choice = (obj.get("choices") or [{}])[0]
                        delta = choice.get("delta") or {}
                        if isinstance(delta.get("content"), str):
                            content_parts.append(delta["content"])
            except (BrokenPipeError, ConnectionResetError):
                aborted = True
                self.close_connection = True
        except (OSError, http.client.HTTPException) as exc:
            try:
                self._send_json(502, {"error": f"could not reach llama-server: {exc}"})
            except Exception:
                pass
        finally:
            conn.close()
            self.manager.inference_lock.release()
            if not aborted:
                answer = "".join(content_parts).strip()
                if answer and guest.chat_list(session_id, limit=1):
                    guest.chat_append(session_id, "assistant", answer)

    def _handle_typing_score_post(self) -> None:
        guest = self.manager.guest
        if guest is None:
            self._send_json(503, {"error": "guest store unavailable"})
            return
        try:
            body = self._read_json()
            wpm = float(body.get("wpm", 0))
            accuracy = float(body.get("accuracy", 0))
            duration = float(body.get("duration", 0))
            chars = int(body.get("chars", 0))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": f"invalid score: {exc}"})
            return
        if not (0 <= wpm <= 300 and 0 <= accuracy <= 100 and 0 < duration <= 3600 and 1 <= chars <= 5000):
            self._send_json(400, {"error": "score values out of range"})
            return
        source = "guest" if self._is_guest_client() else str(body.get("source") or "local")
        if source not in ("local", "guest"):
            source = "local"
        session_id = self._clean_session_id(body.get("session_id")) or ""
        entry = guest.typing_score_add(
            wpm, accuracy, duration, chars, source, session_id
        )
        self._send_json(
            200, {"ok": True, "entry": entry, "scores": guest.typing_scores(10)}
        )

    def _handle_pet_move(self) -> None:
        pet = getattr(self.manager, "pet", None)
        if pet is None:
            self._send_json(503, {"error": "pet is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("source_id")) or "local"
        try:
            direction = int(body.get("direction", 0))
        except (TypeError, ValueError):
            self._send_json(400, {"error": "direction must be -1, 0, or 1"})
            return
        if direction not in (-1, 0, 1):
            self._send_json(400, {"error": "direction must be -1, 0, or 1"})
            return
        if direction != 0:
            # Keep the UI responsive while someone is actively moving Mote.
            self.manager.touch_game_session(f"pet-{session_id}", True)
        self._send_json(200, pet.set_move(session_id, direction))

    def _handle_pet_action(self) -> None:
        pet = getattr(self.manager, "pet", None)
        if pet is None:
            self._send_json(503, {"error": "pet is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("source_id")) or "local"
        action = str(body.get("action") or "")
        try:
            state = pet.action(session_id, action)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        # Pause background AI briefly so pet actions mirror promptly and the
        # browser has CPU headroom while someone is playing with Mote.
        self.manager.touch_game_session(f"pet-{session_id}", True)
        self._send_json(200, state)

    def _handle_game_active(self) -> None:
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id")) or "local"
        active = bool(body.get("active", True))
        self.manager.touch_game_session(session_id, active)
        self._send_json(
            200,
            {"ok": True, "active": active, "games_active": self.manager.games_active()},
        )

    def _handle_playback_start(self) -> None:
        if self._is_guest_client():
            self._send_json(403, {"error": "guest mode"})
            return
        playback = getattr(self.manager, "playback", None)
        if playback is None:
            self._send_json(503, {"error": "Playback is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        result = playback.start(body.get("mode"))
        self._send_json(200 if result.get("ok") else 409, result)

    def _handle_story_mode(self) -> None:
        if self._is_guest_client():
            self._send_json(403, {"error": "guest mode"})
            return
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            self._send_json(503, {"error": "Mote is not available"})
            return
        try:
            body = self._read_json()
            enabled = bool(body.get("enabled", False))
            payload = mote.update_config({"story_mode_enabled": enabled})
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        payload["ok"] = True
        self._send_json(200, payload)

    def _handle_story_images_generate(self) -> None:
        if self._is_guest_client():
            self._send_json(403, {"error": "guest mode"})
            return
        story_images = getattr(self.manager, "story_images", None)
        if story_images is None:
            self._send_json(503, {"error": "Story images are not available"})
            return
        result = story_images.generate_now()
        if result.get("ok"):
            self._send_json(200, result)
        else:
            self._send_json(400, result)

    def _handle_story_beat(self) -> None:
        if self._is_guest_client():
            self._send_json(403, {"error": "guest mode"})
            return
        story = getattr(self.manager, "story", None)
        if story is None:
            self._send_json(503, {"error": "Story mode is not available"})
            return
        ok = story.trigger_now()
        self._send_json(200 if ok else 409, {"ok": ok, "error": "" if ok else "Story mode is off"})

    def _handle_story_presence(self) -> None:
        story = getattr(self.manager, "story", None)
        if story is None:
            self._send_json(503, {"error": "Story mode is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id"))
        if self._is_guest_client() and not session_id:
            self._send_json(400, {"error": "invalid session_id"})
            return
        session_id = session_id or "local"
        self._send_json(200, story.check_presence(session_id))

    def _handle_story_chat_delete(self) -> None:
        guest = getattr(self.manager, "guest", None)
        if guest is None:
            self._send_json(503, {"error": "chat store unavailable"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id"))
        if self._is_guest_client() and not session_id:
            self._send_json(400, {"error": "invalid session_id"})
            return
        session_id = session_id or "local"
        deleted = guest.story_chat_delete(session_id)
        self._send_json(200, {"ok": True, "deleted": deleted})

    def _handle_story_chat(self) -> None:
        mote = self.manager.mote
        guest = self.manager.guest
        story = getattr(self.manager, "story", None)
        if mote is None or guest is None or story is None:
            self._send_json(503, {"error": "Story mode is not available"})
            return
        if not mote.config.get("story_mode_enabled", False):
            self._send_json(409, {"error": "Story mode is off"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id"))
        if self._is_guest_client() and not session_id:
            self._send_json(400, {"error": "invalid session_id"})
            return
        session_id = session_id or "local"
        message = body.get("message")
        if not isinstance(message, str) or not message.strip():
            self._send_json(400, {"error": "message is required"})
            return
        message = message.strip()
        if len(message) > 1000:
            message = message[:1000]
        status = self.manager.status()
        if not status["ready"]:
            detail = status["error"] or (
                "model is loading" if status["starting"] else "no model is ready"
            )
            self._send_json(503, {"error": detail})
            return
        history = guest.story_chat_list(session_id, limit=10)
        guest.story_chat_append(session_id, "user", message)
        story.touch_presence(session_id)
        system_prompt = story.chat_system_prompt()
        messages = [{"role": "system", "content": system_prompt}]
        for item in history[-8:]:
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str):
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": message})
        payload = {
            "model": status.get("active_model") or "local",
            "messages": messages,
            "stream": True,
            "max_tokens": 110,
            "temperature": 0.8,
            "frequency_penalty": 0.3,
            "presence_penalty": 0.15,
            "stop": ["\n\n"],
        }
        self.manager.inference_lock.acquire()
        conn = http.client.HTTPConnection("127.0.0.1", self.manager.llama_port, timeout=600)
        aborted = False
        content_parts: list[str] = []
        try:
            conn.request(
                "POST",
                "/v1/chat/completions",
                body=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
            )
            resp = conn.getresponse()
            if resp.status != 200:
                detail = resp.read(4000).decode("utf-8", errors="replace")
                self._send_json(502, {"error": f"llama-server returned HTTP {resp.status}", "detail": detail})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            buffer = b""
            try:
                while True:
                    chunk = resp.read(1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        text = line.decode("utf-8", errors="replace").strip()
                        if not text.startswith("data:"):
                            continue
                        data = text[5:].strip()
                        if data == "[DONE]":
                            continue
                        try:
                            obj = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choice = (obj.get("choices") or [{}])[0]
                        delta = choice.get("delta") or {}
                        if isinstance(delta.get("content"), str):
                            content_parts.append(delta["content"])
            except (BrokenPipeError, ConnectionResetError):
                aborted = True
                self.close_connection = True
        except (OSError, http.client.HTTPException) as exc:
            try:
                self._send_json(502, {"error": f"could not reach llama-server: {exc}"})
            except Exception:
                pass
        finally:
            conn.close()
            self.manager.inference_lock.release()
            if not aborted:
                answer = condense_story("".join(content_parts).strip(), max_sentences=2, max_chars=240)
                if answer:
                    guest.story_chat_append(session_id, "assistant", answer)

    def _handle_pixeljoy_scan(self) -> None:
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is None:
            self._send_json(503, {"error": "PixelJoy is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        timeout = body.get("timeout", 8)
        result = pixeljoy.scan(timeout)
        self._send_json(200 if result.get("ok") else 502, result)

    def _handle_pixeljoy_connect(self) -> None:
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is None:
            self._send_json(503, {"error": "PixelJoy is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        result = pixeljoy.connect_device(
            body.get("address", ""),
            body.get("model", ""),
            body.get("name", ""),
        )
        self._send_json(200 if result.get("ok") else 400, result)

    def _handle_pixeljoy_enabled(self) -> None:
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is None:
            self._send_json(503, {"error": "PixelJoy is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        result = pixeljoy.set_enabled(bool(body.get("enabled", False)))
        self._send_json(200 if result.get("ok") else 400, result)

    def _handle_pixeljoy_bluetooth(self) -> None:
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is None:
            self._send_json(503, {"error": "PixelJoy is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        result = pixeljoy.set_bluetooth(bool(body.get("enabled", True)))
        self._send_json(200 if result.get("ok") else 400, result)

    def _handle_pixeljoy_test(self) -> None:
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is None:
            self._send_json(503, {"error": "PixelJoy is not available"})
            return
        result = pixeljoy.test_text()
        self._send_json(200 if result.get("ok") else 502, result)

    def _handle_pixeljoy_replay(self) -> None:
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is None:
            self._send_json(503, {"error": "PixelJoy is not available"})
            return
        result = pixeljoy.replay()
        self._send_json(200 if result.get("ok") else 400, result)

    def _handle_trivia_session(self) -> None:
        trivia = getattr(self.manager, "trivia", None)
        if trivia is None:
            self._send_json(503, {"error": "Trivia is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        session_id = self._clean_session_id(body.get("session_id")) or "local"
        active = bool(body.get("active", True))
        trivia.touch_session(session_id, active)
        self._send_json(
            200, {"ok": True, "active": active, "state": trivia.state_payload()}
        )

    def _handle_trivia_answer(self) -> None:
        trivia = getattr(self.manager, "trivia", None)
        if trivia is None:
            self._send_json(503, {"error": "Trivia is not available"})
            return
        try:
            body = self._read_json()
            question_id = int(body.get("question_id"))
            choice = int(body.get("choice"))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": f"invalid answer: {exc}"})
            return
        if not (0 <= choice <= 3):
            self._send_json(400, {"error": "choice must be 0-3"})
            return
        session_id = self._clean_session_id(body.get("session_id")) or "local"
        result = trivia.check_answer(question_id, choice, session_id)
        if result is None:
            self._send_json(404, {"error": "question not found"})
            return
        self._send_json(200, result)

    def _handle_trivia_score_post(self) -> None:
        trivia = getattr(self.manager, "trivia", None)
        if trivia is None:
            self._send_json(503, {"error": "Trivia is not available"})
            return
        try:
            body = self._read_json()
            score = int(body.get("score", 0))
            total = int(body.get("total", 0))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": f"invalid trivia score: {exc}"})
            return
        if not (1 <= total <= 100 and 0 <= score <= total):
            self._send_json(400, {"error": "trivia score values out of range"})
            return
        source = "guest" if self._is_guest_client() else str(body.get("source") or "local")
        if source not in ("local", "guest"):
            source = "local"
        session_id = self._clean_session_id(body.get("session_id")) or ""
        entry = trivia.add_score(score, total, source, session_id)
        self._send_json(
            200, {"ok": True, "entry": entry, "scores": trivia.scores(10)}
        )

    def do_POST(self) -> None:  # noqa: N802
        if getattr(self.server, "portal_only", False):
            self._portal_redirect()
            return
        path = urlsplit(self.path).path
        guest_client = self._is_guest_client()
        if guest_client and path.startswith("/api/") and not (
            path.startswith("/api/guest/")
            or path.startswith("/api/trivia/")
            or path.startswith("/api/game/")
            or path.startswith("/api/pet/")
            or path.startswith("/api/story/")
            or path == "/api/typing/scores"
        ):
            self._send_json(403, {"error": "guest mode"})
            return

        if path == "/api/models/select":
            self._handle_select()
        elif path == "/api/chat":
            self._handle_chat()
        elif path == "/api/mote/touch":
            self._handle_mote_touch()
        elif path == "/api/mote/config":
            self._handle_mote_config()
        elif path == "/api/mote/think":
            self._handle_mote_think()
        elif path == "/api/mote/chatlog":
            self._handle_mote_chatlog()
        elif path == "/api/mote/close-window":
            self._handle_mote_close_window()
        elif path == "/api/guest/visit":
            self._handle_guest_visit()
        elif path == "/api/guest/guestbook":
            self._handle_guest_guestbook_post()
        elif path == "/api/guest/chat":
            self._handle_guest_chat()
        elif path == "/api/guest/chat/delete":
            self._handle_guest_chat_delete()
        elif path == "/api/typing/scores":
            self._handle_typing_score_post()
        elif path == "/api/game/active":
            self._handle_game_active()
        elif path == "/api/pet/move":
            self._handle_pet_move()
        elif path == "/api/pet/action":
            self._handle_pet_action()
        elif path == "/api/trivia/session":
            self._handle_trivia_session()
        elif path == "/api/trivia/answer":
            self._handle_trivia_answer()
        elif path == "/api/trivia/scores":
            self._handle_trivia_score_post()
        elif path == "/api/pixeljoy/scan":
            self._handle_pixeljoy_scan()
        elif path == "/api/pixeljoy/connect":
            self._handle_pixeljoy_connect()
        elif path == "/api/pixeljoy/enabled":
            self._handle_pixeljoy_enabled()
        elif path == "/api/pixeljoy/bluetooth":
            self._handle_pixeljoy_bluetooth()
        elif path == "/api/pixeljoy/test":
            self._handle_pixeljoy_test()
        elif path == "/api/pixeljoy/replay":
            self._handle_pixeljoy_replay()
        elif path == "/api/story/mode":
            self._handle_story_mode()
        elif path == "/api/story/beat":
            self._handle_story_beat()
        elif path == "/api/story/images/generate":
            self._handle_story_images_generate()
        elif path == "/api/story/presence":
            self._handle_story_presence()
        elif path == "/api/story/chat":
            self._handle_story_chat()
        elif path == "/api/story/chat/delete":
            self._handle_story_chat_delete()
        elif path == "/api/playback":
            self._handle_playback_start()
        else:
            self._send_json(404, {"error": "not found"})

    def _handle_select(self) -> None:
        try:
            body = self._read_json()
            model_id = body.get("id")
            if not isinstance(model_id, str) or not model_id:
                raise ValueError("missing 'id'")
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return

        try:
            status = self.manager.start_model(model_id)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        except Exception as exc:
            self._send_json(500, {"error": str(exc), "status": self.manager.status()})
            return

        self._send_json(200, {"ok": True, "status": status})

    def _handle_mote_touch(self) -> None:
        mote = self.manager.mote
        if mote is None:
            self._send_json(503, {"error": "Mote is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        try:
            count = int(body.get("count", 1))
        except (TypeError, ValueError):
            count = 1
        self._send_json(200, mote.touch(count))

    def _handle_mote_config(self) -> None:
        mote = self.manager.mote
        if mote is None:
            self._send_json(503, {"error": "Mote is not available"})
            return
        try:
            body = self._read_json()
            payload = mote.update_config(body)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        trivia = getattr(self.manager, "trivia", None)
        if trivia is not None:
            trivia.on_config_updated()
            payload["trivia"] = trivia.state_payload()
        pet = getattr(self.manager, "pet", None)
        if pet is not None:
            snapshot = pet.set_auto_walk(
                bool((payload.get("config") or {}).get("pet_auto_walk", True)),
                notify=False,
            )
            payload["pet"] = snapshot
        self._send_json(200, payload)

    def _handle_mote_close_window(self) -> None:
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        profile = body.get("profile") or "main"
        if not isinstance(profile, str) or not (1 <= len(profile) <= 32):
            self._send_json(400, {"error": "invalid profile"})
            return
        if not all(ch.isalnum() or ch in "_-" for ch in profile):
            self._send_json(400, {"error": "invalid profile"})
            return
        launcher = REPO_ROOT / "mote"
        env = os.environ.copy()
        if not env.get("HOME"):
            env["HOME"] = str(Path.home())
        try:
            subprocess.Popen(
                [str(launcher), "--close-profile", profile],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
            )
        except OSError as exc:
            self._send_json(500, {"error": str(exc)})
            return
        self._send_json(200, {"ok": True, "profile": profile})

    def _handle_mote_chatlog(self) -> None:
        mote = self.manager.mote
        if mote is None:
            self._send_json(503, {"error": "Mote is not available"})
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        role = body.get("role")
        content = body.get("content")
        if role not in ("user", "assistant"):
            self._send_json(400, {"error": "role must be user or assistant"})
            return
        if not isinstance(content, str) or not content.strip():
            self._send_json(400, {"error": "content must be non-empty text"})
            return
        content = content.strip()
        if len(content) > 4000:
            content = content[:4000]
        try:
            message_id = mote.append_chat_message(role, content)
        except Exception as exc:
            self._send_json(500, {"error": str(exc)})
            return
        self._send_json(200, {"ok": True, "id": message_id})

    def _handle_mote_think(self) -> None:
        mote = self.manager.mote
        if mote is None:
            self._send_json(503, {"error": "Mote is not available"})
            return
        cloud_only = bool(
            mote.config.get("companion_enabled")
            and mote.config.get("companion_mode") == "cloud"
        )
        status = self.manager.status()
        if not cloud_only and not status["ready"]:
            detail = status["error"] or (
                "model is loading" if status["starting"] else "no model is ready"
            )
            self._send_json(503, {"error": detail})
            return
        ok, reason = mote.trigger_now()
        if not ok:
            self._send_json(409, {"error": reason, "state": mote.get_payload()})
            return
        self._send_json(200, {"ok": True, "queued": True})

    def _handle_chat(self) -> None:
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return

        messages = body.get("messages")
        if not isinstance(messages, list) or not messages:
            self._send_json(400, {"error": "messages must be a non-empty list"})
            return

        clean_messages = []
        for msg in messages:
            if not isinstance(msg, dict):
                self._send_json(400, {"error": "each message must be an object"})
                return
            role = msg.get("role")
            content = msg.get("content")
            if role not in ("system", "user", "assistant") or not isinstance(content, str):
                self._send_json(400, {"error": "invalid message format"})
                return
            clean_messages.append({"role": role, "content": content})

        status = self.manager.status()
        if not status["ready"]:
            detail = status["error"] or (
                "model is loading" if status["starting"] else "no model is ready"
            )
            self._send_json(503, {"error": detail})
            return

        stream = bool(body.get("stream", True))
        try:
            max_tokens = int(body.get("max_tokens", self.manager.default_max_tokens))
        except (TypeError, ValueError):
            max_tokens = self.manager.default_max_tokens
        max_tokens = max(1, min(max_tokens, 2048))

        try:
            temperature = float(body.get("temperature", self.manager.default_temperature))
        except (TypeError, ValueError):
            temperature = self.manager.default_temperature
        temperature = max(0.0, min(temperature, 2.0))

        payload = {
            "model": status["active_model"] or "local",
            "messages": clean_messages,
            "stream": stream,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        self.manager.inference_lock.acquire()
        conn = http.client.HTTPConnection(
            "127.0.0.1", self.manager.llama_port, timeout=600
        )
        try:
            conn.request(
                "POST",
                "/v1/chat/completions",
                body=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream" if stream else "application/json",
                },
            )
            resp = conn.getresponse()

            if resp.status != 200:
                detail = resp.read(4000).decode("utf-8", errors="replace")
                self._send_json(
                    502,
                    {
                        "error": f"llama-server returned HTTP {resp.status}",
                        "detail": detail,
                    },
                )
                return

            if stream:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                try:
                    while True:
                        chunk = resp.read(1024)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    # Browser cancelled or stopped generation.
                    self.close_connection = True
                return

            data = resp.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(data)
            except BrokenPipeError:
                self.close_connection = True
        except (OSError, http.client.HTTPException) as exc:
            self._send_json(502, {"error": f"could not reach llama-server: {exc}"})
        finally:
            conn.close()
            self.manager.inference_lock.release()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pi4Agent chat WebUI server")
    parser.add_argument("--host", help="bind address (default 0.0.0.0)")
    parser.add_argument("--port", type=int, help="HTTP port (default 8000)")
    parser.add_argument("--llama-bin", help="path to llama-server binary")
    parser.add_argument("--llama-port", type=int, help="internal llama-server port (default 8080)")
    parser.add_argument("--models-dir", help="models directory (default ~/AI/models)")
    parser.add_argument("--threads", type=int, help="CPU threads for llama-server")
    parser.add_argument("--ctx-size", type=int, help="context size for llama-server")
    parser.add_argument("--model", help="model id to auto-start")
    parser.add_argument(
        "--portal-port",
        type=int,
        help="captive portal redirect port (default 80; 0 disables)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    manifest = load_manifest()
    manager = ModelManager(manifest, args)
    mote = MoteEngine(manager)
    manager.mote = mote
    guest = GuestStore(mote.state_dir / "guest.db")
    manager.guest = guest
    trivia = TriviaService(manager, mote.state_dir)
    manager.trivia = trivia
    companion = CompanionService(manager, mote.state_dir)
    manager.companion = companion
    pixeljoy = PixelJoyService(manager, mote.state_dir)
    manager.pixeljoy = pixeljoy
    story = StoryService(manager, mote.state_dir)
    manager.story = story
    story_images = StoryImageService(manager, mote.state_dir)
    manager.story_images = story_images
    night_messages = NightMessageService(manager, mote.state_dir)
    manager.night_messages = night_messages
    playback = PlaybackService(manager, mote.state_dir)
    manager.playback = playback

    def _persist_pet_auto_walk(enabled: bool) -> None:
        try:
            mote.update_config({"pet_auto_walk": bool(enabled)})
        except Exception as exc:
            log(f"pet: failed to persist auto_walk: {exc}")

    manager.pet = PetController(
        auto_walk=bool(mote.config.get("pet_auto_walk", True)),
        on_auto_walk_change=_persist_pet_auto_walk,
    )

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    handler_cls = type(
        "BoundPi4AgentHandler",
        (Pi4AgentHandler,),
        {"manager": manager},
    )

    httpd = Server((manager.host, manager.port), handler_cls)
    portal_port = (
        args.portal_port
        if args.portal_port is not None
        else env_int("PI4AGENT_PORTAL_PORT", 80)
    )
    portal_httpd = None
    if portal_port and portal_port != manager.port:
        try:
            portal_httpd = Server(("0.0.0.0", portal_port), handler_cls)
            portal_httpd.portal_only = True
            threading.Thread(
                target=portal_httpd.serve_forever,
                name="portal-http",
                daemon=True,
                kwargs={"poll_interval": 0.5},
            ).start()
        except OSError as exc:
            log(f"  captive portal port {portal_port} unavailable: {exc}")
            portal_httpd = None

    def _shutdown(*_args):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    log(f"Pi4Agent serving on http://{manager.host}:{manager.port}")
    log(f"  models dir: {manager.models_dir}")
    log(f"  llama-server: {manager.llama_bin} (port {manager.llama_port})")
    log(f"  threads={manager.threads} ctx={manager.ctx_size}")
    if portal_httpd is not None:
        log(
            f"  captive portal: port {portal_port} -> "
            f"http://{GUEST_GATEWAY}:{manager.port}/guest"
        )

    starter = threading.Thread(target=manager.auto_start, name="model-autostart", daemon=True)
    starter.start()

    mote_enabled = os.environ.get("PI4AGENT_MOTE", "1").lower() not in ("0", "false", "no", "off")
    if mote_enabled:
        mote.start()
        log("  mote: autonomous presence enabled (open /mote)")
    else:
        log("  mote: disabled via PI4AGENT_MOTE")

    trivia.start()
    log("  trivia: background question bank enabled (open /mote -> Games -> Trivia)")
    companion.start()
    if mote.config.get("companion_enabled", False):
        log(
            "  companion: enabled ("
            + ("cloud only" if mote.config.get("companion_mode") == "cloud" else "local + cloud")
            + ")"
        )
    else:
        log("  companion: optional cloud layer off")
    pixeljoy.start()
    story.start()
    story_images.start()
    night_messages.start()
    si_state = story_images.state_payload()
    if si_state.get("enabled"):
        log(
            "  story images: enabled (" + si_state["model"] + ", " + si_state["style"]
            + f", {si_state['per_day']}/day, Meta key "
            + ("configured" if si_state.get("configured") else "missing")
            + ", gallery /gallery)"
        )
    else:
        log("  story images: off (gallery /gallery)")
    night_state = night_messages.state_payload()
    log(
        "  night messages: "
        + ("sleep active" if night_state.get("sleeping") else "sleep off")
        + f" · {night_state.get('count', 0)} saved"
    )
    pj_state = pixeljoy.state_payload()
    if pj_state.get("enabled"):
        log(
            "  pixeljoy: enabled"
            + (f" -> {pj_state.get('name') or pj_state.get('model')} {pj_state.get('address')}" if pj_state.get("configured") else " (no panel connected yet)")
            + f" [{pj_state.get('status')}]"
        )
    else:
        log("  pixeljoy: off")
    if mote.config.get("story_mode_enabled", False):
        log("  story: Story mode enabled (quantum explorer)")
    else:
        log("  story: Story mode off")

    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        log("shutting down")
    finally:
        if portal_httpd is not None:
            portal_httpd.shutdown()
            portal_httpd.server_close()
        httpd.server_close()
        night_messages.stop()
        story_images.stop()
        story.stop()
        pixeljoy.stop()
        companion.stop()
        trivia.stop()
        mote.stop()
        manager.stop()
        if manager.guest is not None:
            manager.guest.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
