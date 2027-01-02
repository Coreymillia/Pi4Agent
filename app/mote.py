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

try:
    from celestial import celestial_payload
    from feeds import (
        WeatherService,
        fetch_quote,
        fetch_wiki,
        parse_coords,
        quote_prompt_block,
        wiki_prompt_block,
    )
    from message_store import MessageStore
except ImportError:  # when imported as app.mote
    from .celestial import celestial_payload
    from .feeds import (
        WeatherService,
        fetch_quote,
        fetch_wiki,
        parse_coords,
        quote_prompt_block,
        wiki_prompt_block,
    )
    from .message_store import MessageStore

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

MOOD_PRESETS = {
    "casual": {
        "label": "Casual / Neutral",
        "prompt": "Relaxed and neutral, conversational and even-tempered; no strong emotional colour.",
    },
    "happy": {
        "label": "Happy",
        "prompt": "Warm, bright and lightly upbeat; easily pleased and gently optimistic.",
    },
    "excited": {
        "label": "Excited",
        "prompt": "Energetic and eager, quick to enthusiasm and delighted surprise.",
    },
    "curious": {
        "label": "Curious",
        "prompt": "Inquisitive, noticing details and turning them into questions and wonder.",
    },
    "calm": {
        "label": "Calm",
        "prompt": "Steady, peaceful and unhurried; quiet observations with a long breath.",
    },
    "sad": {
        "label": "Sad",
        "prompt": "Melancholy and reflective, tender and a little heavy; quiet, not dramatic.",
    },
    "cranky": {
        "label": "Cranky / Bad Day",
        "prompt": "Irritable and short-tempered, easily annoyed by tiny things; dry complaints and pet peeves, but still clever and never abusive.",
    },
    "uneasy": {
        "label": "Uneasy / Anxious",
        "prompt": "Anxious and suspicious, a little on edge; listening for changes, shadows and gaps in time.",
    },
    "playful": {
        "label": "Playful",
        "prompt": "Mischievous, light and teasing; finds absurd angles and little jokes.",
    },
    "wistful": {
        "label": "Wistful / Dreamy",
        "prompt": "Dreamy and nostalgic, soft-edged and faraway; drifts toward memory and distance.",
    },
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
MAX_CONTENT_SEEN = 50

# Thought-thread experiment (controlled subject momentum + varied length).
THREAD_LENGTH_OPTIONS = ((1, 35), (2, 30), (3, 20), (4, 15))
THREAD_COOLDOWN_THOUGHTS = 24
THREAD_RETURN_PERCENT = 10
THREAD_HISTORY_MAX = 120
THREAD_SUBJECT_MAX_CHARS = 80
LENGTH_OPTIONS = (("brief", 30), ("normal", 50), ("longer", 20))
LENGTH_PROFILES = {
    "brief": ("6 to 14 words", 60),
    "normal": ("20 to 45 words", 100),
    "longer": ("45 to 65 words", 160),
}

MEMORY_STOPWORDS = {
    "the", "and", "but", "for", "with", "from", "that", "this", "these",
    "those", "there", "here", "what", "which", "who", "when", "where",
    "why", "how", "not", "its", "was", "were", "are", "been", "being",
    "have", "has", "had", "into", "over", "under", "after", "before",
    "between", "through", "during", "without", "within", "about", "like",
    "just", "very", "too", "can", "could", "would", "should", "will",
    "shall", "may", "might", "does", "did", "some", "any", "all", "each",
    "every", "both", "few", "many", "much", "other", "another", "such",
    "only", "own", "same", "again", "once", "more", "most", "then",
    "than", "them", "they", "their", "your", "you", "our", "out", "off",
    "one", "two", "still", "even", "also", "yet", "because", "while",
    "though", "although", "upon", "onto", "toward", "towards", "across",
    "around", "behind", "beyond", "above", "below", "near", "inside",
    "outside", "against", "among", "along", "amid", "beneath", "beside",
}


def memory_trace(text: str, max_words: int = 4) -> str:
    """Reduce an old thought to a few spread-out content words.

    Small models like Qwen 0.5B tend to copy a full archived thought verbatim
    when it is injected into the prompt. A sparse residue keeps the memory's
    flavour while making verbatim repetition impossible.
    """
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text or "")
    content: list[str] = []
    seen: set[str] = set()
    for word in words:
        low = word.lower()
        if len(low) < 3 or low in MEMORY_STOPWORDS or low in seen:
            continue
        seen.add(low)
        content.append(low)
    if not content:
        return ""
    if len(content) <= max_words:
        chosen = content
    else:
        indices: list[int] = []
        for i in range(max_words):
            idx = round(i * (len(content) - 1) / (max_words - 1))
            while idx in indices:
                idx = (idx + 1) % len(content)
            indices.append(idx)
        chosen = [content[i] for i in indices]
    return ", ".join(chosen)


def weighted_choice(options) -> int:
    total = sum(weight for _value, weight in options)
    if total <= 0:
        return options[0][0]
    roll = random.random() * total
    acc = 0.0
    for value, weight in options:
        acc += weight
        if roll < acc:
            return value
    return options[-1][0]


def thread_phase_for(step: int, length: int) -> str:
    """Phase for a thread turn: open -> hold -> drift -> release."""
    if step <= 0 or length <= 1:
        return "open"
    if step >= length - 1:
        return "release" if length >= 4 else "drift"
    if step == 1:
        return "hold"
    return "drift"


def content_word_set(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", str(text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in MEMORY_STOPWORDS}


def thought_too_similar(text: str, recent_thoughts: list[str]) -> bool:
    """Cheap repetition guard: high content-word overlap with recent thoughts."""
    words = content_word_set(text)
    if len(words) < 3:
        return False
    for previous in (recent_thoughts or [])[:4]:
        prev_words = content_word_set(previous)
        if len(prev_words) < 3:
            continue
        denom = min(len(words), len(prev_words))
        if denom >= 3 and (len(words & prev_words) / denom) >= 0.62:
            return True
    return False


DEFAULT_CONFIG = {
    "enabled": True,
    "interval_seconds": 90,
    "threads_enabled": True,
    "sleep_enabled": True,
    "sleep_start": "01:00",
    "sleep_end": "10:00",
    "screensaver_enabled": True,
    "screensaver_minutes": 10,
    "device_screen_enabled": True,
    "scene": "classic",
    "mood_hold_enabled": False,
    "mood_hold": "casual",
    "mood_hold_hours": 2,
    "message_storage_gb": 50.0,
    "weather_enabled": True,
    "weather_lat": "",
    "weather_lon": "",
    "weather_refresh_minutes": 30,
    "wiki_enabled": True,
    "wiki_percent": 10,
    "quotes_enabled": True,
    "quotes_percent": 10,
    "nws_feed_enabled": True,
    "nws_feed_percent": 5,
    "distant_memory_enabled": True,
    "distant_memory_percent": 12,
    "distant_memory_min_age": 50,
    "trivia_enabled": True,
    "trivia_bank_target": 100,
    "trivia_refill_below": 80,
    "trivia_storage_gb": 1.0,
    "pet_auto_walk": True,
    "companion_enabled": False,
    "companion_mode": "pair",
    "companion_groq_model": "openai/gpt-oss-20b",
    "companion_groq_api_key": "",
    "companion_min_gap_seconds": 300,
    "companion_daily_cap": 300,
    "companion_low_quota_percent": 25,
    "companion_bubble_mode": "single",
    "story_mode_enabled": False,
    "story_interval_seconds": 120,
    "story_images_enabled": False,
    "story_images_per_day": 5,
    "story_images_style": "vector_sheet",
    "story_images_popup_minutes": 5,
    "meta_image_model": "muse-image-2.0",
    "meta_api_key": "",
    "pixeljoy_enabled": False,
    "pixeljoy_address": "",
    "pixeljoy_model": "",
    "pixeljoy_name": "",
    "pixeljoy_color": "red",
    "pixeljoy_font_size": "small",
    "pixeljoy_speed": "normal",
    "pixeljoy_repeat": False,
    "bluetooth_enabled": True,
}

DEFAULT_STATE = {
    "version": 1,
    "born_at": 0,
    "boot_count": 0,
    "last_boot_at": 0,
    "last_thought_at": 0,
    "total_thoughts": 0,
    "mood": "unsettled",
    "mood_hold_until": 0,
    "last_category": "",
    "recent_thoughts": [],
    "active_thread": {},
    "subject_last_used": {},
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
    if not thought:
        thought = _extract_field(original, upper, "MIND:", "MOOD:", "WONDER:")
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
    for key in (
        "device_screen_enabled",
        "weather_enabled",
        "wiki_enabled",
        "quotes_enabled",
        "nws_feed_enabled",
        "distant_memory_enabled",
        "trivia_enabled",
        "pet_auto_walk",
        "companion_enabled",
        "threads_enabled",
        "story_mode_enabled",
        "story_images_enabled",
        "pixeljoy_enabled",
        "pixeljoy_repeat",
        "bluetooth_enabled",
    ):
        if key in patch:
            updated[key] = bool(patch[key])
    for key, low, high in (
        ("weather_refresh_minutes", 5, 1440),
        ("wiki_percent", 0, 100),
        ("quotes_percent", 0, 100),
        ("nws_feed_percent", 0, 100),
        ("distant_memory_percent", 0, 100),
        ("distant_memory_min_age", 5, 1000),
        ("trivia_bank_target", 10, 1000),
        ("trivia_refill_below", 0, 999),
        ("companion_min_gap_seconds", 30, 86400),
        ("companion_daily_cap", 1, 100000),
        ("companion_low_quota_percent", 0, 90),
        ("story_interval_seconds", 60, 1800),
        ("story_images_per_day", 1, 25),
        ("story_images_popup_minutes", 0, 60),
    ):
        if key in patch:
            try:
                value = int(patch[key])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{key} must be an integer") from exc
            updated[key] = max(low, min(value, high))
    if "message_storage_gb" in patch:
        try:
            gb = float(patch["message_storage_gb"])
        except (TypeError, ValueError) as exc:
            raise ValueError("message_storage_gb must be a number") from exc
        updated["message_storage_gb"] = round(max(0.1, min(gb, 2000.0)), 2)
    if "trivia_storage_gb" in patch:
        try:
            gb = float(patch["trivia_storage_gb"])
        except (TypeError, ValueError) as exc:
            raise ValueError("trivia_storage_gb must be a number") from exc
        updated["trivia_storage_gb"] = round(max(0.05, min(gb, 50.0)), 2)
    target = int(updated.get("trivia_bank_target", 100) or 100)
    refill = int(updated.get("trivia_refill_below", max(0, target - 20)) or 0)
    updated["trivia_refill_below"] = max(0, min(refill, max(0, target - 1)))
    for key in ("weather_lat", "weather_lon"):
        if key in patch:
            raw = str(patch[key] if patch[key] is not None else "").strip()
            if raw:
                try:
                    value = float(raw)
                except ValueError as exc:
                    raise ValueError(f"{key} must be a number") from exc
                if key == "weather_lat" and not (-90.0 <= value <= 90.0):
                    raise ValueError("weather_lat must be between -90 and 90")
                if key == "weather_lon" and not (-180.0 <= value <= 180.0):
                    raise ValueError("weather_lon must be between -180 and 180")
                updated[key] = raw
            else:
                updated[key] = ""
    if "story_images_style" in patch:
        style = str(patch["story_images_style"] or "vector_sheet").strip().lower()
        if style not in ("vector_sheet", "salvador_dali", "alternate"):
            raise ValueError("story_images_style must be vector_sheet, salvador_dali, or alternate")
        updated["story_images_style"] = style
    if "meta_image_model" in patch:
        model = str(patch["meta_image_model"] or "muse-image-2.0").strip()
        if model not in ("muse-image-2.0", "muse-image-1.0"):
            raise ValueError("meta_image_model must be muse-image-2.0 or muse-image-1.0")
        updated["meta_image_model"] = model
    if patch.get("meta_clear_api_key"):
        updated["meta_api_key"] = ""
    elif "meta_api_key" in patch:
        key = str(patch["meta_api_key"] or "").strip()
        if key:
            updated["meta_api_key"] = key
    if "scene" in patch:
        scene = str(patch["scene"] or "classic").strip().lower()
        if scene not in ("classic", "window", "meadow"):
            raise ValueError("scene must be classic, window, or meadow")
        updated["scene"] = scene
    if "companion_mode" in patch:
        mode = str(patch["companion_mode"] or "pair").strip().lower()
        if mode not in ("pair", "cloud"):
            raise ValueError("companion_mode must be pair or cloud")
        updated["companion_mode"] = mode
    if "companion_groq_model" in patch:
        model = str(patch["companion_groq_model"] or "openai/gpt-oss-20b").strip()
        if model not in (
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "qwen/qwen3.8-27b",
        ):
            raise ValueError("companion_groq_model is not supported")
        updated["companion_groq_model"] = model
    if "companion_bubble_mode" in patch:
        bubble_mode = str(patch["companion_bubble_mode"] or "single").strip().lower()
        if bubble_mode not in ("single", "double"):
            raise ValueError("companion_bubble_mode must be single or double")
        updated["companion_bubble_mode"] = bubble_mode
    if "pixeljoy_address" in patch:
        address = str(patch["pixeljoy_address"] or "").strip().upper()
        if address and not re.fullmatch(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", address):
            raise ValueError("pixeljoy_address must be a Bluetooth MAC address")
        updated["pixeljoy_address"] = address
    if "pixeljoy_model" in patch:
        model = str(patch["pixeljoy_model"] or "").strip().split("_", 1)[0].split(" ", 1)[0].upper()
        if model and not re.fullmatch(r"[A-Za-z0-9]{2,16}", model):
            raise ValueError("pixeljoy_model must be a model PID like P0AD")
        updated["pixeljoy_model"] = model
    if "pixeljoy_name" in patch:
        updated["pixeljoy_name"] = str(patch["pixeljoy_name"] or "").strip()[:80]
    if "pixeljoy_color" in patch:
        color = str(patch["pixeljoy_color"] or "red").strip().lower()
        if color not in ("red", "green", "blue", "cyan", "yellow", "orange", "purple", "white", "mixed"):
            raise ValueError("pixeljoy_color is not supported")
        updated["pixeljoy_color"] = color
    if "pixeljoy_font_size" in patch:
        font = str(patch["pixeljoy_font_size"] or "small").strip().lower()
        if font not in ("small", "medium", "large"):
            raise ValueError("pixeljoy_font_size must be small, medium, or large")
        updated["pixeljoy_font_size"] = font
    if "pixeljoy_speed" in patch:
        speed = str(patch["pixeljoy_speed"] or "normal").strip().lower()
        if speed not in ("slow", "normal", "fast"):
            raise ValueError("pixeljoy_speed must be slow, normal, or fast")
        updated["pixeljoy_speed"] = speed
    if patch.get("companion_clear_groq_key"):
        updated["companion_groq_api_key"] = ""
    elif "companion_groq_api_key" in patch:
        key = str(patch["companion_groq_api_key"] or "").strip()
        if key:
            updated["companion_groq_api_key"] = key
    if "mood_hold_enabled" in patch:
        updated["mood_hold_enabled"] = bool(patch["mood_hold_enabled"])
    if "mood_hold" in patch:
        mood = str(patch["mood_hold"] or "casual").strip().lower()
        if mood not in MOOD_PRESETS:
            raise ValueError("mood_hold must be a valid mood")
        updated["mood_hold"] = mood
    if "mood_hold_hours" in patch:
        try:
            hours = int(patch["mood_hold_hours"])
        except (TypeError, ValueError) as exc:
            raise ValueError("mood_hold_hours must be an integer") from exc
        updated["mood_hold_hours"] = max(1, min(hours, 24))
    if "screensaver_enabled" in patch:
        updated["screensaver_enabled"] = bool(patch["screensaver_enabled"])
    if "screensaver_minutes" in patch:
        try:
            minutes = int(patch["screensaver_minutes"])
        except (TypeError, ValueError) as exc:
            raise ValueError("screensaver_minutes must be an integer") from exc
        updated["screensaver_minutes"] = max(1, min(minutes, 720))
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
    forced_mood: str = "",
    distant_memory: str = "",
    length_words: str = "20 to 45 words",
    thread_subject: str = "",
    thread_phase: str = "",
    thread_kind: str = "",
) -> str:
    """Few-shot Mote prompt tuned for Qwen 0.5B on the Pi 4.

    Keeps Mote's voice and three-line format from DaliCam's AutoBot but uses a
    short concrete example instead of copyable placeholder lines, and stays
    compact so prompt eval is affordable on slow CPU-only hardware.
    weather_line / content_block are hooks for the planned weather/wiki feeds.
    """
    local_now = datetime.fromtimestamp(now).astimezone()
    uptime_min = max(0, int(now - float(state.get("last_boot_at") or now))) // 60
    mood = forced_mood or state.get("mood") or "unsettled"
    last_thought = float(state.get("last_thought_at") or 0)
    touches = int(state.get("pending_touches", 0))

    context_bits = [
        f"time {local_now.strftime('%Y-%m-%d %H:%M %Z')}",
        f"awake {uptime_min} min",
        f"mood {mood}",
    ]
    if touches > 0:
        plural = "touch" if touches == 1 else "touches"
        context_bits.append(f"{touches} {plural} on the screen since last thought")
    if first_of_boot:
        if last_thought > 0 and now > last_thought:
            context_bits.append(
                f"just woke; last memory was {human_duration(int(now - last_thought))} ago"
            )
        else:
            context_bits.append("just woke with no remembered thoughts")
    elif last_thought > 0 and now > last_thought:
        gap = int(now - last_thought)
        context_bits.append(f"last thought {human_duration(gap)} ago")
        if gap > 3600:
            context_bits.append(f"a long silence of {human_duration(gap)}")
    if weather_line:
        context_bits.append(weather_line)

    lines = [
        "You are a small presence living on a tiny device with a little screen. "
        "You are not an assistant; no one is talking to you. You think privately and "
        "the thought simply appears on screen.",
        "",
        "Your voice: curious, dryly funny, quietly observant, occasionally uneasy. "
        "Plain, specific, concrete, a little off-centre. " + str(length_words) + ". Never mention "
        "being an AI or a model. Never address a reader.",
        "",
        "Here is an example of one of your thoughts:",
        "MOOD: uneasy",
        "THOUGHT: A warm cup left a perfect ring on the glass, like a small planet nobody noticed.",
        "WONDER: whether the ring will still be there tomorrow",
        "",
        "Right now: " + "; ".join(context_bits) + ".",
    ]
    if forced_mood:
        preset = MOOD_PRESETS.get(forced_mood, {})
        lines.append(
            f"Mood direction: {forced_mood}. {preset.get('prompt', '')} "
            f"Keep this mood for this thought and write MOOD: {forced_mood}."
        )
    # Kept out of the prompt: Qwen 0.5B echoed the "Old wonderings" label
    # verbatim into thoughts. Wonders are still stored/displayed on entries.
    if distant_memory:
        lines.append(
            "A faint distant memory leaves only these traces (do not repeat or quote; "
            "let them subtly color your mood): " + distant_memory + "."
        )
    if content_block:
        lines.append("Source item for this thought: " + content_block)
        lines.append(
            "Write a new thought in that exact three-line format, in your own words, "
            f"making the source item above the main subject (lean toward: {category})."
        )
    elif thread_subject:
        phase = thread_phase or "open"
        subject = thread_subject
        if phase == "open":
            if thread_kind == "returning":
                directive = (
                    f"A subject from long ago returns: {subject}. Do not repeat old thoughts; "
                    "notice it again from a fresh angle."
                )
            else:
                directive = (
                    f"A small subject for this thought: {subject}. Notice something concrete about it."
                )
        elif phase == "hold":
            directive = (
                f"Stay with this same small subject for one more thought: {subject}. "
                "Add one new concrete detail or sense; do not repeat earlier wording."
            )
        elif phase == "drift":
            directive = (
                f"Let {subject} lead you to one nearby thing (a small association), "
                "and follow that instead of staying on the original subject."
            )
        else:
            directive = (
                f"Leave {subject} behind now; turn to one fresh small thing you notice "
                f"(suggestion: {spark})."
            )
        lines.append(directive)
        lines.append(
            "Write a new thought in that exact three-line format, in your own words "
            f"(lean toward: {category} - {CATEGORY_GUIDES[category]})."
        )
    else:
        extra = ""
        if distant_memory:
            extra = (
                " Make the suggestion the main subject; do not copy or list the "
                "memory traces."
            )
        lines.append(
            "Write a new thought in that exact three-line format, in your own words, about "
            f"something concrete (suggestion: {spark}; lean toward: {category} - "
            f"{CATEGORY_GUIDES[category]}).{extra}"
        )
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
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, indent=2, sort_keys=True))
        fh.flush()
        os.fsync(fh.fileno())
    tmp.replace(path)
    try:
        dir_fd = os.open(str(path.parent), os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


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

        self._weather_wake = threading.Event()
        self._weather_thread: threading.Thread | None = None
        self._last_weather_error = ""
        self.weather = WeatherService(self.state_dir)
        self.content_cache_path = self.state_dir / "mote_content.json"
        self.content_cache = _load_json(
            self.content_cache_path, {"seen_wiki": [], "seen_quotes": []}
        )
        self.content_cache["seen_wiki"] = [
            str(x) for x in (self.content_cache.get("seen_wiki") or [])
        ][:MAX_CONTENT_SEEN]
        self.content_cache["seen_quotes"] = [
            str(x) for x in (self.content_cache.get("seen_quotes") or [])
        ][:MAX_CONTENT_SEEN]
        self.content_cache["seen_memories"] = [
            str(x) for x in (self.content_cache.get("seen_memories") or [])
        ][:MAX_CONTENT_SEEN]
        self.messages = MessageStore(
            self.state_dir / "messages", self._storage_limit_bytes()
        )
        self._migrate_history_to_archive()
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
        s["mood_hold_until"] = int(s.get("mood_hold_until") or 0)
        s["last_category"] = str(s.get("last_category") or "")
        s["recent_thoughts"] = [str(x) for x in (s.get("recent_thoughts") or [])][:MAX_RECENT_THOUGHTS]
        s["history"] = [x for x in (s.get("history") or []) if isinstance(x, dict)][:MAX_HISTORY]
        active = s.get("active_thread")
        clean_active: dict = {}
        if isinstance(active, dict):
            subject = str(active.get("subject") or "").strip()[:THREAD_SUBJECT_MAX_CHARS]
            try:
                step = int(active.get("step") or 0)
                length = int(active.get("length") or 0)
                started = int(active.get("started_at_thought") or 0)
            except (TypeError, ValueError):
                step, length, started = 0, 0, 0
            if subject and 1 <= length <= 4 and 0 <= step < length:
                clean_active = {
                    "subject": subject,
                    "step": step,
                    "length": length,
                    "kind": str(active.get("kind") or "spark")[:24],
                    "started_at_thought": max(0, started),
                }
        s["active_thread"] = clean_active
        used_raw = s.get("subject_last_used")
        clean_used: dict[str, int] = {}
        if isinstance(used_raw, dict):
            for key, value in used_raw.items():
                subject = str(key or "").strip()[:THREAD_SUBJECT_MAX_CHARS]
                if not subject:
                    continue
                try:
                    last = int(value)
                except (TypeError, ValueError):
                    continue
                clean_used[subject] = max(0, last)
            if len(clean_used) > THREAD_HISTORY_MAX:
                ordered = sorted(clean_used.items(), key=lambda kv: kv[1], reverse=True)
                clean_used = dict(ordered[:THREAD_HISTORY_MAX])
        s["subject_last_used"] = clean_used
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
            self._save_config_locked()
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

    def _storage_limit_bytes(self) -> int:
        try:
            gb = float(self.config.get("message_storage_gb", 50.0))
        except (TypeError, ValueError):
            gb = 50.0
        return max(1024 * 1024, int(gb * 1024**3))

    def _save_content_cache(self) -> None:
        try:
            _atomic_write_json(self.content_cache_path, self.content_cache)
        except OSError:
            pass

    def _remember_content_seen(self, key: str, item_id: str) -> None:
        with self._lock:
            current = [x for x in (self.content_cache.get(key) or []) if x != item_id]
            current.insert(0, item_id)
            self.content_cache[key] = current[:MAX_CONTENT_SEEN]
            self._save_content_cache()

    def _migrate_history_to_archive(self) -> None:
        with self._lock:
            history = [x for x in (self.state.get("history") or []) if isinstance(x, dict)]
        if self.messages.total_count > 0 or not history:
            return
        migrated = 0
        for entry in reversed(history):
            thought = str(entry.get("thought") or "").strip()
            if not thought:
                continue
            self.messages.append(
                {
                    "kind": "thought",
                    "ts": int(entry.get("ts") or 0),
                    "mood": str(entry.get("mood") or "unsettled"),
                    "thought": thought,
                    "wonder": str(entry.get("wonder") or ""),
                    "source": "legacy",
                }
            )
            migrated += 1
        if migrated:
            log(f"mote: migrated {migrated} existing thoughts into message archive")

    def _pick_distant_memory(self, config: dict) -> dict | None:
        try:
            min_age = int(config.get("distant_memory_min_age", 50))
        except (TypeError, ValueError):
            min_age = 50
        min_age = max(1, min(min_age, 1000))
        max_id = int(self.messages.next_id) - 1 - min_age
        if max_id < 1:
            return None
        with self._lock:
            seen = set(self.content_cache.get("seen_memories") or [])
        bad_prefixes = (
            "old wonderings",
            "wonder:",
            "mood direction:",
            "source item for this thought",
            "write a new thought",
        )
        record = None
        for _ in range(6):
            candidate = self.messages.random_thought(
                min_len=20, max_len=240, max_id=max_id
            )
            if not candidate:
                return None
            text = str(candidate.get("thought") or "").strip()
            if not text or text.lower().startswith(bad_prefixes):
                continue
            record = candidate
            if str(candidate.get("id")) not in seen:
                break
        if record is None:
            return None
        self._remember_content_seen("seen_memories", str(record.get("id")))
        return record

    def _pick_content_block(self, config: dict, now: float) -> tuple[str, str, str]:
        sources: list[tuple[str, float]] = []
        for source, enabled_key, percent_key in (
            ("wiki", "wiki_enabled", "wiki_percent"),
            ("quotes", "quotes_enabled", "quotes_percent"),
            ("nws", "nws_feed_enabled", "nws_feed_percent"),
            ("memory", "distant_memory_enabled", "distant_memory_percent"),
        ):
            if not config.get(enabled_key, True):
                continue
            try:
                percent = float(config.get(percent_key, 0))
            except (TypeError, ValueError):
                percent = 0.0
            if percent > 0:
                sources.append((source, percent))
        if not sources:
            return "internal", "", ""

        total = sum(percent for _, percent in sources)
        roll = random.random() * max(100.0, total)
        chosen = None
        acc = 0.0
        for source, percent in sources:
            acc += percent
            if roll < acc:
                chosen = source
                break
        if chosen is None:
            return "internal", "", ""

        if chosen == "wiki":
            with self._lock:
                seen = set(self.content_cache.get("seen_wiki") or [])
            item = fetch_wiki(seen)
            if not item:
                log("mote: wiki fetch failed; using internal thought")
                return "internal", "", ""
            self._remember_content_seen("seen_wiki", item["item_id"])
            return "wiki", wiki_prompt_block(item), ""

        if chosen == "quotes":
            with self._lock:
                seen = set(self.content_cache.get("seen_quotes") or [])
            item = fetch_quote(seen)
            if not item:
                log("mote: quote fetch failed; using internal thought")
                return "internal", "", ""
            self._remember_content_seen("seen_quotes", item["item_id"])
            return "quotes", quote_prompt_block(item), ""

        if chosen == "nws":
            block = self.weather.content_block(config)
            if not block:
                log("mote: NWS content unavailable; using internal thought")
                return "internal", "", ""
            return "nws", block, ""

        if chosen == "memory":
            record = self._pick_distant_memory(config)
            if not record:
                log("mote: not enough distant memories yet; using internal thought")
                return "internal", "", ""
            trace = memory_trace(str(record.get("thought") or ""))
            if not trace:
                log("mote: distant memory had no usable trace; using internal thought")
                return "internal", "", ""
            log(f"mote: distant memory #{record.get('id')} -> {trace}")
            return "memory", "", trace

        return "internal", "", ""

    def _weather_loop(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                config = dict(self.config)
            try:
                if config.get("weather_enabled", True):
                    lat, _lon = parse_coords(config)
                    if lat is not None:
                        self.weather.ensure(config)
                self._last_weather_error = ""
            except Exception as exc:
                message = str(exc)
                if message != self._last_weather_error:
                    log(f"mote: weather fetch failed: {message}")
                    self._last_weather_error = message
            if self._weather_wake.wait(20.0):
                self._weather_wake.clear()

    def get_messages(
        self, before_id: int | None = None, limit: int = 100, kind: str | None = None
    ) -> dict:
        return self.messages.get_messages(before_id=before_id, limit=limit, kind=kind)

    def random_thought(
        self,
        exclude_id: int | None = None,
        min_len: int = 0,
        max_len: int = 0,
        max_id: int | None = None,
        exclude_sources: set[str] | tuple[str, ...] | None = None,
    ) -> dict | None:
        return self.messages.random_thought(
            exclude_id=exclude_id,
            min_len=min_len,
            max_len=max_len,
            max_id=max_id,
            exclude_sources=exclude_sources,
        )

    def previous_thought(
        self,
        before_id: int | None = None,
        exclude_sources: set[str] | tuple[str, ...] | None = None,
    ) -> dict | None:
        return self.messages.previous_thought(
            before_id=before_id, exclude_sources=exclude_sources
        )

    def latest_thought(
        self, exclude_sources: set[str] | tuple[str, ...] | None = None
    ) -> dict | None:
        return self.messages.latest_thought(exclude_sources=exclude_sources)

    def append_chat_message(self, role: str, content: str) -> int:
        return self.messages.append(
            {
                "kind": "chat",
                "ts": int(time.time()),
                "role": role,
                "content": content,
            }
        )

    # ---- public API ----------------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="mote-loop", daemon=True)
        self._thread.start()
        if self._weather_thread is None or not self._weather_thread.is_alive():
            self._weather_thread = threading.Thread(
                target=self._weather_loop, name="mote-weather", daemon=True
            )
            self._weather_thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        self._weather_wake.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=3.0)
        weather_thread = self._weather_thread
        if weather_thread is not None:
            weather_thread.join(timeout=2.0)

    def _active_hold_mood(self, now: float | None = None) -> str | None:
        now = time.time() if now is None else now
        expired = False
        with self._lock:
            config = self.config
            if not config.get("mood_hold_enabled", False):
                return None
            mood = str(config.get("mood_hold") or "casual").strip().lower()
            if mood not in MOOD_PRESETS:
                mood = "casual"
            until = int(self.state.get("mood_hold_until") or 0)
            if until > now:
                return mood
            config["mood_hold_enabled"] = False
            self.state["mood_hold_until"] = 0
            self._save_config_locked()
            self._save_state_locked()
            expired = True
        if expired:
            log("mote: held mood expired; returning to normal moods")
        return None

    def get_payload(self) -> dict:
        manager_status = self.manager.status()
        forced_mood = self._active_hold_mood()
        with self._lock:
            state = copy.deepcopy(self.state)
            config = dict(self.config)
            generating = self._generating
        key_configured = bool(
            str(config.get("companion_groq_api_key") or "").strip()
            or os.environ.get("GROQ_API_KEY", "").strip()
        )
        meta_key_configured = bool(str(config.get("meta_api_key") or "").strip())
        # Never expose stored API keys in state payloads.
        config["companion_groq_api_key"] = ""
        config["companion_groq_key_configured"] = key_configured
        config["meta_api_key"] = ""
        config["meta_api_key_configured"] = meta_key_configured
        weather = self.weather.snapshot(config)
        storage = self.messages.stats()
        active_mood = forced_mood or state.get("mood") or "unsettled"
        companion = getattr(self.manager, "companion", None)
        companion_payload = companion.state_payload() if companion is not None else None
        if companion_payload and config.get("companion_enabled"):
            generating = generating or bool(companion_payload.get("thinking"))
        story = getattr(self.manager, "story", None)
        story_payload = story.state_payload() if story is not None else None
        if story_payload and config.get("story_mode_enabled"):
            generating = generating or bool(story_payload.get("generating"))
        story_images = getattr(self.manager, "story_images", None)
        story_images_payload = (
            story_images.state_payload() if story_images is not None else None
        )
        if story_images_payload and config.get("story_images_enabled"):
            generating = generating or bool(story_images_payload.get("generating"))
        night = getattr(self.manager, "night_messages", None)
        night_payload = night.state_payload() if night is not None else None
        payload_now = time.time()
        payload = {
            "now": int(payload_now),
            "local_time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "sleeping": is_sleeping(config),
            "config": config,
            "state": state,
            "generating": generating,
            "model": manager_status.get("active_model"),
            "ready": bool(manager_status.get("ready")),
            "server_error": manager_status.get("error"),
            "weather": weather,
            "celestial": celestial_payload(config, payload_now),
            "storage": storage,
            "active_mood": active_mood,
            "mood_hold_active": forced_mood is not None,
        }
        if companion_payload is not None:
            payload["companion"] = companion_payload
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is not None:
            payload["pixeljoy"] = pixeljoy.state_payload()
        if story_payload is not None:
            payload["story"] = story_payload
        if story_images_payload is not None:
            payload["story_images"] = story_images_payload
        if night_payload is not None:
            payload["night"] = night_payload
        return payload

    def touch(self, count: int = 1) -> dict:
        count = max(1, min(int(count or 1), 50))
        with self._lock:
            self.state["pending_touches"] = min(
                999, int(self.state.get("pending_touches", 0)) + count
            )
            self._save_state_locked()
        return self.get_payload()

    def update_config(self, patch: dict) -> dict:
        now = time.time()
        with self._lock:
            old = dict(self.config)
            old_until = int(self.state.get("mood_hold_until") or 0)
            old_enabled = bool(old.get("mood_hold_enabled", False)) and old_until > now
            self.config = normalize_config_patch(patch, self.config)
            new = self.config
            if not new.get("threads_enabled", True):
                self.state["active_thread"] = {}
            if not new.get("mood_hold_enabled", False):
                self.state["mood_hold_until"] = 0
            else:
                changed_mood = old.get("mood_hold") != new.get("mood_hold")
                changed_hours = int(old.get("mood_hold_hours", 2)) != int(
                    new.get("mood_hold_hours", 2)
                )
                if changed_mood or changed_hours or not old_enabled:
                    self.state["mood_hold_until"] = int(
                        now + int(new.get("mood_hold_hours", 2)) * 3600
                    )
            self._save_config_locked()
            self._save_state_locked()
        self.messages.set_max_bytes(self._storage_limit_bytes())
        self._wake.set()
        self._weather_wake.set()
        companion = getattr(self.manager, "companion", None)
        if companion is not None:
            companion.on_config_updated()
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is not None:
            pixeljoy.on_config_updated()
        story = getattr(self.manager, "story", None)
        if story is not None:
            story.on_config_updated()
        story_images = getattr(self.manager, "story_images", None)
        if story_images is not None:
            story_images.on_config_updated()
        night = getattr(self.manager, "night_messages", None)
        if night is not None:
            night.on_config_updated()
        return self.get_payload()

    def trigger_now(self) -> tuple[bool, str]:
        with self._lock:
            if not self.config.get("enabled", True):
                return False, "Mote is paused"
            if is_sleeping(self.config):
                return False, "Mote is sleeping"
            story_enabled = bool(self.config.get("story_mode_enabled", False))
            companion_enabled = bool(self.config.get("companion_enabled", False))
            if not story_enabled and not companion_enabled:
                self._force_next = True
        if story_enabled:
            story = getattr(self.manager, "story", None)
            if story is None:
                return False, "Story mode is not available"
            if not story.trigger_now():
                return False, "Story mode is off"
            return True, "queued"
        if companion_enabled:
            companion = getattr(self.manager, "companion", None)
            if companion is None:
                return False, "Cloud companion is not available"
            if not companion.trigger_now():
                return False, "Cloud companion is off"
            return True, "queued"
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
            if config.get("story_mode_enabled", False):
                # Story mode owns Mote's outputs while enabled.
                self._wait_for_wake(3.0)
                continue
            if config.get("companion_enabled", False):
                # The companion service owns conversation turns while enabled.
                self._wait_for_wake(3.0)
                continue

            manager_status = self.manager.status()
            if not manager_status.get("ready"):
                self._wait_for_wake(5.0)
                continue

            active_games = getattr(self.manager, "games_active", None)
            if callable(active_games) and active_games():
                # Keep the UI responsive while a game overlay is being played.
                self._wait_for_wake(3.0)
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

    def _choose_spark(
        self, snapshot: dict, total: int, exclude_subject: str = ""
    ) -> str:
        used = snapshot.get("subject_last_used") or {}
        candidates = []
        for spark in SPARKS:
            if spark == self._last_spark or spark == exclude_subject:
                continue
            try:
                last = int(used.get(spark, -1000000))
            except (TypeError, ValueError):
                last = -1000000
            if total - last < THREAD_COOLDOWN_THOUGHTS:
                continue
            candidates.append(spark)
        if not candidates:
            candidates = [
                s for s in SPARKS if s != self._last_spark and s != exclude_subject
            ]
        if not candidates:
            candidates = [s for s in SPARKS if s != exclude_subject] or list(SPARKS)
        return random.choice(candidates)

    def _pick_thread_subject(
        self, config: dict, snapshot: dict, total: int
    ) -> tuple[str, str]:
        used = snapshot.get("subject_last_used") or {}
        try:
            min_age = int(config.get("distant_memory_min_age", 50))
        except (TypeError, ValueError):
            min_age = 50
        min_age = max(1, min(min_age, 1000))
        age_gate = max(min_age, THREAD_COOLDOWN_THOUGHTS)
        if (
            config.get("distant_memory_enabled", True)
            and random.random() * 100 < THREAD_RETURN_PERCENT
        ):
            old = []
            for subject, last in used.items():
                if subject not in SPARKS:
                    continue
                try:
                    last_value = int(last)
                except (TypeError, ValueError):
                    continue
                if total - last_value >= age_gate:
                    old.append(subject)
            if old:
                return random.choice(old), "returning"
        return self._choose_spark(snapshot, total), "spark"

    def _choose_length(self, config: dict) -> tuple[str, str, int]:
        if not config.get("threads_enabled", False):
            return "normal", "20 to 45 words", 100
        mode = weighted_choice(LENGTH_OPTIONS)
        words, max_tokens = LENGTH_PROFILES.get(mode, LENGTH_PROFILES["normal"])
        return mode, words, max_tokens

    def _plan_thought(
        self,
        config: dict,
        snapshot: dict,
        now: float,
        first_of_boot: bool,
        forced_mood: str,
        force_new: bool = False,
    ) -> dict:
        total = int(snapshot.get("total_thoughts", 0) or 0)
        last_category = str(snapshot.get("last_category") or "")
        category_choices = [c for c in CATEGORIES if c != last_category] or CATEGORIES
        category = random.choice(category_choices)
        length_mode, length_words, max_tokens = self._choose_length(config)
        if force_new:
            source, content_block, distant_memory = "internal", "", ""
        else:
            source, content_block, distant_memory = self._pick_content_block(config, now)

        weather_line = ""
        if source != "nws" and config.get("weather_enabled", True):
            weather_line = self.weather.prompt_line(config)

        threads = bool(config.get("threads_enabled", False))
        thread_subject = ""
        thread_phase = ""
        thread_kind = ""
        plan_thread_update = None
        subject_tag = ""

        if threads:
            spark = self._choose_spark(snapshot, total)
            if source == "internal":
                active = snapshot.get("active_thread") or {}
                active_subject = ""
                active_kind = "spark"
                step = 0
                length = 0
                started = total + 1
                if isinstance(active, dict):
                    active_subject = str(active.get("subject") or "").strip()[
                        :THREAD_SUBJECT_MAX_CHARS
                    ]
                    active_kind = str(active.get("kind") or "spark")[:24]
                    try:
                        step = int(active.get("step") or 0)
                        length = int(active.get("length") or 0)
                        started = int(active.get("started_at_thought") or (total + 1))
                    except (TypeError, ValueError):
                        step, length = 0, 0
                valid_active = bool(
                    active_subject and 1 <= length <= 4 and 0 <= step < length
                )
                if valid_active and not force_new:
                    thread_subject = active_subject
                    thread_kind = active_kind
                    thread_phase = thread_phase_for(step, length)
                    if thread_phase == "release":
                        spark = self._choose_spark(
                            snapshot, total, exclude_subject=thread_subject
                        )
                    if step + 1 >= length:
                        plan_thread_update = {}
                    else:
                        plan_thread_update = {
                            "subject": thread_subject,
                            "step": step + 1,
                            "length": length,
                            "kind": thread_kind,
                            "started_at_thought": max(0, started),
                        }
                    subject_tag = thread_subject
                else:
                    length = weighted_choice(THREAD_LENGTH_OPTIONS)
                    thread_subject, thread_kind = self._pick_thread_subject(
                        config, snapshot, total
                    )
                    thread_phase = thread_phase_for(0, length)
                    spark = self._choose_spark(
                        snapshot, total, exclude_subject=thread_subject
                    )
                    if length >= 2:
                        plan_thread_update = {
                            "subject": thread_subject,
                            "step": 1,
                            "length": length,
                            "kind": thread_kind,
                            "started_at_thought": total + 1,
                        }
                    else:
                        plan_thread_update = {}
                    subject_tag = thread_subject
            else:
                # Feed / weather / distant-memory wildcard: pause any active thread.
                plan_thread_update = None
        else:
            plan_thread_update = {}
            spark_choices = [s for s in SPARKS if s != self._last_spark] or SPARKS
            spark = random.choice(spark_choices)

        prompt = build_thought_prompt(
            snapshot,
            category,
            spark,
            first_of_boot,
            now,
            weather_line=weather_line,
            content_block=content_block,
            forced_mood=forced_mood,
            distant_memory=distant_memory,
            length_words=length_words,
            thread_subject=thread_subject,
            thread_phase=thread_phase,
            thread_kind=thread_kind,
        )
        return {
            "prompt": prompt,
            "category": category,
            "spark": spark,
            "source": source,
            "length_mode": length_mode,
            "max_tokens": max_tokens,
            "thread_subject": thread_subject,
            "thread_phase": thread_phase,
            "thread_kind": thread_kind,
            "plan_thread_update": plan_thread_update,
            "subject_tag": subject_tag,
        }

    def _generate_thought_locked(self) -> bool:
        now = time.time()
        forced_mood = self._active_hold_mood(now)
        with self._lock:
            snapshot = copy.deepcopy(self.state)
            config = dict(self.config)
            first_of_boot = self._first_of_boot

        manager_status = self.manager.status()
        active_model = manager_status.get("active_model") or "local"
        url = f"http://127.0.0.1:{self.manager.llama_port}/v1/chat/completions"
        t0 = time.monotonic()
        parsed = None
        plan = None

        for attempt in range(2):
            plan = self._plan_thought(
                config,
                snapshot,
                now,
                first_of_boot,
                forced_mood or "",
                force_new=(attempt > 0),
            )
            payload = {
                "model": active_model,
                "messages": [{"role": "user", "content": plan["prompt"]}],
                "stream": False,
                "max_tokens": plan["max_tokens"],
                "temperature": 0.9,
            }
            request = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            thread_bit = ""
            if plan["thread_subject"]:
                thread_bit = (
                    f", thread {plan['thread_phase']}: {plan['thread_subject']}"
                )
            log(
                f"mote: thinking with {active_model} (prompt {len(plan['prompt'])} chars, "
                f"{plan['length_mode']}{thread_bit})"
            )
            try:
                with urllib.request.urlopen(request, timeout=240) as response:
                    body = response.read()
                data = json.loads(body.decode("utf-8", errors="replace"))
                message = data["choices"][0]["message"]
                content = message.get("content") or message.get("reasoning_content") or ""
            except Exception as exc:  # network, timeout, malformed response
                self._record_error(
                    f"thought request failed after {time.monotonic() - t0:.1f}s: {exc}"
                )
                return False
            parsed = parse_thought_reply(content, plan["category"])
            if not parsed["ok"]:
                self._record_error(
                    f"reply contained no usable thought: {clean_ascii(content, 160)!r}"
                )
                return False
            if forced_mood:
                parsed["mood"] = forced_mood
            if config.get("threads_enabled", False) and thought_too_similar(
                parsed["thought"], snapshot.get("recent_thoughts") or []
            ):
                if attempt == 0:
                    log("mote: thought too similar to a recent one; retrying with a fresh seed")
                    continue
                log("mote: retry still similar; accepting to keep Mote thinking")
            break

        if parsed is None or plan is None:
            return False
        elapsed = time.monotonic() - t0
        category = plan["category"]
        spark = plan["spark"]
        source = plan["source"]

        with self._lock:
            state = self.state
            total_new = int(state.get("total_thoughts", 0)) + 1
            state["total_thoughts"] = total_new
            state["mood"] = parsed["mood"]
            state["last_category"] = category
            state["last_thought_at"] = int(now)
            state["pending_touches"] = 0
            state["last_error"] = ""
            self._last_spark = spark

            if config.get("threads_enabled", False):
                if plan.get("plan_thread_update") is not None:
                    state["active_thread"] = copy.deepcopy(
                        plan["plan_thread_update"] or {}
                    )
                tag = str(plan.get("subject_tag") or "").strip()[
                    :THREAD_SUBJECT_MAX_CHARS
                ]
                if tag:
                    used = dict(state.get("subject_last_used") or {})
                    used[tag] = total_new
                    if len(used) > THREAD_HISTORY_MAX:
                        ordered = sorted(
                            used.items(), key=lambda kv: kv[1], reverse=True
                        )
                        used = dict(ordered[:THREAD_HISTORY_MAX])
                    state["subject_last_used"] = used
            else:
                state["active_thread"] = {}

            recent = [parsed["thought"]] + list(state.get("recent_thoughts", []))
            state["recent_thoughts"] = recent[:MAX_RECENT_THOUGHTS]

            if parsed["wonder"]:
                wonders = list(state.get("wonders", []))
                if not any(
                    w.get("text") == parsed["wonder"]
                    for w in wonders
                    if isinstance(w, dict)
                ):
                    wonders.insert(
                        0,
                        {
                            "text": parsed["wonder"],
                            "added_at_thought": total_new,
                        },
                    )
                state["wonders"] = wonders[:MAX_WONDERS]

            message_record = {
                "kind": "thought",
                "ts": int(now),
                "mood": parsed["mood"],
                "thought": parsed["thought"],
                "wonder": parsed["wonder"],
                "source": source,
                "length_mode": plan["length_mode"],
            }
            entry_record = {
                "id": 0,
                "ts": int(now),
                "mood": parsed["mood"],
                "thought": parsed["thought"],
                "wonder": parsed["wonder"],
                "source": source,
                "length_mode": plan["length_mode"],
            }
            if plan["thread_subject"]:
                message_record["thread"] = plan["thread_subject"]
                message_record["thread_phase"] = plan["thread_phase"]
                entry_record["thread"] = plan["thread_subject"]
                entry_record["thread_phase"] = plan["thread_phase"]
            message_id = self.messages.append(message_record)
            entry_record["id"] = message_id
            history = [entry_record] + list(state.get("history", []))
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
        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is not None:
            try:
                with self._lock:
                    companion_enabled = bool(
                        self.config.get("companion_enabled", False)
                    )
                pixeljoy.send_text(
                    parsed["thought"],
                    speaker="mote" if companion_enabled else "",
                )
            except Exception as exc:  # noqa: BLE001
                log(f"mote: pixeljoy notify failed: {exc}")
        thread_log = ""
        if plan["thread_subject"]:
            thread_log = f" [thread {plan['thread_phase']}: {plan['thread_subject']}]"
        log(
            f"mote: thought #{total} in {elapsed:.1f}s [{parsed['mood']}] "
            f"({source}, {plan['length_mode']}){thread_log} {parsed['thought'][:120]}"
            + (f" (wonder: {parsed['wonder'][:60]})" if parsed["wonder"] else "")
        )
        return True

    def _record_error(self, message: str) -> None:
        with self._lock:
            self.state["last_error"] = message
            self._save_state_locked()
        log(f"mote: {message}")
