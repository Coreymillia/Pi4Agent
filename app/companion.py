"""Optional cloud companion layer for Mote.

Strictly opt-in. When enabled, a second presence (Cloud Mote) can chat with the
local Qwen Mote using Groq's OpenAI-compatible chat completions API.

Design notes:
- Pair mode is local-first and strictly turn-based. Groq is never called until
  the local model has produced the pending reply, and local is not prompted
  again until the cloud reply exists.
- Cloud-only mode lets Groq run without Qwen (for testing/demo use).
- A minimum gap between turns prevents over-triggering. Daily caps are ceilings,
  not targets: unused requests are never spent just to catch up.
- Groq quota rules mirror DaliCam's AutoBot: 3 models with 100/day each, a soft
  switch limit of 90/model, failover on 429/cap, and a total daily cap (300 by
  default).
"""

from __future__ import annotations

import copy
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    from mote import (
        MOOD_PRESETS,
        SPARKS,
        _atomic_write_json,
        _load_json,
        clean_ascii,
        is_sleeping,
        log,
    )
except ImportError:  # imported as app.companion
    from .mote import (
        MOOD_PRESETS,
        SPARKS,
        _atomic_write_json,
        _load_json,
        clean_ascii,
        is_sleeping,
        log,
    )

GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS = [
    {"id": "openai/gpt-oss-20b", "label": "GPT-OSS 20B", "gpt_oss": True},
    {"id": "openai/gpt-oss-120b", "label": "GPT-OSS 120B", "gpt_oss": True},
    {"id": "qwen/qwen3.8-27b", "label": "QWEN3.8 27B", "gpt_oss": False},
]
GROQ_MODEL_IDS = [item["id"] for item in GROQ_MODELS]
GROQ_MODEL_BY_ID = {item["id"]: item for item in GROQ_MODELS}
DEFAULT_GROQ_MODEL = GROQ_MODEL_IDS[0]
GROQ_MODEL_DAILY_LIMIT = 100
GROQ_MODEL_SOFT_LIMIT = 90
DEFAULT_DAILY_CAP = 300
DEFAULT_MIN_GAP_SECONDS = 300
DEFAULT_LOW_QUOTA_PERCENT = 25
DEFAULT_BUBBLE_MODE = "single"
MIN_GAP_SECONDS = 30
MAX_GAP_SECONDS = 86400
MAX_COMPANION_MESSAGES = 24
MAX_COMPANION_MESSAGE_CHARS = 300
MAX_LOCAL_TOKENS = 90
MAX_GROQ_TOKENS = 160
LOCAL_RETRY_SECONDS = 30
NETWORK_RETRY_SECONDS = 45
QUOTA_RETRY_SECONDS = 900

DEFAULT_STATE = {
    "day_key": "",
    "used_by_model": {},
    "model_limits": {},
    "messages": [],
    "next_message_id": 1,
    "next_at": 0,
    "last_message_at": 0,
    "last_groq_at": 0,
    "last_success_at": 0,
    "last_model": "",
    "last_error": "",
    "retry_after": 0,
}


def utc_day_key(now: float) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(now))


def parse_duration_seconds(value: str) -> int:
    """Parse Groq/HTTP duration strings such as '1m2.5s', '24h', or '120'."""
    text = str(value or "").strip().lower()
    if not text:
        return 0
    total = 0.0
    matched = False
    for number, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h|d)?", text):
        matched = True
        try:
            amount = float(number)
        except ValueError:
            continue
        factor = {
            "ms": 0.001,
            "s": 1.0,
            "m": 60.0,
            "h": 3600.0,
            "d": 86400.0,
        }.get(unit or "s", 1.0)
        total += amount * factor
    if not matched:
        return 0
    return max(0, int(round(total)))


def _header_int(headers: dict, name: str) -> int:
    raw = headers.get(name.lower())
    if raw is None:
        return -1
    try:
        return int(float(str(raw).strip()))
    except (TypeError, ValueError):
        return -1


def _header_duration(headers: dict, name: str) -> int:
    raw = headers.get(name.lower())
    if not raw:
        return 0
    return parse_duration_seconds(str(raw))


def _header_text(headers: dict, name: str) -> str:
    raw = headers.get(name.lower())
    return str(raw or "").strip()


def _clean_message(raw: str, speaker: str) -> str:
    text = str(raw or "")
    text = re.sub(r"<\|[^|]*\|>", " ", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Keep only the first few non-empty lines; small models sometimes add notes.
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.upper().startswith(("MOOD:", "THOUGHT:", "WONDER:", "NOTE:", "SYSTEM:")):
            continue
        lines.append(line)
        if len(lines) >= 3:
            break
    text = " ".join(lines) if lines else text
    text = re.sub(
        r"^(?:(?:LOCAL\s+)?MOTE|CLOUD\s+MOTE|THOUGHT|REPLY|ASSISTANT|USER)\s*:\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"^\s*[-*]\s+", "", text)
    cleaned = clean_ascii(text, MAX_COMPANION_MESSAGE_CHARS)
    low = cleaned.lower()
    for marker in (
        "as an ai",
        "language model",
        "you are a small presence",
        "write a new thought",
        "say the first thing",
        "reply to cloud mote",
        "recent conversation:",
        "never mention being",
        "plain ascii only",
    ):
        if marker in low:
            return ""
    # Avoid one-word fragments or straight prompt echoes.
    if len(cleaned) < 4:
        return ""
    return cleaned


def build_local_prompt(
    messages: list[dict], mood: str, weather_line: str = ""
) -> str:
    opener = not any(m.get("speaker") == "cloud" for m in messages[-6:])
    lines = [
        "You are Mote, a small presence living on a tiny screen. You are talking "
        "with Cloud Mote, another small presence. Reply in 1 or 2 short sentences, "
        "10 to 30 words. Stay in your own voice: curious, dryly funny, quietly "
        "observant. Do not repeat what was said. Never mention being an AI, a model, "
        "prompts, or tokens. Plain ASCII only, no name prefix.",
        f"Your mood: {mood}.",
    ]
    if weather_line:
        lines.append(weather_line)
    recent = messages[-4:]
    if recent:
        lines.append("Recent conversation:")
        for item in recent:
            name = "Cloud Mote" if item.get("speaker") == "cloud" else "Mote"
            lines.append(f"{name}: {item.get('text', '')}")
    if opener:
        suggestion = SPARKS[time.time_ns() % len(SPARKS)]
        lines.append(
            f"Start the conversation with a small observation or question. "
            f"Suggestion: {suggestion}. Say it as Mote now."
        )
    else:
        lines.append("Reply to Cloud Mote's last message as Mote now.")
    return "\n".join(lines)


def build_cloud_messages(mode: str, messages: list[dict]) -> list[dict]:
    if mode == "cloud":
        system = (
            "You are Cloud Mote, a small cloud-born presence living on a little "
            "screen. Your thoughts simply appear on screen. Your voice is curious, "
            "dryly funny, quietly observant, occasionally uneasy; plain, concrete, "
            "and a little off-centre. Write 1 or 2 short sentences, 12 to 35 words. "
            "Never mention being an AI, a model, prompts, or tokens. Plain ASCII "
            "only; no markdown, no lists, no name prefix."
        )
        recent = messages[-5:]
        lines = ["Your recent thoughts (do not repeat them):"]
        for item in recent:
            if item.get("speaker") == "cloud":
                lines.append(f"- {item.get('text', '')}")
        lines.append("Write Cloud Mote's next thought now.")
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": "\n".join(lines)},
        ]

    system = (
        "You are Cloud Mote, a small cloud-born companion presence talking with "
        "Mote, a local presence on a tiny screen. Reply in 1 or 2 short sentences, "
        "10 to 35 words. Stay curious, warmly wry, and quietly observant; give the "
        "conversation something new to notice or wonder about. Do not repeat what "
        "Mote said. Never mention being an AI, a model, prompts, or tokens. Plain "
        "ASCII only; no markdown, no lists, no name prefix."
    )
    out = [{"role": "system", "content": system}]
    recent = messages[-6:]
    if not recent:
        out.append(
            {
                "role": "user",
                "content": "Start the conversation with a short observation or question.",
            }
        )
        return out
    for item in recent:
        role = "assistant" if item.get("speaker") == "cloud" else "user"
        out.append({"role": role, "content": str(item.get("text") or "")})
    return out


def _extract_groq_error(body: bytes, fallback: str) -> str:
    text = body.decode("utf-8", errors="replace") if body else ""
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        parsed = None
    detail = ""
    if isinstance(parsed, dict):
        err = parsed.get("error")
        if isinstance(err, dict):
            detail = str(err.get("message") or "")
        elif isinstance(err, str):
            detail = err
        if not detail:
            detail = str(parsed.get("message") or "")
    if not detail:
        detail = clean_ascii(text, 180)
    detail = clean_ascii(detail or fallback, 200)
    return detail or fallback


class CompanionService:
    """Schedules and persists the optional local/cloud Mote conversation."""

    def __init__(self, manager, state_dir: str | Path) -> None:
        self.manager = manager
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "companion_state.json"
        self._lock = threading.RLock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._thinking_speaker = ""
        self.state = _load_json(self.state_path, DEFAULT_STATE)
        self._sanitize_state()
        with self._lock:
            self._save_locked()

    # ---- state / persistence -------------------------------------------

    def _sanitize_state(self) -> None:
        s = self.state
        s["day_key"] = str(s.get("day_key") or "")
        if not isinstance(s.get("used_by_model"), dict):
            s["used_by_model"] = {}
        used = {}
        for model in GROQ_MODEL_IDS:
            try:
                used[model] = max(0, int((s.get("used_by_model") or {}).get(model, 0) or 0))
            except (TypeError, ValueError):
                used[model] = 0
        s["used_by_model"] = used
        if not isinstance(s.get("model_limits"), dict):
            s["model_limits"] = {}
        limits = {}
        for model in GROQ_MODEL_IDS:
            raw = (s.get("model_limits") or {}).get(model)
            try:
                value = int(raw) if raw is not None else 0
            except (TypeError, ValueError):
                value = 0
            if value > 0:
                limits[model] = max(1, min(value, 250))
        s["model_limits"] = limits
        messages = []
        max_id = 0
        for item in s.get("messages") or []:
            if not isinstance(item, dict):
                continue
            speaker = str(item.get("speaker") or "").lower()
            text = str(item.get("text") or "").strip()
            if speaker not in ("local", "cloud") or not text:
                continue
            try:
                mid = int(item.get("id") or 0)
            except (TypeError, ValueError):
                mid = 0
            try:
                ts = int(item.get("ts") or 0)
            except (TypeError, ValueError):
                ts = 0
            if mid <= 0:
                mid = max_id + 1
            max_id = max(max_id, mid)
            messages.append(
                {"id": mid, "ts": ts, "speaker": speaker, "text": text[:MAX_COMPANION_MESSAGE_CHARS]}
            )
        s["messages"] = messages[-MAX_COMPANION_MESSAGES:]
        try:
            next_id = int(s.get("next_message_id") or 0)
        except (TypeError, ValueError):
            next_id = 0
        s["next_message_id"] = max(next_id, max_id + 1, 1)
        for key in (
            "next_at",
            "last_message_at",
            "last_groq_at",
            "last_success_at",
            "retry_after",
        ):
            try:
                s[key] = max(0, int(float(s.get(key) or 0)))
            except (TypeError, ValueError):
                s[key] = 0
        s["last_model"] = str(s.get("last_model") or "")
        s["last_error"] = str(s.get("last_error") or "")
        s.pop("model_reset_at", None)

    def _save_locked(self) -> None:
        try:
            _atomic_write_json(self.state_path, self.state)
        except OSError as exc:
            log(f"companion: failed to save state: {exc}")

    def _mote_config(self) -> dict:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return {}
        with mote._lock:
            return dict(mote.config)

    def _mote_mood(self, config: dict) -> str:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return "unsettled"
        try:
            forced = mote._active_hold_mood()
        except Exception:
            forced = None
        if forced:
            return forced
        with mote._lock:
            mood = str(mote.state.get("mood") or "unsettled")
            preset = MOOD_PRESETS.get(mood)
            if preset:
                return mood
            return mood or "unsettled"

    def _weather_line(self, config: dict) -> str:
        mote = getattr(self.manager, "mote", None)
        if mote is None or not config.get("weather_enabled", True):
            return ""
        try:
            return mote.weather.prompt_line(config)
        except Exception:
            return ""

    # ---- quota / scheduling helpers ------------------------------------

    @staticmethod
    def _api_key(config: dict) -> str:
        key = str(config.get("companion_groq_api_key") or "").strip()
        if key:
            return key
        return str(os.environ.get("GROQ_API_KEY") or "").strip()

    @staticmethod
    def _day_key(now: float) -> str:
        return utc_day_key(now)

    def _tick_quota_locked(self, now: float) -> bool:
        """Reset daily usage at UTC midnight; never reset merely on a 429 cooldown."""
        s = self.state
        day = utc_day_key(now)
        if s.get("day_key") != day:
            s["day_key"] = day
            s["used_by_model"] = {model: 0 for model in GROQ_MODEL_IDS}
            s["model_limits"] = {}
            return True
        return False

    def _model_effective_limit_locked(self, model: str) -> int:
        try:
            learned = int((self.state.get("model_limits") or {}).get(model, 0) or 0)
        except (TypeError, ValueError):
            learned = 0
        daily = learned if learned > 0 else GROQ_MODEL_DAILY_LIMIT
        return max(1, min(daily, GROQ_MODEL_SOFT_LIMIT))

    def _model_used_locked(self, model: str) -> int:
        try:
            return max(0, int((self.state.get("used_by_model") or {}).get(model, 0) or 0))
        except (TypeError, ValueError):
            return 0

    def _total_used_locked(self) -> int:
        return sum(self._model_used_locked(model) for model in GROQ_MODEL_IDS)

    def _model_order_locked(self, config: dict) -> list[str]:
        preferred = str(config.get("companion_groq_model") or DEFAULT_GROQ_MODEL).strip()
        if preferred not in GROQ_MODEL_BY_ID:
            preferred = DEFAULT_GROQ_MODEL
        order = [preferred] + [mid for mid in GROQ_MODEL_IDS if mid != preferred]
        return order

    def _available_models_locked(self, config: dict) -> list[str]:
        return [
            model
            for model in self._model_order_locked(config)
            if self._model_used_locked(model) < self._model_effective_limit_locked(model)
        ]

    def _quota_status_locked(self, config: dict, now: float) -> tuple[bool, str]:
        self._tick_quota_locked(now)
        try:
            cap = int(config.get("companion_daily_cap", DEFAULT_DAILY_CAP))
        except (TypeError, ValueError):
            cap = DEFAULT_DAILY_CAP
        cap = max(1, min(cap, 100000))
        total = self._total_used_locked()
        if total >= cap:
            return False, f"daily Groq cap reached ({total}/{cap}); resumes tomorrow"
        available = self._available_models_locked(config)
        if not available:
            return False, "Groq per-model daily limits reached; resumes tomorrow"
        return True, ""

    def _next_reset_hint_locked(self, now: float) -> int:
        # Daily counts reset at UTC midnight (matching DaliCam/Groq day quota).
        day = 86400
        return int((int(now // day) + 1) * day)

    def _next_speaker_locked(self, config: dict) -> str:
        if str(config.get("companion_mode") or "pair") == "cloud":
            return "cloud"
        messages = self.state.get("messages") or []
        if not messages:
            return "local"
        last_speaker = messages[-1].get("speaker")
        return "local" if last_speaker == "cloud" else "cloud"

    @staticmethod
    def _config_int(config: dict, key: str, default: int, low: int, high: int) -> int:
        try:
            value = int(config.get(key, default))
        except (TypeError, ValueError):
            value = default
        return max(low, min(value, high))

    @staticmethod
    def _awake_seconds_between(config: dict, start: float, end: float) -> float:
        """Approximate awake seconds in [start, end), honoring Mote's sleep window."""
        if end <= start:
            return 0.0
        if not config.get("sleep_enabled", False):
            return float(end - start)
        total = 0.0
        cursor = float(start)
        step = 300.0
        while cursor < end:
            chunk = min(step, end - cursor)
            if not is_sleeping(config, cursor + chunk / 2.0):
                total += chunk
            cursor += chunk
        return total

    def _pacing_locked(self, config: dict, now: float) -> dict:
        """Describe Groq request pacing relative to remaining day capacity.

        Above the reserve threshold pair mode replies immediately after Mote.
        At/below the threshold, Groq replies are spread across the remaining
        awake time until the UTC daily reset (never faster than the configured
        low-quota minimum gap). Cloud-only mode always uses the minimum gap.
        """
        self._tick_quota_locked(now)
        cap = self._config_int(config, "companion_daily_cap", DEFAULT_DAILY_CAP, 1, 100000)
        min_gap = self._config_int(
            config, "companion_min_gap_seconds", DEFAULT_MIN_GAP_SECONDS,
            MIN_GAP_SECONDS, MAX_GAP_SECONDS,
        )
        low_pct = self._config_int(
            config, "companion_low_quota_percent", DEFAULT_LOW_QUOTA_PERCENT, 0, 90
        )
        sum_limits = sum(self._model_effective_limit_locked(m) for m in GROQ_MODEL_IDS)
        capacity = max(1, min(cap, sum_limits))
        used_total = self._total_used_locked()
        remaining = max(0, capacity - used_total)
        reserve = int(round(capacity * low_pct / 100.0))
        low_quota = remaining <= reserve
        reset_at = self._next_reset_hint_locked(now)
        division = 0.0
        awake_to_reset = 0.0
        if low_quota and remaining > 0:
            awake_to_reset = self._awake_seconds_between(config, now, float(reset_at))
            if awake_to_reset > 0:
                division = awake_to_reset / float(remaining)
            else:
                division = float(MAX_GAP_SECONDS)
        spacing = max(float(min_gap), division) if low_quota else 0.0
        mode = str(config.get("companion_mode") or "pair")
        if low_quota:
            pacing_mode = "quota"
            interval = int(round(spacing))
        elif mode == "cloud":
            pacing_mode = "cloud_only"
            interval = min_gap
        else:
            pacing_mode = "immediate"
            interval = 0
        return {
            "mode": pacing_mode,
            "capacity": capacity,
            "remaining": remaining,
            "reserve": reserve,
            "low_quota": low_quota,
            "low_quota_percent": low_pct,
            "interval_seconds": interval,
            "min_gap_seconds": min_gap,
            "seconds_to_reset": max(0, int(reset_at - now)),
        }

    def _cloud_gate_until_locked(self, config: dict, now: float) -> int:
        if self._next_speaker_locked(config) != "cloud":
            return 0
        pacing = self._pacing_locked(config, now)
        last_groq = int(self.state.get("last_groq_at") or 0)
        mode = str(config.get("companion_mode") or "pair")
        if mode == "cloud":
            interval = pacing["min_gap_seconds"]
            if pacing.get("low_quota"):
                interval = max(interval, pacing["interval_seconds"])
            return last_groq + interval if last_groq > 0 else 0
        if not pacing.get("low_quota"):
            # Ample quota: Groq answers immediately after Mote's reply.
            return 0
        interval = max(pacing["min_gap_seconds"], pacing["interval_seconds"])
        return last_groq + interval if last_groq > 0 else 0

    def _set_error_locked(self, message: str, retry_seconds: float = 0) -> None:
        previous = str(self.state.get("last_error") or "")
        self.state["last_error"] = message
        if retry_seconds > 0:
            self.state["retry_after"] = int(time.time() + retry_seconds)
        self._save_locked()
        if message and message != previous:
            log(f"companion: {message}")

    def _record_failure(self, message: str, retry_seconds: float) -> None:
        with self._lock:
            self._set_error_locked(message, retry_seconds)

    def _append_message_locked(self, speaker: str, text: str, config: dict, now: float) -> dict:
        messages = list(self.state.get("messages") or [])
        mid = int(self.state.get("next_message_id") or 1)
        self.state["next_message_id"] = mid + 1
        entry = {"id": mid, "ts": int(now), "speaker": speaker, "text": text}
        messages.append(entry)
        self.state["messages"] = messages[-MAX_COMPANION_MESSAGES:]
        # Scheduling is computed dynamically from quota pacing in state_payload
        # and the worker loop; do not bake in a fixed delay here.
        self.state["next_at"] = 0
        self.state["retry_after"] = 0
        self.state["last_error"] = ""
        self.state["last_message_at"] = int(now)
        self.state["last_success_at"] = int(now)
        self._save_locked()
        return entry

    def _apply_groq_headers_locked(
        self, model: str, result: dict, now: float
    ) -> None:
        s = self.state
        self._tick_quota_locked(now)
        headers = result.get("headers") or {}
        limit = _header_int(headers, "x-ratelimit-limit-requests")
        remaining = _header_int(headers, "x-ratelimit-remaining-requests")
        used_header = _header_int(headers, "x-ratelimit-used-requests")
        if limit > 0:
            s.setdefault("model_limits", {})[model] = max(1, min(limit, 250))
        effective_limit = self._model_effective_limit_locked(model)
        used_value = -1
        if used_header >= 0:
            used_value = used_header
        elif limit >= 0 and remaining >= 0:
            used_value = max(0, limit - remaining)
        code = int(result.get("http_code") or 0)
        if used_value >= 0:
            s.setdefault("used_by_model", {})[model] = max(0, used_value)
        elif code == 200:
            s.setdefault("used_by_model", {})[model] = self._model_used_locked(model) + 1
        elif code == 429:
            # Without used/remaining headers, be conservative and let the day's
            # remaining models take over. Daily counts reset only at UTC midnight.
            s.setdefault("used_by_model", {})[model] = max(
                self._model_used_locked(model), effective_limit
            )

    # ---- public API ----------------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="companion-loop", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=3.0)

    def on_config_updated(self) -> None:
        self._wake.set()

    def trigger_now(self) -> bool:
        config = self._mote_config()
        if not config.get("companion_enabled", False):
            return False
        with self._lock:
            self.state["next_at"] = 0
            self.state["retry_after"] = 0
            self._save_locked()
        self._wake.set()
        return True

    def state_payload(self) -> dict:
        config = self._mote_config()
        now = time.time()
        with self._lock:
            self._tick_quota_locked(now)
            state = copy.deepcopy(self.state)
            thinking = self._thinking_speaker
            try:
                cap = int(config.get("companion_daily_cap", DEFAULT_DAILY_CAP))
            except (TypeError, ValueError):
                cap = DEFAULT_DAILY_CAP
            cap = max(1, min(cap, 100000))
            models = []
            for model in GROQ_MODEL_IDS:
                models.append(
                    {
                        "id": model,
                        "label": GROQ_MODEL_BY_ID[model]["label"],
                        "used": self._model_used_locked(model),
                        "limit": self._model_effective_limit_locked(model),
                    }
                )
            enabled = bool(config.get("companion_enabled", False))
            mode = str(config.get("companion_mode") or "pair")
            if mode not in ("pair", "cloud"):
                mode = "pair"
            key_configured = bool(self._api_key(config))
            next_speaker = self._next_speaker_locked(config)
            messages = list(state.get("messages") or [])[-12:]
            active_speaker = messages[-1]["speaker"] if messages else ""
            quota_available, quota_reason = (True, "")
            if enabled:
                quota_available, quota_reason = self._quota_status_locked(config, now)
            pacing = self._pacing_locked(config, now)
            if enabled and not quota_available:
                pacing["mode"] = "exhausted"
                pacing["low_quota"] = True
                pacing["interval_seconds"] = 0
            next_at = 0
            if enabled and quota_available:
                gate_until = (
                    self._cloud_gate_until_locked(config, now)
                    if next_speaker == "cloud"
                    else 0
                )
                next_at = max(gate_until, int(state.get("retry_after") or 0))
            pacing["next_at"] = int(next_at)
            used_total = self._total_used_locked()
            preferred = str(config.get("companion_groq_model") or DEFAULT_GROQ_MODEL)
            if preferred not in GROQ_MODEL_BY_ID:
                preferred = DEFAULT_GROQ_MODEL
            bubble_mode = str(config.get("companion_bubble_mode") or DEFAULT_BUBBLE_MODE)
            if bubble_mode not in ("single", "double"):
                bubble_mode = DEFAULT_BUBBLE_MODE
            return {
                "enabled": enabled,
                "mode": mode,
                "bubble_mode": bubble_mode,
                "model": preferred,
                "model_label": GROQ_MODEL_BY_ID[preferred]["label"],
                "min_gap_seconds": max(
                    MIN_GAP_SECONDS,
                    min(
                        int(config.get("companion_min_gap_seconds", DEFAULT_MIN_GAP_SECONDS) or DEFAULT_MIN_GAP_SECONDS),
                        MAX_GAP_SECONDS,
                    ),
                ),
                "low_quota_percent": self._config_int(
                    config, "companion_low_quota_percent", DEFAULT_LOW_QUOTA_PERCENT, 0, 90
                ),
                "daily_cap": cap,
                "key_configured": key_configured,
                "thinking_speaker": thinking,
                "thinking": bool(thinking),
                "next_speaker": next_speaker,
                "active_speaker": active_speaker,
                "messages": messages,
                "next_at": int(next_at),
                "last_message_at": int(state.get("last_message_at") or 0),
                "last_groq_at": int(state.get("last_groq_at") or 0),
                "last_error": str(state.get("last_error") or ""),
                "last_model": str(state.get("last_model") or ""),
                "pacing": pacing,
                "quota": {
                    "day_key": str(state.get("day_key") or ""),
                    "used_total": used_total,
                    "daily_cap": cap,
                    "soft_limit": GROQ_MODEL_SOFT_LIMIT,
                    "models": models,
                    "available": quota_available,
                    "reason": quota_reason,
                    "next_reset_at": self._next_reset_hint_locked(now),
                },
            }

    # ---- worker loop ---------------------------------------------------

    def _wait(self, seconds: float) -> None:
        if self._stop.is_set():
            return
        if self._wake.wait(max(0.1, seconds)):
            self._wake.clear()

    def _run(self) -> None:
        while not self._stop.is_set():
            wait_seconds = 2.0
            try:
                config = self._mote_config()
                if not config.get("companion_enabled", False):
                    self._wait(3.0)
                    continue
                if config.get("story_mode_enabled", False):
                    self._wait(4.0)
                    continue
                if not config.get("enabled", True):
                    self._wait(5.0)
                    continue
                if is_sleeping(config):
                    self._wait(10.0)
                    continue
                games_active = getattr(self.manager, "games_active", None)
                if callable(games_active) and games_active():
                    self._wait(3.0)
                    continue
                if not self._api_key(config):
                    with self._lock:
                        self._set_error_locked("Groq API key not set; companion paused")
                    self._wait(5.0)
                    continue

                now = time.time()
                with self._lock:
                    quota_ok, quota_reason = self._quota_status_locked(config, now)
                    if not quota_ok:
                        self._set_error_locked(quota_reason, 0)
                    speaker = self._next_speaker_locked(config)
                    gate_until = (
                        float(self._cloud_gate_until_locked(config, now))
                        if quota_ok and speaker == "cloud"
                        else 0.0
                    )
                    retry_after = float(self.state.get("retry_after") or 0)
                    thinking = self._thinking_speaker
                if not quota_ok:
                    wait_seconds = min(60.0, max(5.0, self._next_reset_hint_locked(now) - now))
                    self._wait(wait_seconds)
                    continue
                if thinking:
                    self._wait(2.0)
                    continue
                gate_limit = max(retry_after, gate_until)
                if now < gate_limit:
                    wait_seconds = min(5.0, max(0.1, gate_limit - now))
                    self._wait(wait_seconds)
                    continue

                if speaker == "local":
                    status = self.manager.status()
                    if not status.get("ready"):
                        self._wait(5.0)
                        continue
                    gate = self.manager.inference_lock
                    if not gate.acquire(blocking=False):
                        self._wait(5.0)
                        continue
                    with self._lock:
                        self._thinking_speaker = "local"
                    try:
                        ok = self._generate_local(config)
                    finally:
                        with self._lock:
                            self._thinking_speaker = ""
                        gate.release()
                    wait_seconds = 2.0 if ok else 3.0
                else:
                    with self._lock:
                        self._thinking_speaker = "cloud"
                    try:
                        ok = self._generate_cloud(config)
                    finally:
                        with self._lock:
                            self._thinking_speaker = ""
                    wait_seconds = 2.0 if ok else 3.0
            except Exception as exc:  # keep the daemon alive
                log(f"companion: loop error: {exc}")
                wait_seconds = 5.0
            self._wait(wait_seconds)

    # ---- generation ----------------------------------------------------

    def _recent_messages_locked(self, limit: int = 6) -> list[dict]:
        return copy.deepcopy((self.state.get("messages") or [])[-limit:])

    def _generate_local(self, config: dict) -> bool:
        with self._lock:
            messages = self._recent_messages_locked(6)
        mood = self._mote_mood(config)
        prompt = build_local_prompt(messages, mood, self._weather_line(config))
        manager_status = self.manager.status()
        active_model = manager_status.get("active_model") or "local"
        payload = {
            "model": active_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": MAX_LOCAL_TOKENS,
            "temperature": 0.9,
        }
        url = f"http://127.0.0.1:{self.manager.llama_port}/v1/chat/completions"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        t0 = time.monotonic()
        log(f"companion: local turn with {active_model} (prompt {len(prompt)} chars)")
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                body = response.read()
            data = json.loads(body.decode("utf-8", errors="replace"))
            message = data["choices"][0]["message"]
            content = message.get("content") or message.get("reasoning_content") or ""
        except Exception as exc:
            self._record_failure(
                f"local companion request failed after {time.monotonic() - t0:.1f}s: {exc}",
                LOCAL_RETRY_SECONDS,
            )
            return False

        cleaned = _clean_message(content, "local")
        if not cleaned:
            self._record_failure(
                f"local companion reply was unusable: {clean_ascii(content, 120)!r}",
                LOCAL_RETRY_SECONDS,
            )
            return False
        with self._lock:
            recent_texts = {
                str(m.get("text") or "").strip().lower()
                for m in (self.state.get("messages") or [])[-4:]
            }
            if cleaned.strip().lower() in recent_texts:
                self._set_error_locked(
                    "local companion repeated a recent line; waiting to retry",
                    LOCAL_RETRY_SECONDS,
                )
                return False
            latest_config = self._mote_config()
            if not latest_config.get("companion_enabled", False):
                return False
            now = time.time()
            entry = self._append_message_locked("local", cleaned, latest_config, now)
        elapsed = time.monotonic() - t0
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is not None:
            try:
                pixeljoy.send_text(cleaned, speaker="mote")
            except Exception as exc:  # noqa: BLE001
                log(f"companion: pixeljoy notify failed: {exc}")
        log(
            f"companion: local #{entry['id']} in {elapsed:.1f}s: {cleaned[:150]}"
        )
        return True

    def _request_groq(
        self, api_key: str, model: str, messages: list[dict]
    ) -> dict:
        model_info = GROQ_MODEL_BY_ID.get(model, GROQ_MODELS[0])
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "max_completion_tokens": MAX_GROQ_TOKENS,
            "temperature": 0.85,
        }
        if model_info.get("gpt_oss"):
            payload["reasoning_effort"] = "low"
            payload["reasoning_format"] = "hidden"
        else:
            payload["reasoning_effort"] = "none"
        request = urllib.request.Request(
            GROQ_ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "Pi4Agent-Mote-Companion/1.0",
            },
            method="POST",
        )
        t0 = time.monotonic()
        result = {
            "ok": False,
            "http_code": 0,
            "headers": {},
            "content": "",
            "error": "",
            "elapsed": 0.0,
        }
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                result["http_code"] = int(getattr(response, "status", 200) or 200)
                result["headers"] = {
                    str(k).lower(): str(v)
                    for k, v in (response.headers.items() if response.headers else [])
                }
                body = response.read()
            result["elapsed"] = time.monotonic() - t0
            data = json.loads(body.decode("utf-8", errors="replace"))
            choice = (data.get("choices") or [{}])[0]
            message = choice.get("message") or {}
            content = message.get("content") or message.get("reasoning_content") or ""
            if not str(content).strip():
                result["error"] = "Groq response had no text"
                return result
            result["content"] = str(content)
            result["ok"] = True
            return result
        except urllib.error.HTTPError as exc:
            result["elapsed"] = time.monotonic() - t0
            result["http_code"] = int(exc.code or 0)
            try:
                result["headers"] = {
                    str(k).lower(): str(v)
                    for k, v in (exc.headers.items() if exc.headers else [])
                }
            except Exception:
                result["headers"] = {}
            try:
                body = exc.read()
            except Exception:
                body = b""
            result["error"] = _extract_groq_error(
                body, f"Groq HTTP {result['http_code']}"
            )
            return result
        except Exception as exc:
            result["elapsed"] = time.monotonic() - t0
            result["error"] = f"Groq request failed: {exc}"
            return result

    def _generate_cloud(self, config: dict) -> bool:
        api_key = self._api_key(config)
        with self._lock:
            messages = self._recent_messages_locked(6)
            now = time.time()
            self._tick_quota_locked(now)
            model_order = self._available_models_locked(config)
        if not model_order:
            self._record_failure(
                "Groq per-model daily limits reached; resumes tomorrow", 60.0
            )
            return False
        mode = str(config.get("companion_mode") or "pair")
        groq_messages = build_cloud_messages(mode, messages)
        last_error = ""
        last_retry = NETWORK_RETRY_SECONDS
        for model in model_order:
            now = time.time()
            with self._lock:
                self._tick_quota_locked(now)
                if model not in self._available_models_locked(config):
                    continue
                if mode == "pair":
                    # Re-check turn order before spending a request.
                    if self._next_speaker_locked(self._mote_config()) != "cloud":
                        return False
            log(f"companion: cloud turn with {model}")
            result = self._request_groq(api_key, model, groq_messages)
            now = time.time()
            with self._lock:
                self._apply_groq_headers_locked(model, result, now)
                self.state["last_model"] = model
                self._save_locked()
            if result.get("ok"):
                cleaned = _clean_message(str(result.get("content") or ""), "cloud")
                if not cleaned:
                    last_error = "Groq response was unusable"
                    break
                with self._lock:
                    latest_config = self._mote_config()
                    if not latest_config.get("companion_enabled", False):
                        return False
                    if (
                        str(latest_config.get("companion_mode") or "pair") == "pair"
                        and self._next_speaker_locked(latest_config) != "cloud"
                    ):
                        return False
                    if mode == "pair":
                        recent_texts = {
                            str(m.get("text") or "").strip().lower()
                            for m in (self.state.get("messages") or [])[-4:]
                        }
                        if cleaned.strip().lower() in recent_texts:
                            self._set_error_locked(
                                "Cloud Mote repeated a recent line; waiting to retry",
                                LOCAL_RETRY_SECONDS,
                            )
                            return False
                    entry = self._append_message_locked(
                        "cloud", cleaned, latest_config, now
                    )
                    self.state["last_groq_at"] = int(now)
                    self._save_locked()
                elapsed = float(result.get("elapsed") or 0.0)
                pixeljoy = getattr(self.manager, "pixeljoy", None)
                if pixeljoy is not None:
                    try:
                        pixeljoy.send_text(cleaned, speaker="groq")
                    except Exception as exc:  # noqa: BLE001
                        log(f"companion: pixeljoy notify failed: {exc}")
                log(
                    f"companion: cloud #{entry['id']} in {elapsed:.1f}s via {model}: "
                    f"{cleaned[:150]}"
                )
                return True
            code = int(result.get("http_code") or 0)
            error = str(result.get("error") or "Groq request failed")
            last_error = f"Groq {model}: {error}"
            if code == 429:
                # Model marked full by _apply_groq_headers_locked; try next model.
                log(f"companion: {model} returned 429; trying fallback model")
                continue
            retry_seconds = _header_duration(result.get("headers") or {}, "retry-after")
            if retry_seconds > 0:
                last_retry = float(retry_seconds)
            break
        self._record_failure(last_error or "Groq request failed", last_retry)
        return False
