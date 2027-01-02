"""Story image generation via Meta's image API.

Mote's Story mode encounters strange creatures, objects, machines, and places.
This service occasionally turns one of those image-worthy story beats into a
vector-engraving reference sheet (or an alternate Salvador Dali style) using
Meta's image endpoint, enforces a configurable daily quota (1-25, default 5)
on a randomized daily schedule, and stores weekly gallery folders with JSON
sidecars for local WebUI download.
"""

from __future__ import annotations

import base64
import copy
import io
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

try:
    from mote import _atomic_write_json, _load_json, is_sleeping, log
except ImportError:  # imported as app.story_images
    from .mote import _atomic_write_json, _load_json, is_sleeping, log

META_IMAGE_ENDPOINT = "https://api.meta.ai/v1/images/generations"
DEFAULT_MODEL = "muse-image-2.0"
META_MODELS = ("muse-image-2.0", "muse-image-1.0")
STYLE_VECTOR_SHEET = "vector_sheet"
STYLE_SALVADOR_DALI = "salvador_dali"
STYLE_ALTERNATE = "alternate"
STYLE_ORDER = (STYLE_VECTOR_SHEET, STYLE_SALVADOR_DALI, STYLE_ALTERNATE)

# Copied exactly from DaliCam's prompt_presets.cpp (Vector Sheet / Salvador Dali).
STYLE_PROMPTS = {
    STYLE_VECTOR_SHEET: (
        "SYSTEM INSTRUCTIONS (DO NOT OVERRIDE):\n"
        "Role: A technical illustrator specializing in high-contrast, scalable, vector-style line art for mechanical etching and engraving.\n"
        "Output Constraints:\n\n"
        "Generate a single, unified flat image sheet containing a grid of exactly twelve (12) perfectly symmetrical, non-overlapping circular vignettes (4x3 or 3x4 layout).\n\n"
        "The grid must be positioned against a solid, clean, pure white background with ample negative space.\n\n"
        "Every design element must be rendered as clean, robust black ink line art.\n\n"
        "ABSOLUTE CONSTRAINTS: Zero color, zero grayscale, zero gradients, zero photorealism, zero 3D rendering. Line weight must be uniform, bold, and continuous to prevent blurring at 21mm scaling. All interior detail must be crisp and simplified for physical engraving."
    ),
    STYLE_SALVADOR_DALI: (
        "Apply a bold surrealist treatment with dreamlike symbolism, warped perspective, impossible spatial logic, elongated forms, melting details, painterly texture, and dramatic cinematic lighting. Keep the subject recognizable while pushing it into a strange, imaginative dream world."
    ),
}
STYLE_NAMES = {
    STYLE_VECTOR_SHEET: "Vector Sheet",
    STYLE_SALVADOR_DALI: "Salvador Dali",
    STYLE_ALTERNATE: "Alternate (Vector Sheet + Dali)",
}
MAX_IMAGES_PER_DAY = 25
DEFAULT_IMAGES_PER_DAY = 5
MIN_GENERATION_GAP_SECONDS = 45
MAX_RETRY_SECONDS = 300
MAX_ILLUSTRATED_EVENT_IDS = 200

DEFAULT_STATE = {
    "day_key": "",
    "sleep_key": "",
    "per_day": 0,
    "slots": [],
    "completed": 0,
    "failed_today": 0,
    "retry_at": 0,
    "last_error": "",
    "last_image": None,
    "illustrated_event_ids": [],
    "last_generated_ts": 0,
    "generated_total": 0,
}


def local_datetime(now: float | None = None) -> datetime:
    return datetime.fromtimestamp(now if now is not None else time.time()).astimezone()


def day_key(now: float | None = None) -> str:
    return local_datetime(now).strftime("%Y-%m-%d")


def day_bounds(now: float | None = None) -> tuple[float, float]:
    current = local_datetime(now)
    start = current.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start.timestamp(), end.timestamp()


def week_key(dt: datetime | None = None) -> str:
    current = dt or local_datetime()
    return current.strftime("%G-W%V")


def _safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class StoryImageService:
    def __init__(self, manager, state_dir: str | Path) -> None:
        self.manager = manager
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir = self.state_dir / "story_images"
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "story_images_state.json"
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._generating = False
        data = _load_json(self.state_path, copy.deepcopy(DEFAULT_STATE))
        self.state = self._sanitize_state(data)

    # ---- state helpers --------------------------------------------------

    def _sanitize_state(self, data) -> dict:
        state = copy.deepcopy(DEFAULT_STATE)
        if isinstance(data, dict):
            state.update(data)
        state["day_key"] = str(state.get("day_key") or "")
        state["sleep_key"] = str(state.get("sleep_key") or "")
        state["per_day"] = max(0, min(int(_safe_float(state.get("per_day"), 0)), MAX_IMAGES_PER_DAY))
        slots = []
        for value in state.get("slots") or []:
            num = _safe_float(value, -1.0)
            if num > 0:
                slots.append(num)
        state["slots"] = sorted(slots)
        state["completed"] = max(0, int(_safe_float(state.get("completed"), 0)))
        state["failed_today"] = max(0, int(_safe_float(state.get("failed_today"), 0)))
        state["retry_at"] = int(_safe_float(state.get("retry_at"), 0))
        state["last_error"] = str(state.get("last_error") or "")[:400]
        state["last_generated_ts"] = int(_safe_float(state.get("last_generated_ts"), 0))
        state["generated_total"] = max(0, int(_safe_float(state.get("generated_total"), 0)))
        ids = []
        for item in state.get("illustrated_event_ids") or []:
            try:
                value = str(int(item))
            except (TypeError, ValueError):
                continue
            if value not in ids:
                ids.append(value)
        state["illustrated_event_ids"] = ids[-MAX_ILLUSTRATED_EVENT_IDS:]
        last = state.get("last_image")
        state["last_image"] = copy.deepcopy(last) if isinstance(last, dict) else None
        return state

    def _save_locked(self) -> None:
        try:
            _atomic_write_json(self.state_path, self.state)
        except OSError as exc:
            log(f"story images: could not save state: {exc}")

    def _config(self) -> dict:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return {}
        try:
            with mote._lock:
                return dict(mote.config)
        except Exception:  # noqa: BLE001
            return dict(getattr(mote, "config", {}) or {})

    def _per_day(self, config: dict) -> int:
        try:
            value = int(config.get("story_images_per_day", DEFAULT_IMAGES_PER_DAY))
        except (TypeError, ValueError):
            value = DEFAULT_IMAGES_PER_DAY
        return max(1, min(value, MAX_IMAGES_PER_DAY))

    def _key(self, config: dict) -> str:
        return str(config.get("meta_api_key") or "").strip()

    def _model(self, config: dict) -> str:
        model = str(config.get("meta_image_model") or DEFAULT_MODEL).strip()
        if model not in META_MODELS:
            model = DEFAULT_MODEL
        return model

    def _choose_style(self, config: dict) -> str:
        style = str(config.get("story_images_style") or STYLE_VECTOR_SHEET).strip().lower()
        if style not in STYLE_ORDER:
            style = STYLE_VECTOR_SHEET
        if style == STYLE_ALTERNATE:
            return STYLE_SALVADOR_DALI if random.random() < 0.25 else STYLE_VECTOR_SHEET
        return style

    def _public_image(self, meta: dict | None) -> dict | None:
        if not isinstance(meta, dict):
            return None
        result = copy.deepcopy(meta)
        week = str(result.get("week") or "")
        filename = str(result.get("file") or result.get("filename") or "")
        if week and filename:
            result["file_url"] = (
                "/api/story/images/file/"
                + urllib.parse.quote(week)
                + "/"
                + urllib.parse.quote(filename)
            )
        return result

    @staticmethod
    def _sleep_minutes(config: dict, key: str, default: str) -> int | None:
        raw = str(config.get(key, default) or default).strip()
        match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", raw)
        if not match:
            return None
        return int(match.group(1)) * 60 + int(match.group(2))

    def _sleep_key(self, config: dict) -> str:
        if not config.get("sleep_enabled", False):
            return "off"
        return f"on:{config.get('sleep_start', '01:00')}:{config.get('sleep_end', '10:00')}"

    def _awake_intervals(self, config: dict, now: float) -> list[tuple[float, float]]:
        start_ts, end_ts = day_bounds(now)
        lo = max(now + 5.0, start_ts)
        hi = end_ts - 5.0
        if hi <= lo:
            return []
        intervals = [(lo, hi)]
        if config.get("sleep_enabled", False):
            start_min = self._sleep_minutes(config, "sleep_start", "01:00")
            end_min = self._sleep_minutes(config, "sleep_end", "10:00")
            if start_min is not None and end_min is not None and start_min != end_min:
                if start_min < end_min:
                    sleeps = [
                        (
                            start_ts + start_min * 60.0,
                            start_ts + end_min * 60.0,
                        )
                    ]
                else:
                    sleeps = [
                        (start_ts, start_ts + end_min * 60.0),
                        (start_ts + start_min * 60.0, end_ts),
                    ]
                for sleep_start, sleep_end in sleeps:
                    next_intervals = []
                    for a, b in intervals:
                        if sleep_end <= a or sleep_start >= b:
                            next_intervals.append((a, b))
                        else:
                            if a < sleep_start:
                                next_intervals.append((a, sleep_start))
                            if sleep_end < b:
                                next_intervals.append((sleep_end, b))
                    intervals = next_intervals
        return [(a, b) for a, b in intervals if b - a >= 1.0]

    def _prepare_locked(self, config: dict, now: float) -> None:
        per_day = self._per_day(config)
        today = day_key(now)
        state = self.state
        changed = False
        if state.get("day_key") != today:
            state["day_key"] = today
            state["completed"] = 0
            state["failed_today"] = 0
            state["retry_at"] = 0
            state["slots"] = []
            state["per_day"] = per_day
            state["sleep_key"] = ""
            changed = True
        completed = int(state.get("completed") or 0)
        remaining = max(0, per_day - completed)
        slots = list(state.get("slots") or [])
        sleep_key = self._sleep_key(config)
        if (
            int(state.get("per_day") or 0) != per_day
            or len(slots) != remaining
            or str(state.get("sleep_key") or "") != sleep_key
        ):
            intervals = self._awake_intervals(config, now)
            total_seconds = sum(b - a for a, b in intervals)
            if remaining <= 0 or not intervals or total_seconds <= 0:
                new_slots = []
            elif total_seconds < remaining * 10.0:
                step = max(0.5, total_seconds / max(1, remaining))
                new_slots = []
                offset = 0.0
                for a, b in intervals:
                    cursor = a
                    while len(new_slots) < remaining and cursor < b:
                        new_slots.append(cursor)
                        cursor += step
                    offset += b - a
            else:
                new_slots = []
                for _ in range(remaining):
                    pick = random.uniform(0.0, total_seconds)
                    cursor = 0.0
                    for a, b in intervals:
                        span = b - a
                        if pick <= cursor + span:
                            new_slots.append(a + (pick - cursor))
                            break
                        cursor += span
                    else:
                        new_slots.append(intervals[-1][1] - 1.0)
                new_slots.sort()
            state["slots"] = new_slots
            state["per_day"] = per_day
            state["sleep_key"] = sleep_key
            changed = True
        if changed:
            self._save_locked()

    def _is_image_worthy(self, event: dict, previous: dict | None) -> bool:
        if not isinstance(event, dict) or not str(event.get("story") or "").strip():
            return False
        if event.get("new_character") or event.get("new_object"):
            return True
        if event.get("chapter_transition") or event.get("place_changed"):
            return True
        if str(event.get("kind") or "") in ("encounter", "discovery", "portal", "mystery"):
            return True
        if isinstance(previous, dict):
            if (
                event.get("location") != previous.get("location")
                or event.get("chapter") != previous.get("chapter")
                or event.get("universe") != previous.get("universe")
            ):
                return True
        return False

    def _recent_story_events(self, limit: int = 120) -> list[dict]:
        story = getattr(self.manager, "story", None)
        events: list[dict] = []
        if story is not None:
            try:
                with story.events_path.open("r", encoding="utf-8", errors="replace") as fh:
                    for line in deque(fh, maxlen=limit):
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            event = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(event, dict) and str(event.get("story") or "").strip():
                            events.append(event)
            except OSError:
                pass
            if not events:
                try:
                    with story._lock:
                        events = [
                            copy.deepcopy(item)
                            for item in (story.state.get("recent_events") or [])
                            if isinstance(item, dict) and item.get("story")
                        ]
                except Exception:  # noqa: BLE001
                    events = []
        events.sort(key=lambda ev: (int(_safe_float(ev.get("ts"), 0)), int(_safe_float(ev.get("id"), 0))))
        return events

    def _pick_event_locked(self, now: float) -> dict | None:
        events = self._recent_story_events()
        if not events:
            return None
        illustrated = set(self.state.get("illustrated_event_ids") or [])
        candidates: list[tuple[dict, dict | None]] = []
        previous = None
        for event in events:
            if str(event.get("id")) not in illustrated:
                candidates.append((event, previous))
            previous = event
        if not candidates:
            candidates = [(events[-1], events[-2] if len(events) > 1 else None)]
        worthy = [
            (event, prev)
            for event, prev in candidates
            if self._is_image_worthy(event, prev)
        ]
        chosen = (worthy[-1] if worthy else candidates[-1])[0]
        return copy.deepcopy(chosen)

    def _build_subject_prompt(self, event: dict) -> tuple[str, str]:
        story = getattr(self.manager, "story", None)
        state: dict = {}
        if story is not None:
            try:
                with story._lock:
                    state = copy.deepcopy(story.state)
            except Exception:  # noqa: BLE001
                state = {}
        location = str(event.get("location") or "an impossible place")
        concept = str(event.get("concept_name") or event.get("quantum_condition") or "quantum strangeness")
        moment = str(event.get("story") or "").strip()
        if len(moment) > 360:
            cut = moment[:360]
            space = cut.rfind(" ")
            moment = cut[:space].rstrip(" ,;:-") + "."
        parts: list[str] = []
        label = ""
        new_character = str(event.get("new_character") or "").strip()
        new_object = str(event.get("new_object") or "").strip()
        if new_character:
            character = {}
            for item in state.get("characters") or []:
                if isinstance(item, dict) and str(item.get("name") or "") == new_character:
                    character = item
                    break
            kind = str(character.get("kind") or "creature").strip()
            note = str(character.get("note") or "").strip()
            status = str(character.get("status") or "").strip()
            detail = f"a strange {kind} named {new_character}"
            if note:
                detail += f", {note}"
            if status:
                detail += f" ({status})"
            parts.append(f"Subject: {detail}.")
            label = f"Creature: {new_character}"
        elif new_object:
            parts.append(f"Subject: a strange object or machine, {new_object}.")
            label = f"Object: {new_object}"
        elif event.get("place_changed") or event.get("chapter_transition"):
            parts.append(f"Subject: a strange place, {location}.")
            label = f"Place: {location}"
        else:
            parts.append(
                "Subject: the strange creature, machine, object, or place at the heart of this moment "
                f"in {location}."
            )
            label = f"Scene: {location}"
        if moment:
            parts.append(f"Story moment: {moment}")
        parts.append(f"Quantum theme: {concept}.")
        parts.append(
            "Show a cohesive collection of variations on this subject, with distinctive silhouettes "
            "and rich surface detail suited for a small engraved coin."
        )
        return " ".join(parts), label

    def _build_full_prompt(self, event: dict, style_key: str) -> tuple[str, str, str]:
        subject, label = self._build_subject_prompt(event)
        full = STYLE_PROMPTS[style_key] + "\n\n" + subject
        return full, subject, label

    def _extract_image_b64(self, payload) -> str:
        if not isinstance(payload, dict):
            return ""
        data = payload.get("data")
        if isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                for key in ("b64_json", "base64", "b64"):
                    if item.get(key):
                        return str(item[key])
        for key in ("b64_json", "base64", "image"):
            if payload.get(key):
                return str(payload[key])
        return ""

    def _call_meta(self, config: dict, prompt: str) -> bytes:
        key = self._key(config)
        if not key:
            raise RuntimeError("Meta API key is missing")
        model = self._model(config)
        payload = {
            "model": model,
            "prompt": prompt,
            "n": 1,
            "output_format": "jpeg",
            "response_format": "b64_json",
            "size": "1024x1024",
        }
        request = urllib.request.Request(
            META_IMAGE_ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read(1200).decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                detail = ""
            detail = detail.replace(key, "[redacted]")
            raise RuntimeError(
                f"Meta HTTP {exc.code}: {detail[:300] or exc.reason}"
            ) from exc
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(str(exc).replace(key, "[redacted]")) from exc
        try:
            data = json.loads(body.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise RuntimeError("Meta response was not valid JSON") from exc
        b64 = self._extract_image_b64(data)
        if not b64:
            raise RuntimeError("Meta response did not contain image data")
        try:
            image_bytes = base64.b64decode(b64)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("Meta image data was not valid base64") from exc
        if len(image_bytes) < 200:
            raise RuntimeError("Meta returned an empty image")
        return image_bytes

    def _save_image_file(self, image_bytes: bytes, event: dict, style_key: str, model: str, subject: str, full_prompt: str, label: str, now: float) -> dict:
        current = local_datetime(now)
        week = week_key(current)
        folder = self.images_dir / week
        folder.mkdir(parents=True, exist_ok=True)
        event_id = int(_safe_float(event.get("id"), 0))
        base = f"{current.strftime('%Y%m%d-%H%M%S')}-beat{event_id}-{style_key}"
        filename = base + ".jpg"
        counter = 2
        while (folder / filename).exists():
            filename = f"{base}-{counter}.jpg"
            counter += 1
        target = folder / filename
        temp = folder / (filename + ".tmp")
        temp.write_bytes(image_bytes)
        temp.replace(target)
        meta = {
            "id": f"{week}/{filename}",
            "ts": int(now),
            "week": week,
            "file": filename,
            "filename": filename,
            "event_id": event_id,
            "event_ts": int(_safe_float(event.get("ts"), 0)),
            "chapter": int(_safe_float(event.get("chapter"), 0)),
            "chapter_title": str(event.get("chapter_title") or ""),
            "location": str(event.get("location") or ""),
            "universe": str(event.get("universe") or ""),
            "concept": str(event.get("concept_name") or event.get("quantum_condition") or ""),
            "kind": str(event.get("kind") or ""),
            "style": style_key,
            "style_name": STYLE_NAMES.get(style_key, style_key),
            "model": model,
            "label": label,
            "subject": subject,
            "prompt": full_prompt,
            "story": str(event.get("story") or "")[:500],
        }
        sidecar = folder / (Path(filename).stem + ".json")
        _atomic_write_json(sidecar, meta)
        return meta

    def _record_failure_locked(self, message: str, now: float) -> None:
        state = self.state
        failures = int(state.get("failed_today") or 0) + 1
        state["failed_today"] = failures
        state["last_error"] = str(message or "image generation failed")[:400]
        delay = min(MAX_RETRY_SECONDS, 30 * (2 ** min(failures - 1, 4)))
        state["retry_at"] = int(now + delay)
        self._save_locked()

    def _generate_one(self, event: dict, config: dict, now: float | None = None) -> dict:
        style_key = self._choose_style(config)
        model = self._model(config)
        full_prompt, subject, label = self._build_full_prompt(event, style_key)
        t0 = time.monotonic()
        log(
            f"story images: requesting {STYLE_NAMES.get(style_key, style_key)} "
            f"({model}) for beat #{event.get('id')} [{event.get('kind')}] {label[:80]}"
        )
        image_bytes = self._call_meta(config, full_prompt)
        ts = now if now is not None else time.time()
        meta = self._save_image_file(
            image_bytes, event, style_key, model, subject, full_prompt, label, ts
        )
        with self._lock:
            state = self.state
            event_id_text = str(meta.get("event_id") or "")
            if event_id_text:
                ids = list(state.get("illustrated_event_ids") or [])
                if event_id_text not in ids:
                    ids.append(event_id_text)
                state["illustrated_event_ids"] = ids[-MAX_ILLUSTRATED_EVENT_IDS:]
            self._prepare_locked(config, ts)
            completed = int(state.get("completed") or 0) + 1
            per_day = self._per_day(config)
            state["completed"] = min(completed, per_day)
            slots = list(state.get("slots") or [])
            if slots:
                slots.pop(0)
            state["slots"] = slots
            state["failed_today"] = 0
            state["retry_at"] = 0
            state["last_error"] = ""
            state["last_image"] = meta
            state["last_generated_ts"] = int(ts)
            state["generated_total"] = int(state.get("generated_total") or 0) + 1
            self._save_locked()
        elapsed = time.monotonic() - t0
        log(
            f"story images: saved {meta['week']}/{meta['file']} "
            f"({STYLE_NAMES.get(style_key, style_key)}, {model}) in {elapsed:.1f}s"
        )
        return meta

    # ---- public actions -------------------------------------------------

    def generate_now(self) -> dict:
        config = self._config()
        if not config.get("story_images_enabled", False):
            return {"ok": False, "error": "Story images are off"}
        if not config.get("story_mode_enabled", False):
            return {"ok": False, "error": "Story mode is off"}
        if not self._key(config):
            return {"ok": False, "error": "Meta API key is missing"}
        if is_sleeping(config):
            return {"ok": False, "error": "Mote is sleeping"}
        now = time.time()
        with self._lock:
            self._prepare_locked(config, now)
            per_day = self._per_day(config)
            if int(self.state.get("completed") or 0) >= per_day:
                return {"ok": False, "error": "Daily image limit reached"}
            if self._generating:
                return {"ok": False, "error": "Image generation already running"}
            event = self._pick_event_locked(now)
            if event is None:
                return {"ok": False, "error": "No story beat available yet"}
            self._generating = True
        try:
            meta = self._generate_one(event, config, now)
            return {"ok": True, "image": self._public_image(meta)}
        except Exception as exc:  # noqa: BLE001
            message = str(exc).replace(self._key(config), "[redacted]")
            with self._lock:
                self._record_failure_locked(message, time.time())
            log(f"story images: Meta generation failed: {message[:240]}")
            return {"ok": False, "error": message[:300]}
        finally:
            with self._lock:
                self._generating = False

    # ---- gallery / files ------------------------------------------------

    def image_path(self, week: str, filename: str) -> Path | None:
        if not re.fullmatch(r"\d{4}-W\d{2}", str(week or "")):
            return None
        if not re.fullmatch(r"[A-Za-z0-9._-]+\.jpg", str(filename or "")):
            return None
        try:
            root = self.images_dir.resolve()
            target = (self.images_dir / week / filename).resolve()
            target.relative_to(root)
        except (ValueError, OSError):
            return None
        return target if target.is_file() else None

    def week_zip(self, week: str) -> tuple[str, bytes] | None:
        if not re.fullmatch(r"\d{4}-W\d{2}", str(week or "")):
            return None
        folder = self.images_dir / week
        if not folder.is_dir():
            return None
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(folder.iterdir()):
                if path.is_file() and path.suffix.lower() in (".jpg", ".json"):
                    archive.write(path, arcname=f"{week}/{path.name}")
        if not buffer.getvalue():
            return None
        return f"mote-story-images-{week}.zip", buffer.getvalue()

    def _read_week_images(self, week: str) -> list[dict]:
        folder = self.images_dir / week
        if not folder.is_dir():
            return []
        items: list[dict] = []
        for path in sorted(folder.glob("*.jpg")):
            sidecar = folder / (path.stem + ".json")
            meta: dict = {}
            if sidecar.is_file():
                try:
                    loaded = json.loads(sidecar.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        meta = loaded
                except (OSError, ValueError):
                    meta = {}
            meta.setdefault("week", week)
            meta.setdefault("file", path.name)
            meta.setdefault("filename", path.name)
            meta.setdefault("id", f"{week}/{path.name}")
            meta.setdefault("ts", int(path.stat().st_mtime))
            meta["size_bytes"] = path.stat().st_size
            items.append(self._public_image(meta) or meta)
        items.sort(key=lambda item: int(_safe_float(item.get("ts"), 0)), reverse=True)
        return items

    def gallery_payload(self) -> dict:
        weeks: list[dict] = []
        try:
            folders = sorted(
                [p for p in self.images_dir.iterdir() if p.is_dir() and re.fullmatch(r"\d{4}-W\d{2}", p.name)],
                key=lambda p: p.name,
                reverse=True,
            )
        except OSError:
            folders = []
        total = 0
        for folder in folders:
            images = self._read_week_images(folder.name)
            if not images:
                continue
            total += len(images)
            weeks.append(
                {
                    "week": folder.name,
                    "count": len(images),
                    "zip_url": f"/api/story/images/week/{urllib.parse.quote(folder.name)}.zip",
                    "images": images,
                }
            )
        return {
            "status": self.state_payload(),
            "weeks": weeks,
            "total_images": total,
        }

    def state_payload(self, now: float | None = None) -> dict:
        config = self._config()
        current = time.time() if now is None else now
        enabled = bool(config.get("story_images_enabled", False))
        key_configured = bool(self._key(config))
        story_enabled = bool(config.get("story_mode_enabled", False))
        per_day = self._per_day(config)
        with self._lock:
            if enabled and story_enabled and key_configured:
                self._prepare_locked(config, current)
            state = copy.deepcopy(self.state)
            generating = self._generating
        completed = int(state.get("completed") or 0)
        if state.get("day_key") != day_key(current):
            completed = 0
            slots: list[float] = []
        else:
            slots = list(state.get("slots") or [])
        style = str(config.get("story_images_style") or STYLE_VECTOR_SHEET).strip().lower()
        if style not in STYLE_ORDER:
            style = STYLE_VECTOR_SHEET
        try:
            popup_minutes = int(config.get("story_images_popup_minutes", 5))
        except (TypeError, ValueError):
            popup_minutes = 5
        popup_minutes = max(0, min(popup_minutes, 60))
        next_slot = int(slots[0]) if slots else 0
        return {
            "enabled": enabled,
            "configured": key_configured,
            "story_enabled": story_enabled,
            "model": self._model(config),
            "style": style,
            "style_name": STYLE_NAMES.get(style, style),
            "per_day": per_day,
            "completed_today": completed,
            "remaining_today": max(0, per_day - completed),
            "next_slot_at": next_slot,
            "slots": [int(value) for value in slots],
            "retry_at": int(state.get("retry_at") or 0),
            "generating": generating,
            "last_error": str(state.get("last_error") or ""),
            "last_image": self._public_image(state.get("last_image")),
            "popup_minutes": popup_minutes,
            "gallery_url": "/gallery",
        }

    # ---- background loop ------------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._wake.clear()
        self._thread = threading.Thread(
            target=self._run, name="story-images", daemon=True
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
                if not config.get("story_images_enabled", False):
                    wait_seconds = 5.0
                elif not config.get("story_mode_enabled", False):
                    wait_seconds = 5.0
                elif not self._key(config):
                    wait_seconds = 5.0
                elif is_sleeping(config):
                    wait_seconds = 10.0
                else:
                    now = time.time()
                    due_event = None
                    with self._lock:
                        if self._generating:
                            wait_seconds = 2.0
                        else:
                            self._prepare_locked(config, now)
                            state = self.state
                            retry_at = int(state.get("retry_at") or 0)
                            if retry_at > now:
                                wait_seconds = min(10.0, max(1.0, retry_at - now))
                            else:
                                slots = list(state.get("slots") or [])
                                if not slots:
                                    wait_seconds = 60.0
                                elif now < float(slots[0]):
                                    wait_seconds = min(10.0, max(1.0, float(slots[0]) - now))
                                else:
                                    last_ts = int(state.get("last_generated_ts") or 0)
                                    if last_ts and now < last_ts + MIN_GENERATION_GAP_SECONDS:
                                        wait_seconds = max(
                                            1.0,
                                            last_ts + MIN_GENERATION_GAP_SECONDS - now,
                                        )
                                    else:
                                        event = self._pick_event_locked(now)
                                        if event is not None:
                                            due_event = event
                                            self._generating = True
                                        else:
                                            wait_seconds = 15.0
                    if due_event is not None:
                        try:
                            self._generate_one(due_event, config, now)
                        except Exception as exc:  # noqa: BLE001
                            message = str(exc).replace(self._key(config), "[redacted]")
                            with self._lock:
                                self._record_failure_locked(message, time.time())
                            log(f"story images: Meta generation failed: {message[:240]}")
                        finally:
                            with self._lock:
                                self._generating = False
                        wait_seconds = 2.0
            except Exception as exc:  # noqa: BLE001
                log(f"story images: loop error: {exc}")
                wait_seconds = 5.0
            if self._stop.is_set():
                break
            self._wake.wait(max(0.2, wait_seconds))
            self._wake.clear()
