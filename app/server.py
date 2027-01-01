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
from urllib.parse import parse_qs, urlsplit

try:
    from mote import MoteEngine
except ImportError:  # when imported as app.server from the repo root
    from .mote import MoteEngine

REPO_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = REPO_ROOT / "app" / "static"
MANIFEST_PATH = REPO_ROOT / "models.json"
LOG_DIR = REPO_ROOT / "logs"
LLAMA_LOG_PATH = LOG_DIR / "llama-server.log"
GGUF_MAGIC = b"GGUF"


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
        self.mote = None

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

    def do_GET(self) -> None:  # noqa: N802
        path = urlsplit(self.path).path

        if path == "/api/status":
            self._send_json(200, self.manager.status())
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
            self._send_json(200, mote.get_payload())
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
            record = mote.random_thought(exclude_id=exclude_id)
            if record is None:
                self._send_json(404, {"error": "no archived thoughts"})
                return
            self._send_json(200, record)
            return

        self._serve_static(path)

    def _serve_static(self, path: str) -> None:
        if path in ("/", ""):
            rel = "index.html"
        elif path in ("/mote", "/mote/"):
            rel = "mote.html"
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

    def do_POST(self) -> None:  # noqa: N802
        path = urlsplit(self.path).path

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
        status = self.manager.status()
        if not status["ready"]:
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
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    manifest = load_manifest()
    manager = ModelManager(manifest, args)
    mote = MoteEngine(manager)
    manager.mote = mote

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    handler_cls = type(
        "BoundPi4AgentHandler",
        (Pi4AgentHandler,),
        {"manager": manager},
    )

    httpd = Server((manager.host, manager.port), handler_cls)

    def _shutdown(*_args):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    log(f"Pi4Agent serving on http://{manager.host}:{manager.port}")
    log(f"  models dir: {manager.models_dir}")
    log(f"  llama-server: {manager.llama_bin} (port {manager.llama_port})")
    log(f"  threads={manager.threads} ctx={manager.ctx_size}")

    starter = threading.Thread(target=manager.auto_start, name="model-autostart", daemon=True)
    starter.start()

    mote_enabled = os.environ.get("PI4AGENT_MOTE", "1").lower() not in ("0", "false", "no", "off")
    if mote_enabled:
        mote.start()
        log("  mote: autonomous presence enabled (open /mote)")
    else:
        log("  mote: disabled via PI4AGENT_MOTE")

    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        log("shutting down")
    finally:
        httpd.server_close()
        mote.stop()
        manager.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
