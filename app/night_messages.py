"""Qwen-generated calm messages for Mote's sleep screen.

While Mote is sleeping, the display is nearly black with a breathing dot and a
short, dim-but-readable nighttime line. Qwen writes new lines slowly in the
background; a persistent pool (max 100) is reused and rotated, and once full
the oldest messages are deleted. Active NWS alerts are passed into the prompt
so a line can gently acknowledge them without alarm.
"""

from __future__ import annotations

import copy
import json
import random
import re
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

try:
    from mote import _atomic_write_json, _load_json, clean_ascii, is_sleeping, log
except ImportError:  # imported as app.night_messages
    from .mote import _atomic_write_json, _load_json, clean_ascii, is_sleeping, log

MAX_NIGHT_MESSAGES = 100
ROTATE_SECONDS = 60
POOL_BUILD_GENERATE_SECONDS = 120
STEADY_GENERATE_SECONDS = 480
RETRY_SECONDS = 120
LLM_MAX_TOKENS = 65
FALLBACK_MESSAGE = "The meadow is quiet. The stars keep watch."

DEFAULT_STATE = {
    "messages": [],
    "next_id": 1,
    "current_id": 0,
    "next_rotate_at": 0,
    "next_generate_at": 0,
    "last_generated_at": 0,
    "last_error": "",
}

_BAD_MARKERS = (
    "as an ai",
    "i am an ai",
    "i'm an ai",
    "language model",
    "system prompt",
    "these rules",
    "night message:",
    "return only",
    "rest in peace",
    "rest in eternal",
    "sleep forever",
    "never wake",
    "goodbye",
    "farewell",
    "final sleep",
    "death",
    "dying",
    "passed away",
    "gone forever",
    "end of the road",
    "last night",
)
_BAD_PREFIX = re.compile(
    r"^(?:softly\s+|gently\s+)?(?:touch|close your eyes|breathe|wake up|look at|listen to|open your|take a deep)\b",
    re.IGNORECASE,
)


def _word_set(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z'-]*", str(text or "").lower())
    return {w for w in words if len(w) >= 3}


def clean_night_message(text: str) -> str:
    raw = clean_ascii(str(text or ""), 240)
    raw = re.sub(r"\s+", " ", raw).strip()
    raw = re.sub(
        r"^(?:night(?:time)?(?: message)?|message|mote)\s*[:\-]\s*",
        "",
        raw,
        flags=re.IGNORECASE,
    )
    raw = raw.strip().strip("\"'`* ")
    if not raw:
        return ""
    low = raw.lower()
    if any(marker in low for marker in _BAD_MARKERS):
        return ""
    if _BAD_PREFIX.match(raw):
        return ""
    # Keep the first complete sentence (or first sentence with punctuation added).
    parts = re.split(r"(?<=[.!?])\s+", raw)
    sentence = ""
    for part in parts:
        candidate = part.strip()
        if not candidate:
            continue
        if candidate.endswith("?"):
            continue
        if candidate[-1] not in ".!?":
            if candidate[-1] in ",;:-":
                candidate = candidate[:-1].rstrip()
            candidate += "."
        sentence = candidate
        break
    if not sentence:
        return ""
    sentence = re.sub(
        r"\b([A-Za-z][A-Za-z'-]{1,})\b(?:\s+\1\b)+",
        r"\1",
        sentence,
        flags=re.IGNORECASE,
    )
    sentence = re.sub(r"\s+", " ", sentence).strip()
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", sentence)
    if len(words) < 4:
        return ""
    if len(words) > 28:
        sentence = " ".join(words[:26]).rstrip(" ,;:-") + "."
    if len(sentence) > 170:
        cut = sentence[:169].rsplit(" ", 1)[0].rstrip(" ,;:-")
        sentence = cut + "."
    return sentence


class NightMessageService:
    def __init__(self, manager, state_dir: str | Path) -> None:
        self.manager = manager
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "night_messages.json"
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._generating = False
        self.state = self._sanitize_state(
            _load_json(self.state_path, copy.deepcopy(DEFAULT_STATE))
        )

    def _sanitize_state(self, data) -> dict:
        state = copy.deepcopy(DEFAULT_STATE)
        if isinstance(data, dict):
            state.update(data)
        messages = []
        seen = set()
        for item in state.get("messages") or []:
            if not isinstance(item, dict):
                continue
            text = clean_night_message(item.get("text"))
            if not text:
                continue
            key = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            try:
                mid = int(item.get("id") or 0)
            except (TypeError, ValueError):
                mid = 0
            if mid <= 0:
                mid = len(messages) + 1
            messages.append(
                {
                    "id": mid,
                    "text": text,
                    "ts": int(item.get("ts") or 0),
                    "alert": str(item.get("alert") or "")[:240],
                }
            )
        messages = messages[-MAX_NIGHT_MESSAGES:]
        state["messages"] = messages
        max_id = max((int(m.get("id") or 0) for m in messages), default=0)
        try:
            next_id = int(state.get("next_id") or 0)
        except (TypeError, ValueError):
            next_id = 0
        state["next_id"] = max(max_id + 1, next_id, 1)
        current_id = int(state.get("current_id") or 0)
        if messages and not any(int(m.get("id") or 0) == current_id for m in messages):
            current_id = int(messages[-1]["id"])
        if not messages:
            current_id = 0
        state["current_id"] = current_id
        for key in ("next_rotate_at", "next_generate_at", "last_generated_at"):
            try:
                state[key] = max(0, int(state.get(key) or 0))
            except (TypeError, ValueError):
                state[key] = 0
        state["last_error"] = str(state.get("last_error") or "")[:300]
        return state

    def _save_locked(self) -> None:
        try:
            _atomic_write_json(self.state_path, self.state)
        except OSError as exc:
            log(f"night messages: could not save state: {exc}")

    def _config(self) -> dict:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return {}
        try:
            with mote._lock:
                return dict(mote.config)
        except Exception:  # noqa: BLE001
            return dict(getattr(mote, "config", {}) or {})

    def _weather_context(self, config: dict) -> tuple[str, str]:
        mote = getattr(self.manager, "mote", None)
        weather = getattr(mote, "weather", None) if mote is not None else None
        if weather is None:
            return "", ""
        try:
            data = weather.snapshot(config) or {}
        except Exception:  # noqa: BLE001
            data = {}
        temp = data.get("temperature")
        unit = data.get("temperature_unit") or "F"
        forecast = str(data.get("short_forecast") or "").strip()
        bits = []
        if temp is not None:
            bits.append(f"{temp} degrees {unit}")
        if forecast:
            bits.append(forecast)
        weather_text = ", ".join(bits) if bits else "a quiet night"
        alerts = []
        for item in data.get("alerts") or []:
            label = str(item or "").strip()
            if label:
                alerts.append(label)
        return weather_text, "; ".join(alerts[:2])

    def _build_prompt(self, config: dict, now: float) -> tuple[str, str, str]:
        weather_text, alerts_text = self._weather_context(config)
        local = datetime.fromtimestamp(now).astimezone()
        time_text = local.strftime("%-I:%M %p")
        with self._lock:
            recent = [str(m.get("text") or "") for m in self.state.get("messages", [])[-12:]]
        recent_text = " | ".join(recent[-6:]) if recent else "(none yet)"
        lines = [
            "You are Mote, a quiet presence resting on a small screen in a dark room while someone sleeps. "
            "Write ONE gentle, pleasant nighttime message for the sleep screen. Use 8 to 18 words, one complete sentence ending with a period. "
            "Plain ASCII only: no quotes, emojis, markdown, questions, lists, or instructions. Keep it calm, warm, alive, and softly poetic about night, stars, the quiet meadow, rest, or gentle weather. "
            "Write a gentle observation or wish, not a command or instruction. Do not mention body parts or hands. "
            "Do not mention death, dying, farewells, 'rest in peace', sleeping forever, loneliness, or anything eerie or sad. "
            "Never mention AI, models, prompts, or rules. Do not repeat any recent message.",
            f"Local time: {time_text}. Weather: {weather_text}.",
            f"Recent messages (do not reuse): {recent_text}",
        ]
        if alerts_text:
            lines.append(
                f"Active NWS alert: {alerts_text}. Gently and calmly acknowledge it without alarm or drama."
            )
        lines.append("Return only the one-sentence night message:")
        return "\n".join(lines), weather_text, alerts_text

    def _call_llm(self, prompt: str) -> str:
        status = self.manager.status()
        payload = {
            "model": status.get("active_model") or "local",
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": LLM_MAX_TOKENS,
            "temperature": 0.9,
            "frequency_penalty": 0.3,
            "presence_penalty": 0.15,
            "stop": ["\n\n"],
        }
        url = f"http://127.0.0.1:{self.manager.llama_port}/v1/chat/completions"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            body = response.read()
        data = json.loads(body.decode("utf-8", errors="replace"))
        message = (data.get("choices") or [{}])[0].get("message") or {}
        return str(message.get("content") or message.get("reasoning_content") or "")

    def _similar_existing_locked(self, text: str) -> bool:
        words = _word_set(text)
        if not words:
            return True
        for item in self.state.get("messages") or []:
            existing = _word_set(item.get("text"))
            if not existing:
                continue
            denom = min(len(words), len(existing))
            if denom >= 4 and len(words & existing) / denom >= 0.7:
                return True
        return False

    def _generate_message(self, config: dict, now: float) -> dict:
        prompt, weather_text, alerts_text = self._build_prompt(config, now)
        log("night messages: asking qwen for a nighttime line")
        raw = self._call_llm(prompt)
        text = clean_night_message(raw)
        if not text:
            raise RuntimeError("Qwen night message was empty or invalid")
        with self._lock:
            if self._similar_existing_locked(text):
                raise RuntimeError("Qwen night message was too similar to an existing line")
            state = self.state
            messages = list(state.get("messages") or [])
            message_id = int(state.get("next_id") or 1)
            state["next_id"] = message_id + 1
            entry = {
                "id": message_id,
                "text": text,
                "ts": int(now),
                "alert": alerts_text[:240],
            }
            messages.append(entry)
            dropped = 0
            if len(messages) > MAX_NIGHT_MESSAGES:
                dropped = len(messages) - MAX_NIGHT_MESSAGES
                messages = messages[-MAX_NIGHT_MESSAGES:]
            state["messages"] = messages
            state["current_id"] = message_id
            state["next_rotate_at"] = int(now + ROTATE_SECONDS)
            next_gap = (
                POOL_BUILD_GENERATE_SECONDS
                if len(messages) < 5
                else STEADY_GENERATE_SECONDS
            )
            state["next_generate_at"] = int(now + next_gap)
            state["last_generated_at"] = int(now)
            state["last_error"] = ""
            self._save_locked()
            count = len(messages)
        extra = f" (deleted {dropped} oldest)" if dropped else ""
        log(f"night messages: saved #{message_id} ({weather_text}; {count}/{MAX_NIGHT_MESSAGES}){extra}: {text}")
        return entry

    def _pick_next_locked(self) -> dict | None:
        messages = list(self.state.get("messages") or [])
        if not messages:
            return None
        current_id = int(self.state.get("current_id") or 0)
        index = next(
            (i for i, item in enumerate(messages) if int(item.get("id") or 0) == current_id),
            -1,
        )
        if index < 0:
            return messages[-1]
        if len(messages) == 1:
            return messages[0]
        return messages[(index + 1) % len(messages)]

    def _rotate_locked(self, now: float) -> None:
        chosen = self._pick_next_locked()
        if chosen is None:
            return
        changed = int(chosen.get("id") or 0) != int(self.state.get("current_id") or 0)
        self.state["current_id"] = int(chosen.get("id") or 0)
        self.state["next_rotate_at"] = int(now + ROTATE_SECONDS)
        if changed:
            self._save_locked()
        else:
            # Avoid rebuilding every loop when only one message exists.
            self.state["next_rotate_at"] = int(now + ROTATE_SECONDS)

    def state_payload(self) -> dict:
        config = self._config()
        sleeping = is_sleeping(config)
        with self._lock:
            messages = list(self.state.get("messages") or [])
            current_id = int(self.state.get("current_id") or 0)
            current = None
            for item in messages:
                if int(item.get("id") or 0) == current_id:
                    current = item
                    break
            if current is None and messages:
                current = messages[-1]
            message = str(current.get("text")) if current else FALLBACK_MESSAGE
            return {
                "sleeping": sleeping,
                "message": message,
                "message_id": int(current.get("id") or 0) if current else 0,
                "alert": str(current.get("alert") or "")[:240] if current else "",
                "count": len(messages),
                "generating": bool(self._generating),
                "last_error": str(self.state.get("last_error") or ""),
                "next_rotate_at": int(self.state.get("next_rotate_at") or 0),
                "next_generate_at": int(self.state.get("next_generate_at") or 0),
            }

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._wake.clear()
        self._thread = threading.Thread(
            target=self._run, name="night-messages", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def on_config_updated(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        while not self._stop.is_set():
            wait_seconds = 5.0
            try:
                config = self._config()
                if not config.get("sleep_enabled", False) or not is_sleeping(config):
                    wait_seconds = 5.0
                else:
                    now = time.time()
                    need_generate = False
                    with self._lock:
                        if not self._generating:
                            messages = list(self.state.get("messages") or [])
                            if messages and (
                                not any(
                                    int(m.get("id") or 0) == int(self.state.get("current_id") or 0)
                                    for m in messages
                                )
                                or now >= float(self.state.get("next_rotate_at") or 0)
                            ):
                                self._rotate_locked(now)
                            if now >= float(self.state.get("next_generate_at") or 0):
                                need_generate = True
                                self._generating = True
                        wait_seconds = 2.0
                    if need_generate:
                        status = self.manager.status()
                        if not status.get("ready"):
                            with self._lock:
                                self._generating = False
                                self.state["next_generate_at"] = int(now + 30)
                                self._save_locked()
                        else:
                            gate = self.manager.inference_lock
                            if not gate.acquire(blocking=False):
                                with self._lock:
                                    self._generating = False
                                    self.state["next_generate_at"] = int(now + 30)
                                    self._save_locked()
                            else:
                                try:
                                    self._generate_message(config, now)
                                except Exception as exc:  # noqa: BLE001
                                    message = str(exc)[:240]
                                    with self._lock:
                                        self.state["last_error"] = message
                                        self.state["next_generate_at"] = int(
                                            time.time() + RETRY_SECONDS
                                        )
                                        self._save_locked()
                                    log(f"night messages: generation failed: {message}")
                                finally:
                                    with self._lock:
                                        self._generating = False
                                    gate.release()
            except Exception as exc:  # noqa: BLE001
                log(f"night messages: loop error: {exc}")
                wait_seconds = 5.0
            if self._stop.is_set():
                break
            self._wake.wait(max(0.2, wait_seconds))
            self._wake.clear()
