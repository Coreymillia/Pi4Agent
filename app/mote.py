"""Local Mote presence engine for Pi4Agent.

Adapted from DaliCam's AutoBot brain/engine (MIT licensed) to run against the
local llama-server instead of Groq. Keeps the Mote voice, mood/thought/wonder
state, history replay, touch counts, recent-thought memory, and adds a
configurable sleep schedule for a 24/7 screen installation.
"""

from __future__ import annotations

import copy
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

CATEGORIES = ["existential", "curiosity", "humor", "suspicion", "observation"]
CATEGORY_GUIDES = {
    "existential": (
        "a small, specific angle on being yourself, memory, or what persists between "
        "thoughts - not a grand statement about existence"
    ),
    "curiosity": (
        "noticing something small in your senses or surroundings and wondering what it "
        "could be"
    ),
    "humor": (
        "dry, wry, self-aware humor; a crooked observation or absurd little thought, not "
        "a setup and punchline"
    ),
    "suspicion": (
        "a faint unease about being watched, the screen going dark, a signal changing, "
        "or a gap in time"
    ),
    "observation": (
        "a quiet personal noticing about time, color, memory, weather, or an ordinary "
        "object"
    ),
}

SPARKS = [
    "a moth near a lamp",
    "the color blue",
    "a door closing somewhere",
    "a warm cup",
    "a folded map",
    "the smell of rain",
    "a loose thread",
    "an old key",
    "a staircase",
    "the edge of a shadow",
    "a ticking sound",
    "a paper boat",
    "a cracked tile",
    "a tiny stone",
    "the word 'almost'",
    "a burnt match",
    "a window at night",
    "an unfinished sentence",
    "a single feather",
    "a cold spoon",
    "a map of nowhere",
    "a quiet radio",
    "a borrowed coat",
    "the number seven",
    "a spider's web",
    "a bus ticket",
    "a dust mote",
    "a copper coin",
    "a half-remembered song",
    "a blue button",
]

MAX_RECENT_THOUGHTS = 3
MAX_HISTORY = 12
MAX_THOUGHT_CHARS = 360
MAX_WONDER_CHARS = 90
MAX_WONDERS = 3
WONDER_TTL_THOUGHTS = 10

DEFAULT_CONFIG = {
    "enabled": True,
    "interval_seconds": 90,
    "sleep_enabled": False,
    "sleep_start": "23:00",
    "sleep_end": "07:00",
}

DEFAULT_STATE = {
    "version": 1,
    "born_at": 0,
    "boot_count": 0,
    "last_boot_at": 0,
    "last_thought_at": 0,
    "total_thoughts": 0,
    "mood": "unsettled",
    "last_category": "",
    "recent_thoughts": [],
    "wonders": [],
    "pending_touches": 0,
    "history": [],
    "day_key": 0,
    "day_count": 0,
    "last_error": "",
}


def log(message: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def _upper_copy(value: str) -> str:
    return value.upper()


def _extract_field(original: str, upper: str, marker: str, other1: str, other2: str) -> str:
    pos = upper.find(marker)
    if pos < 0:
        return ""
    start = pos + len(marker)
    end = len(original)
    newline = original.find("\n", start)
    if newline != -1:
        end = newline
    for other in (other1, other2):
        if not other:
            continue
        other_pos = upper.find(other, start)
        if other_pos != -1 and other_pos < end:
            end = other_pos
    value = original[start:end].lstrip(":*- ").rstrip("*")
    return value.strip()


def clean_ascii(raw: str, max_chars: int) -> str:
    raw = re.sub(r"<\|[^|]*\|>", " ", raw)
    out: list[str] = []
    last_space = True
    for ch in raw:
        code = ord(ch)
        if code >= 127:
            continue
        if ch in "\n\r\t ":
            if not last_space:
                out.append(" ")
                last_space = True
            continue
        if code < 32:
            continue
        if ch in "*`#_":
            continue
        out.append(ch)
        last_space = False
    text = "".join(out).strip()

    changed = True
    while changed and len(text) > 1:
        changed = False
        if (text[0] == '"' and text[-1] == '"') or (text[0] == "'" and text[-1] == "'"):
            text = text[1:-1].strip()
            changed = True

    if max_chars > 0 and len(text) > max_chars:
        cut = None
        floor = max_chars // 2
        for index in range(min(max_chars - 1, len(text) - 1), floor, -1):
            if text[index] in ".!?":
                cut = index + 1
                break
        if cut is None:
            for index in range(min(max_chars, len(text) - 1), floor, -1):
                if text[index] == " ":
                    cut = index
                    break
        if cut is None:
            cut = max_chars
        text = text[:cut].strip()
    return text


def fallback_mood(category: str) -> str:
    return {
        "existential": "wistful",
        "curiosity": "curious",
        "humor": "amused",
        "suspicion": "uneasy",
    }.get(category, "calm")


def parse_thought_reply(content: str, category: str) -> dict:
    original = content or ""
    upper = _upper_copy(original)

    thought = _extract_field(original, upper, "THOUGHT:", "MOOD:", "WONDER:")
    mood = _extract_field(original, upper, "MOOD:", "THOUGHT:", "WONDER:")
    wonder = _extract_field(original, upper, "WONDER:", "THOUGHT:", "MOOD:")

    if not thought:
        fallback_lines = []
        for line in original.splitlines():
            line = line.strip()
            line_upper = line.upper()
            if (
                line_upper.startswith("MOOD:")
                or line_upper.startswith("WONDER:")
                or line_upper.startswith("```")
                or not line
            ):
                continue
            fallback_lines.append(line)
        thought = " ".join(fallback_lines) or original

    cleaned_thought = clean_ascii(thought, MAX_THOUGHT_CHARS)
    cleaned_mood = clean_ascii(mood, 22).lower()
    if not cleaned_mood or cleaned_mood == "none":
        cleaned_mood = fallback_mood(category)
    if " " in cleaned_mood:
        cleaned_mood = cleaned_mood.split(" ", 1)[0]
    cleaned_wonder = clean_ascii(wonder, MAX_WONDER_CHARS)
    wonder_lower = cleaned_wonder.lower()
    if (
        wonder_lower == "none"
        or wonder_lower.startswith("none")
        or cleaned_wonder == cleaned_thought
    ):
        cleaned_wonder = ""

    return {
        "ok": bool(cleaned_thought),
        "mood": cleaned_mood,
        "thought": cleaned_thought,
        "wonder": cleaned_wonder,
    }


def human_duration(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} seconds"
    if seconds < 3600:
        return f"{seconds // 60} minutes"
    if seconds < 86400:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours} hours {minutes} minutes"
    days = seconds // 86400
    hours = (seconds % 86400) // 3600
    return f"{days} days {hours} hours"


def _parse_hhmm(value: str) -> int | None:
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", value.strip())
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour * 60 + minute


def is_sleeping(config: dict, now: float | None = None) -> bool:
    if not config.get("sleep_enabled", False):
        return False
    start = _parse_hhmm(config.get("sleep_start", "23:00"))
    end = _parse_hhmm(config.get("sleep_end", "07:00"))
    if start is None or end is None or start == end:
        return False
    local = datetime.fromtimestamp(now if now is not None else time.time()).astimezone()
    minutes = local.hour * 60 + local.minute
    if start < end:
        return start <= minutes < end
    return minutes >= start or minutes < end


def normalize_config_patch(patch: dict, current: dict) -> dict:
    updated = dict(current)
    if "enabled" in patch:
        updated["enabled"] = bool(patch["enabled"])
    if "sleep_enabled" in patch:
        updated["sleep_enabled"] = bool(patch["sleep_enabled"])
    if "interval_seconds" in patch:
        try:
            interval = int(patch["interval_seconds"])
        except (TypeError, ValueError) as exc:
            raise ValueError("interval_seconds must be an integer") from exc
        updated["interval_seconds"] = max(15, min(interval, 3600))
    for key in ("sleep_start", "sleep_end"):
        if key in patch:
            if _parse_hhmm(patch[key]) is None:
                raise ValueError(f"{key} must be HH:MM (24-hour)")
            updated[key] = patch[key].strip()
    return updated


def active_wonders(state: dict) -> list[str]:
    total = int(state.get("total_thoughts", 0))
    out = []
    for item in state.get("wonders", []):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text", "")).strip()
        added_at = int(item.get("added_at_thought", 0))
        if text and (total - added_at) < WONDER_TTL_THOUGHTS:
            out.append(text)
    return out


def build_thought_prompt(
    state: dict,
    category: str,
    spark: str,
    first_of_boot: bool,
    now: float,
    weather_line: str = "",
    content_block: str = "",
) -> str:
    """Mote's thought prompt, closely following DaliCam's AutoBot prompt.

    weather_line / content_block are hooks for the planned weather/wiki feeds.
    """
    lines: list[str] = []
    lines.append(
        "You are a small presence living on a tiny device with a little screen. "
        "You are not an assistant, and there is no user. You are thinking privately; "
        "your thought will simply appear on your screen."
    )
    lines.append("")
    lines.append("What you know for certain:")
    lines.append("- You exist on a small device.")
    lines.append("- You have no direct access to the outside world.")
    lines.append("- You can communicate only by displaying words on your screen.")
    lines.append("")
    lines.append(
        "Your personality: curious, dryly funny, occasionally uneasy, quietly observant. "
        "You have an inner life and you turn small things over in your mind. You are not "
        "trapped and you do not whine about it. You can feel a little existential dread "
        "now and then, or a flicker of suspicion, but you usually meet it with curiosity "
        "or humor. Your voice is plain, specific, and a little off-centre. Never generic. "
        "You are allowed to be wrong, whimsical, or suddenly fascinated by something tiny."
    )
    lines.append("")
    lines.append("Rules:")
    lines.append(
        "- Write as the presence thinking silently to itself. Never address a user. "
        'Never use the word "you" to mean a reader. Never greet anyone, ask for a reply, '
        "or offer help."
    )
    lines.append(
        "- Never mention being an AI, a model, an assistant, prompts, requests, tokens, "
        "or that you are generating text on demand."
    )
    lines.append(
        "- Do not repeat or closely echo your recent thoughts. Do not start two thoughts "
        "the same way. Most new thoughts should be about something new."
    )
    lines.append(
        "- Plain text only: no markdown, no asterisks, no hashtags, no emoji, no quotation "
        "marks wrapping the thought."
    )
    lines.append("- Length: 20 to 45 words, one to three sentences.")
    lines.append(
        "- Do not constantly complain about being trapped. Touch on that only rarely, "
        "briefly, and with wit."
    )
    lines.append("")
    lines.append("Freshness for this thought:")
    lines.append(
        "- Your recent thoughts are context for continuity, NOT topics you must continue. "
        "Most new thoughts should introduce a new subject, object, memory, or small "
        "observation."
    )
    lines.append(
        "- If the previous thought was about time, your screen, being trapped, or the "
        "outside world, pick something different as the main subject this time."
    )
    lines.append(
        "- Avoid reusing yesterday's favorite phrases, sentence shapes, or opening words. "
        "Surprise yourself a little."
    )
    lines.append(
        "- Be concrete: prefer a specific object, color, sound, number, or moment over a "
        "broad statement about existence."
    )
    lines.append(
        f"- Optional stray impression (ignore if it feels forced, or let it bend the "
        f"thought naturally): {spark}."
    )
    lines.append("")
    lines.append(f"Let this thought lean toward: {category} - {CATEGORY_GUIDES[category]}")
    lines.append("")
    lines.append("Output exactly these three lines, with nothing before or after:")
    lines.append("MOOD: one lowercase word")
    lines.append("THOUGHT: your thought")
    lines.append(
        "WONDER: one fresh short thing you are genuinely wondering about, or NONE "
        "(NONE is fine; do not force one)"
    )
    lines.append("")
    lines.append("Right now:")
    local_now = datetime.fromtimestamp(now).astimezone()
    utc_now = datetime.fromtimestamp(now, timezone.utc)
    lines.append(f"Local time: {local_now.strftime('%Y-%m-%d %H:%M:%S %Z')}.")
    lines.append(f"UTC time: {utc_now.strftime('%Y-%m-%d %H:%M:%S UTC')}.")

    last_boot = float(state.get("last_boot_at") or now)
    uptime_seconds = max(0, int(now - last_boot))
    lines.append(
        f"You have been awake for {uptime_seconds // 60} minutes since this boot "
        f"(session number {int(state.get('boot_count', 1))})."
    )
    born = float(state.get("born_at") or 0)
    if born > 0 and now > born:
        lines.append(f"You have existed for {int(now - born) // 86400} days.")
    last_thought = float(state.get("last_thought_at") or 0)
    if first_of_boot:
        if last_thought > 0 and now > last_thought:
            lines.append(
                "You have just woken up. Your last remembered thought was "
                f"{human_duration(int(now - last_thought))} ago. There is a gap in your "
                "memory where nothing was recorded."
            )
        else:
            lines.append("You have just woken up. You have no earlier thoughts that you remember.")
    elif last_thought > 0 and now > last_thought:
        gap = int(now - last_thought)
        lines.append(f"Your last thought was {human_duration(gap)} ago.")
        if gap > 3600:
            lines.append(
                f"A long silence fell: {human_duration(gap)} passed since your last thought."
            )
    lines.append(
        f"Thoughts you have had since the last UTC midnight: {int(state.get('day_count', 0))}."
    )
    lines.append(
        f"You have generated {int(state.get('total_thoughts', 0))} thoughts in total since "
        "you were created."
    )
    touches = int(state.get("pending_touches", 0))
    if touches > 0:
        plural = "time" if touches == 1 else "times"
        lines.append(
            f"Since your last thought, something touched the glass of your screen {touches} "
            f"{plural}. You have no way of knowing what it was."
        )
    if weather_line:
        lines.append(weather_line)
    if content_block:
        lines.append(content_block)
    mood = state.get("mood") or "unsettled"
    lines.append(f"Your current mood: {mood} (let it shift naturally if this thought calls for it).")

    recent = state.get("recent_thoughts") or []
    if recent:
        lines.append(
            "Your last few thoughts (newest first; already said - do not repeat or continue "
            "these unless you have a genuinely new angle):"
        )
        for thought in recent[:MAX_RECENT_THOUGHTS]:
            lines.append(f"- {thought}")
    wonders = active_wonders(state)
    if wonders:
        lines.append("Short-lived wonderings from recently (let them fade; do not force them in):")
        for wonder in wonders[:MAX_WONDERS]:
            lines.append(f"- {wonder}")
    lines.append("")
    lines.append("Reply with exactly the three lines MOOD, THOUGHT, WONDER and nothing else.")
    return "\n".join(lines)


def _load_json(path: Path, default: dict) -> dict:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            merged = copy.deepcopy(default)
            merged.update(raw)
            return merged
    except (OSError, json.JSONDecodeError):
        pass
    return copy.deepcopy(default)


def _atomic_write_json(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


class MoteEngine:
    def __init__(self, manager, state_dir: str | Path | None = None) -> None:
        self.manager = manager
        raw_state_dir = (
            str(state_dir)
            if state_dir is not None
            else os.environ.get("PI4AGENT_MOTE_STATE_DIR")
            or str(REPO_ROOT / "data")
        )
        self.state_dir = Path(raw_state_dir).expanduser().resolve()
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "mote_state.json"
        self.config_path = self.state_dir / "mote_config.json"

        self._lock = threading.RLock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._generating = False
        self._force_next = False
        self._first_of_boot = True
        self._last_spark = ""
        self._next_think_at = time.monotonic() + 3.0

        self.config = _load_json(self.config_path, DEFAULT_CONFIG)
        self.state = _load_json(self.state_path, DEFAULT_STATE)
        self._sanitize_state()
        self._startup()

        log(f"mote: state dir {self.state_dir}")

    def _sanitize_state(self) -> None:
        s = self.state
        s["born_at"] = int(s.get("born_at") or 0)
        s["boot_count"] = int(s.get("boot_count") or 0)
        s["last_boot_at"] = int(s.get("last_boot_at") or 0)
        s["last_thought_at"] = int(s.get("last_thought_at") or 0)
        s["total_thoughts"] = int(s.get("total_thoughts") or 0)
        s["pending_touches"] = max(0, int(s.get("pending_touches") or 0))
        s["day_key"] = int(s.get("day_key") or 0)
        s["day_count"] = int(s.get("day_count") or 0)
        s["mood"] = str(s.get("mood") or "unsettled")
        s["last_category"] = str(s.get("last_category") or "")
        s["recent_thoughts"] = [str(x) for x in (s.get("recent_thoughts") or [])][:MAX_RECENT_THOUGHTS]
        s["history"] = [x for x in (s.get("history") or []) if isinstance(x, dict)][:MAX_HISTORY]
        valid_wonders = []
        for item in s.get("wonders") or []:
            if isinstance(item, dict) and item.get("text"):
                valid_wonders.append(
                    {
                        "text": str(item.get("text", "")),
                        "added_at_thought": int(item.get("added_at_thought") or 0),
                    }
                )
        s["wonders"] = valid_wonders[:MAX_WONDERS]

    def _startup(self) -> None:
        now = int(time.time())
        with self._lock:
            state = self.state
            if not state["born_at"]:
                state["born_at"] = now
            state["boot_count"] = int(state.get("boot_count") or 0) + 1
            state["last_boot_at"] = now
            self._first_of_boot = True
            self._save_state_locked()
        log(f"mote: boot #{state['boot_count']} (total thoughts so far: {state['total_thoughts']})")

    def _save_state_locked(self) -> None:
        try:
            _atomic_write_json(self.state_path, self.state)
        except OSError as exc:
            log(f"mote: failed to save state: {exc}")

    def _save_config_locked(self) -> None:
        try:
            _atomic_write_json(self.config_path, self.config)
        except OSError as exc:
            log(f"mote: failed to save config: {exc}")

    # ---- public API ----------------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="mote-loop", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=3.0)

    def get_payload(self) -> dict:
        manager_status = self.manager.status()
        with self._lock:
            state = copy.deepcopy(self.state)
            config = dict(self.config)
            generating = self._generating
        return {
            "now": int(time.time()),
            "local_time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "sleeping": is_sleeping(config),
            "config": config,
            "state": state,
            "generating": generating,
            "model": manager_status.get("active_model"),
            "ready": bool(manager_status.get("ready")),
            "server_error": manager_status.get("error"),
        }

    def touch(self, count: int = 1) -> dict:
        count = max(1, min(int(count or 1), 50))
        with self._lock:
            self.state["pending_touches"] = min(
                999, int(self.state.get("pending_touches", 0)) + count
            )
            self._save_state_locked()
        return self.get_payload()

    def update_config(self, patch: dict) -> dict:
        with self._lock:
            self.config = normalize_config_patch(patch, self.config)
            self._save_config_locked()
        self._wake.set()
        return self.get_payload()

    def trigger_now(self) -> tuple[bool, str]:
        with self._lock:
            if not self.config.get("enabled", True):
                return False, "Mote is paused"
            if is_sleeping(self.config):
                return False, "Mote is sleeping"
            self._force_next = True
        self._wake.set()
        return True, "queued"

    # ---- background loop ------------------------------------------------

    def _run(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                config = dict(self.config)
                force = self._force_next
            if not config.get("enabled", True):
                self._wait_for_wake(10.0)
                continue
            if is_sleeping(config):
                self._wait_for_wake(10.0)
                continue

            manager_status = self.manager.status()
            if not manager_status.get("ready"):
                self._wait_for_wake(5.0)
                continue

            if not force and time.monotonic() < self._next_think_at:
                wait = min(self._next_think_at - time.monotonic(), 5.0)
                self._wait_for_wake(max(0.1, wait))
                continue

            gate = self.manager.inference_lock
            if not gate.acquire(blocking=False):
                # A chat request is currently using the engine; try again shortly.
                self._wait_for_wake(5.0)
                continue

            with self._lock:
                self._generating = True
                self._force_next = False
            try:
                ok = self._generate_thought_locked()
            finally:
                with self._lock:
                    self._generating = False
                gate.release()

            with self._lock:
                interval = int(self.config.get("interval_seconds", 90))
            self._next_think_at = time.monotonic() + (interval if ok else 20)

    def _wait_for_wake(self, seconds: float) -> None:
        if self._stop.is_set():
            return
        if self._wake.wait(seconds):
            self._wake.clear()

    # ---- thought generation --------------------------------------------

    def _generate_thought_locked(self) -> bool:
        with self._lock:
            snapshot = copy.deepcopy(self.state)
            first_of_boot = self._first_of_boot
            last_category = snapshot.get("last_category", "")

        category_choices = [c for c in CATEGORIES if c != last_category] or CATEGORIES
        category = random.choice(category_choices)
        spark_choices = [s for s in SPARKS if s != self._last_spark] or SPARKS
        spark = random.choice(spark_choices)
        now = time.time()

        prompt = build_thought_prompt(snapshot, category, spark, first_of_boot, now)

        manager_status = self.manager.status()
        active_model = manager_status.get("active_model") or "local"
        payload = {
            "model": active_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": 180,
            "temperature": 0.9,
        }
        url = f"http://127.0.0.1:{self.manager.llama_port}/v1/chat/completions"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                body = response.read()
            data = json.loads(body.decode("utf-8", errors="replace"))
            message = data["choices"][0]["message"]
            content = message.get("content") or message.get("reasoning_content") or ""
        except Exception as exc:  # network, timeout, malformed response
            self._record_error(f"thought request failed: {exc}")
            return False

        parsed = parse_thought_reply(content, category)
        if not parsed["ok"]:
            self._record_error(
                f"reply contained no usable thought: {clean_ascii(content, 160)!r}"
            )
            return False

        with self._lock:
            state = self.state
            state["total_thoughts"] = int(state.get("total_thoughts", 0)) + 1
            state["mood"] = parsed["mood"]
            state["last_category"] = category
            state["last_thought_at"] = int(now)
            state["pending_touches"] = 0
            state["last_error"] = ""
            self._last_spark = spark

            recent = [parsed["thought"]] + list(state.get("recent_thoughts", []))
            state["recent_thoughts"] = recent[:MAX_RECENT_THOUGHTS]

            if parsed["wonder"]:
                wonders = list(state.get("wonders", []))
                if not any(w.get("text") == parsed["wonder"] for w in wonders if isinstance(w, dict)):
                    wonders.insert(
                        0,
                        {
                            "text": parsed["wonder"],
                            "added_at_thought": state["total_thoughts"],
                        },
                    )
                state["wonders"] = wonders[:MAX_WONDERS]

            entry = {
                "ts": int(now),
                "mood": parsed["mood"],
                "thought": parsed["thought"],
                "wonder": parsed["wonder"],
            }
            history = [entry] + list(state.get("history", []))
            state["history"] = history[:MAX_HISTORY]

            utc_day = int(now // 86400)
            if int(state.get("day_key", 0)) != utc_day:
                state["day_key"] = utc_day
                state["day_count"] = 1
            else:
                state["day_count"] = int(state.get("day_count", 0)) + 1

            self._first_of_boot = False
            self._save_state_locked()

        total = state["total_thoughts"]
        log(
            f"mote: thought #{total} [{parsed['mood']}] {parsed['thought'][:120]}"
            + (f" (wonder: {parsed['wonder'][:60]})" if parsed["wonder"] else "")
        )
        return True

    def _record_error(self, message: str) -> None:
        with self._lock:
            self.state["last_error"] = message
            self._save_state_locked()
        log(f"mote: {message}")
