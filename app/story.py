"""Mote's Story mode: an autonomous quantum-explorer narrative.

The Story Director lives here in Python and owns continuity in a persistent
state file. Qwen 0.5B is the narrator: one compact call per beat writes prose,
a private journal line, a choice, and Mote's next intention. World state is
kept separate from conversation context; chat turns live in the guest store's
story_chats table.

Phase 1:
- seeded opening: Mote finds a quantum anomaly in the meadow and steps through
- rotating real quantum concepts with strange sci-fi manifestations
- persistent location/universe/characters/objects/mysteries/decisions/timelines
- journal JSONL + read API
- autonomous beat loop (sleep/games aware) + PixelJoy text updates
- story chat prompt/world card + return-after-absence greeting
"""

from __future__ import annotations

import copy
import json
import os
import random
import re
import threading
import time
import urllib.request
from collections import deque
from pathlib import Path

try:
    from mote import _atomic_write_json, _load_json, clean_ascii, is_sleeping, log
    from story_concepts import STORY_CONCEPTS, get_concept
except ImportError:  # imported as app.story
    from .mote import _atomic_write_json, _load_json, clean_ascii, is_sleeping, log
    from .story_concepts import STORY_CONCEPTS, get_concept

STORY_INTERVAL_DEFAULT = 180
STORY_INTERVAL_MIN = 60
STORY_INTERVAL_MAX = 1800
CHAPTER_LENGTH = 5
PRESENCE_GAP_SECONDS = 600
MAX_RECENT_EVENTS = 8
MAX_INVENTORY = 16
MAX_DISCOVERIES = 24
MAX_CHARACTERS = 24
MAX_MYSTERIES = 10
MAX_RESOLVED_MYSTERIES = 12
MAX_DECISIONS = 24
MAX_TIMELINES = 16
MAX_ALTERNATES = 12
MAX_FUTURE_HOOKS = 6
MAX_CHAPTER_SUMMARIES = 10
MAX_RECENT_LOCATIONS = 5
MAX_RECENT_TITLES = 5
MAX_PRESENCE_SESSIONS = 60
MAX_USED_CONCEPTS = 8
STORY_BEAT_MAX_TOKENS = 110
STORY_CHAT_MAX_TOKENS = 110
STORY_STOP_SEQUENCES = ["\n\n", "\nSTORY:", "\nJOURNAL:", "\nCHOICE:", "\nNEXT:"]
NARRATION_STYLES = [
    "a quiet physical detail that feels wrong",
    "a sudden change in the air or light",
    "a strange sound or a silence that has shape",
    "a small object behaving impossibly",
    "a moment where Mote is not sure what he sees",
    "a voice or sound coming from the wrong direction",
    "a memory surfacing at the wrong time",
    "a path or doorway changing shape",
]

BEAT_KINDS = ("explore", "encounter", "discovery", "complication", "decision", "mystery")

LOCATION_SEEDS = [
    "The Far Side of the Fold",
    "The Probability Bazaar",
    "The Hall of Frozen Chances",
    "The Tunnels Beneath the Collapse",
    "The Library of Abandoned Timelines",
    "The Observatory That Watches Back",
    "The Quiet Between Atoms",
    "The Garden of Two Weathers",
    "The Impossible Foundry",
    "The Uncollapsed City",
    "The Branching Archive",
    "The Street of Half-Open Doors",
    "The Room That Is Also a River",
    "The Market of Unmeasured Things",
    "The Long Hall of Maybe",
    "The Foundry of Almost",
]

CHAPTER_TITLES = [
    "A Door Made of Tomorrow",
    "The Weather Between Atoms",
    "The City That Wasn't Measured",
    "The Quiet Machinery",
    "The Branching Garden",
    "The Long Hall of Maybe",
    "The Observatory of Unseen Things",
    "What the Grass Remembered",
    "The Shape of Almost",
    "The Borrowed Afternoon",
    "The Twin Who Arrived First",
    "The Blue Door Paradox",
    "A Street With Two Ends",
    "The Uncounted Hour",
]

CHOICE_SEEDS = {
    "explore": [
        "Mote steps forward into the unfamiliar",
        "Mote follows the strangest sound",
        "Mote chooses the path that was not there a moment ago",
    ],
    "encounter": [
        "Mote decides to trust the stranger, for now",
        "Mote asks the stranger a careful question",
        "Mote keeps one eye on the stranger and one on the exits",
    ],
    "discovery": [
        "Mote picks up the object to study it more closely",
        "Mote pockets the impossible thing and pretends not to notice",
        "Mote turns the object over, looking for its missing side",
    ],
    "complication": [
        "Mote backs away and tries another route",
        "Mote holds still and lets the strange thing make the first move",
        "Mote chooses the smaller risk and regrets it immediately",
    ],
    "decision": [
        "Mote chooses the stranger of the two paths",
        "Mote flips a mental coin and follows where it lands",
        "Mote refuses both doors and looks for a third",
    ],
    "mystery": [
        "Mote follows the clue, even though it makes no sense",
        "Mote writes the question down before it can escape",
        "Mote decides the mystery is looking back at him",
    ],
    "portal": [
        "Mote steps through the folded light",
        "Mote touches the shimmer and lets it pull him through",
    ],
}

NEXT_SEEDS = {
    "explore": [
        "learn what this place does when nobody is measuring it",
        "find the edge of the street that keeps shifting",
    ],
    "encounter": [
        "find out what the stranger is hiding",
        "ask the stranger about the door that brought Mote here",
    ],
    "discovery": [
        "find out what the object is for",
        "test what happens when the object is dropped",
    ],
    "complication": [
        "find a safer route through the place",
        "undo the mistake before it settles",
    ],
    "decision": [
        "see where the chosen path goes",
        "remember the door not taken",
    ],
    "mystery": [
        "follow the clue to its source",
        "see whether the question changes when asked aloud",
    ],
    "portal": [
        "learn where the folded doorway leads",
        "find out what is on the other side",
    ],
}

DEFAULT_STORY_STATE = {
    "version": 1,
    "started_at": 0,
    "updated_at": 0,
    "last_beat_at": 0,
    "next_beat_at": 0,
    "total_beats": 0,
    "next_event_id": 1,
    "chapter": 1,
    "chapter_title": "The Anomaly in the Meadow",
    "chapter_beat_count": 0,
    "chapter_summaries": [],
    "location": "The Unmeasured Meadow",
    "universe": "Branch Q-0",
    "quantum_condition": "Superposition",
    "quantum_condition_id": "superposition",
    "plan": "Find the source of the patch of grass that exists in two places at once",
    "inventory": [],
    "discoveries": [],
    "mysteries": [],
    "resolved_mysteries": [],
    "characters": [],
    "decisions": [],
    "timelines": [
        {"id": "Q-0", "label": "Branch Q-0", "status": "active", "note": "Mote's starting branch"}
    ],
    "alternate_versions": [],
    "recent_events": [],
    "future_hooks": [],
    "used_concepts": [],
    "recent_styles": [],
    "recent_kinds": [],
    "recent_locations": ["The Unmeasured Meadow"],
    "recent_titles": ["The Anomaly in the Meadow"],
    "journal_count": 0,
    "last_journal": None,
    "last_error": "",
}


def choice_action(text: str) -> str:
    phrase = clean_ascii(str(text or "").strip(), 100)
    phrase = re.sub(
        r"^(?:mote\s+)?(?:decides to\s+|chose to\s+|chose\s+)",
        "",
        phrase,
        flags=re.IGNORECASE,
    )
    phrase = re.sub(r"^mote\s+", "", phrase, flags=re.IGNORECASE)
    return phrase.strip()


def choice_sentence(text: str) -> str:
    phrase = clean_ascii(str(text or "").strip(), 110)
    if not phrase:
        return "Mote makes a choice"
    if re.match(r"^(mote|i)\b", phrase, flags=re.IGNORECASE):
        return phrase
    return "Mote chooses to " + phrase


_PROMPT_LEAK_LINE = re.compile(
    r"^(?:story|journal|choice|next)\s*[:.-]"
    r"|^(?:quantum seed|plan\s*:|recent\s*:|beat\s*:|choice mote makes\s*:|"
    r"narration flavor\s*:|continue the story|you are mote|write only\s+two|"
    r"new character\s*:|returns\s*:|object\s*:|new question\s*:|"
    r"clue for an old question\s*:|a question is finally answered\s*:|"
    r"consequence of an earlier choice\s*:|ghost branch leakage\s*:)",
    re.I,
)


def _is_prompt_leak_line(line: str) -> bool:
    stripped = str(line or "").strip()
    if not stripped:
        return True
    if re.match(r"^(STORY|JOURNAL|CHOICE|NEXT)\s*[:.-]", stripped, re.I):
        return False
    return bool(_PROMPT_LEAK_LINE.match(stripped))


def parse_story_reply(content: str) -> dict:
    raw = str(content or "").replace("\r\n", "\n").replace("\r", "\n")
    fields = {"STORY": "", "JOURNAL": "", "CHOICE": "", "NEXT": ""}
    current = None
    for line in raw.splitlines():
        stripped = line.strip()
        match = re.match(r"^(STORY|JOURNAL|CHOICE|NEXT)\s*[:.-]\s*(.*)$", stripped, re.I)
        if match:
            current = match.group(1).upper()
            fields[current] = (match.group(2) or "").strip()
            continue
        if current and stripped:
            if current == "STORY" and _is_prompt_leak_line(stripped):
                continue
            fields[current] = (fields[current] + " " + stripped).strip()
    story_raw = fields["STORY"]
    if not story_raw:
        lines = []
        for line in raw.splitlines():
            stripped = line.strip()
            if re.match(r"^(STORY|JOURNAL|CHOICE|NEXT)\s*[:.-]", stripped, re.I):
                continue
            if stripped and not _is_prompt_leak_line(stripped):
                lines.append(stripped)
        story_raw = " ".join(lines)
    story_clean = story_raw.strip()
    return {
        "story": condense_story(story_raw, max_sentences=2, max_chars=420),
        "truncated": bool(story_clean and not _story_sentence_complete(story_clean)),
        "journal": clean_story_text(fields["JOURNAL"], 300) if fields["JOURNAL"] else "",
        "choice": clean_story_text(fields["CHOICE"], 100) if fields["CHOICE"] else "",
        "next": clean_story_text(fields["NEXT"], 100) if fields["NEXT"] else "",
    }


def clean_story_text(text: str, max_chars: int) -> str:
    cleaned = clean_ascii(str(text or ""), max_chars)
    cleaned = re.sub(
        r"^(?:STORY|JOURNAL|CHOICE|NEXT)\s*[:.-]\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    if not cleaned:
        return ""
    bad_markers = (
        "as an ai",
        "i am an ai",
        "i'm an ai",
        "language model",
        "system prompt",
        "story generator",
        "story generation",
        "these rules",
        "story mode prompt",
        "small curious presence from a quiet screen",
        "curious presence from a quiet screen",
        "stranger quantum world",
        "strange quantum world",
        "not an ai assistant",
    )
    low = cleaned.lower()
    if any(marker in low for marker in bad_markers):
        sentences = re.split(r"(?<=[.!?])\s+", cleaned)
        kept = [
            sentence
            for sentence in sentences
            if sentence and not any(marker in sentence.lower() for marker in bad_markers)
        ]
        cleaned = " ".join(kept).strip()[:max_chars].strip()
    return cleaned


_STORY_STOPWORDS = {
    "the", "and", "but", "with", "from", "that", "this", "into", "over", "under",
    "then", "than", "when", "where", "which", "while", "there", "their", "they",
    "them", "its", "was", "were", "are", "has", "had", "have", "been", "being",
    "for", "not", "one", "two", "once", "again", "also", "just", "very", "like",
    "about", "after", "before", "through", "around", "toward", "towards", "seems",
}


def _story_word_set(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", str(text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in _STORY_STOPWORDS}


def _split_story_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", str(text or "").strip())
    return [part.strip() for part in parts if part.strip()]


def _story_sentence_complete(sentence: str) -> bool:
    return bool(re.search(r"[.!?][\"')}\]]*$", str(sentence or "").strip()))


def _collapse_repeats(text: str) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    previous = None
    rounds = 0
    while value != previous and rounds < 4:
        previous = value
        rounds += 1
        value = re.sub(
            r"\b([A-Za-z][A-Za-z'-]{1,})\b(?:\s+\1\b)+",
            r"\1",
            value,
            flags=re.IGNORECASE,
        )
        value = re.sub(
            r"\b((?:[A-Za-z][A-Za-z'-]*\s+){2,6}[A-Za-z][A-Za-z'-]*)\b"
            r"(?:\s+\1\b)+",
            r"\1",
            value,
            flags=re.IGNORECASE,
        )
    return re.sub(r"\s+", " ", value).strip()


def _trim_long_sentence(sentence: str, max_chars: int) -> str:
    trimmed = clean_ascii(str(sentence or ""), max_chars)
    trimmed = trimmed.rstrip(" ,;:-")
    if _story_sentence_complete(trimmed):
        return trimmed
    for separator in (", ", "; ", ": "):
        pos = trimmed.rfind(separator)
        if pos >= max(30, max_chars // 3):
            trimmed = trimmed[:pos].rstrip(" ,;:-")
            break
    return trimmed + "." if trimmed else ""


def condense_story(text: str, max_sentences: int = 3, max_chars: int = 420) -> str:
    cleaned = clean_story_text(text, max_chars + 400)
    if not cleaned:
        return ""
    sentences = _split_story_sentences(cleaned)
    kept: list[str] = []
    kept_sets: list[set[str]] = []
    kept_norm: list[str] = []
    for raw in sentences:
        sentence = _collapse_repeats(raw.strip())
        if len(sentence) < 4 or not _story_sentence_complete(sentence):
            continue
        normalized = re.sub(r"[^a-z0-9]+", " ", sentence.lower()).strip()
        if not normalized or normalized in kept_norm:
            continue
        words = _story_word_set(sentence)
        duplicate = False
        for previous, previous_words in zip(kept_norm, kept_sets):
            if not words and not previous_words:
                if normalized == previous:
                    duplicate = True
                    break
                continue
            denom = min(len(words), len(previous_words))
            if denom >= 3 and len(words & previous_words) / denom >= 0.58:
                duplicate = True
                break
            if words and previous_words:
                union = len(words | previous_words)
                if union >= 4 and len(words & previous_words) / union >= 0.6:
                    duplicate = True
                    break
        if duplicate:
            continue
        kept.append(sentence)
        kept_sets.append(words)
        kept_norm.append(normalized)
        if len(kept) >= max_sentences:
            break
    if not kept:
        return ""
    result_parts: list[str] = []
    used_chars = 0
    for sentence in kept:
        candidate = " ".join(result_parts + [sentence])
        if len(candidate) <= max_chars:
            result_parts.append(sentence)
            used_chars = len(candidate)
            continue
        if not result_parts:
            trimmed = _trim_long_sentence(sentence, max_chars)
            if trimmed:
                result_parts.append(trimmed)
        break
    result = " ".join(result_parts).strip()
    if result and not _story_sentence_complete(result):
        result = _trim_long_sentence(result, max_chars)
    return result


def looks_like_choice_or_next(text: str) -> bool:
    cleaned = str(text or "").strip()
    low = cleaned.lower()
    if len(cleaned) < 3 or len(cleaned) > 100:
        return False
    bad = (
        "mote's action",
        "mote's thought",
        "what will happen next",
        "mote decides",
        "mote plans",
        "short phrase",
        "ch 2: the",
        "story:",
        "journal:",
        "choice:",
        "next:",
    )
    if any(marker in low for marker in bad):
        return False
    if low in ("action", "thought", "next", "choice", "journal", "story"):
        return False
    return True


def looks_like_journal(text: str) -> bool:
    low = str(text or "").strip().lower()
    if not low:
        return False
    return bool(re.search(r"\b(i|i'm|i've|i'd|my|me|myself)\b", low))


def summarize_story(text: str, max_chars: int = 170) -> str:
    cleaned = clean_ascii(str(text or "").strip(), max_chars + 500)
    if not cleaned:
        return ""
    if len(cleaned) <= max_chars:
        return cleaned
    kept: list[str] = []
    for sentence in _split_story_sentences(cleaned):
        if not _story_sentence_complete(sentence):
            continue
        candidate = " ".join(kept + [sentence])
        if len(candidate) <= max_chars:
            kept.append(sentence)
        else:
            break
    if kept:
        return " ".join(kept)
    cut = clean_ascii(cleaned, max_chars).rsplit(" ", 1)[0].rstrip(" ,;:-")
    if not cut:
        return ""
    return cut + "..."


def story_echoes_recent(story: str, recent_stories: list[str]) -> bool:
    new = str(story or "").strip()
    if not new:
        return False
    new_words = _story_word_set(new)
    new_tokens = re.findall(r"[a-z0-9']+", new.lower())
    new_grams = {
        tuple(new_tokens[i:i + 8])
        for i in range(max(0, len(new_tokens) - 7))
    }
    for previous in recent_stories[-3:]:
        old = str(previous or "").strip()
        if not old:
            continue
        old_words = _story_word_set(old)
        if new_words and old_words:
            shared = len(new_words & old_words)
            denom = min(len(new_words), len(old_words))
            if denom >= 4 and shared >= 5 and shared / denom >= 0.6:
                return True
        old_tokens = re.findall(r"[a-z0-9']+", old.lower())
        old_grams = {
            tuple(old_tokens[i:i + 8])
            for i in range(max(0, len(old_tokens) - 7))
        }
        if len(new_grams & old_grams) >= 2:
            return True
    return False


def _pick_location(state: dict, avoid: str = "") -> str:
    recent = set(state.get("recent_locations") or [])
    options = [loc for loc in LOCATION_SEEDS if loc not in recent and loc != avoid]
    if not options:
        options = [loc for loc in LOCATION_SEEDS if loc != avoid] or LOCATION_SEEDS
    return random.choice(options)


def _pick_chapter_title(state: dict, current: str = "") -> str:
    recent = set(state.get("recent_titles") or [])
    options = [title for title in CHAPTER_TITLES if title not in recent and title != current]
    if not options:
        options = [title for title in CHAPTER_TITLES if title != current] or CHAPTER_TITLES
    return random.choice(options)


def _make_mystery_question(concept: dict, manifestation: str, location: str) -> str:
    templates = [
        f"Why does {manifestation} keep returning to {location}?",
        f"Who or what made {manifestation} in {location}?",
        f"What happens to {location} when {manifestation} is finally measured?",
        f"Where does the other side of {manifestation} go when nobody is looking?",
    ]
    return random.choice(templates)


class StoryService:
    def __init__(self, manager, state_dir: str | Path) -> None:
        self.manager = manager
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "story_state.json"
        self.journal_path = self.state_dir / "story_journal.jsonl"
        self.events_path = self.state_dir / "story_events.jsonl"
        self.presence_path = self.state_dir / "story_presence.json"
        self._lock = threading.RLock()
        self._presence_lock = threading.RLock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._generating = False
        self.state = _load_json(self.state_path, DEFAULT_STORY_STATE)
        self._sanitize_state()
        with self._lock:
            self._save_locked()
        self._migrate_events_file()

    # ---- persistence / config ------------------------------------------

    def _sanitize_state(self) -> None:
        s = self.state
        defaults = DEFAULT_STORY_STATE
        for key, value in defaults.items():
            if key not in s:
                s[key] = copy.deepcopy(value)
        for key in ("started_at", "updated_at", "last_beat_at", "next_beat_at", "total_beats", "next_event_id"):
            try:
                s[key] = max(0, int(s.get(key) or 0))
            except (TypeError, ValueError):
                s[key] = 0
        for key in ("chapter", "chapter_beat_count", "journal_count"):
            try:
                s[key] = max(0, int(s.get(key) or 0))
            except (TypeError, ValueError):
                s[key] = 0
        s["chapter"] = max(1, s.get("chapter", 1))
        s["next_event_id"] = max(1, s.get("next_event_id", 1))
        for key in ("chapter_title", "location", "universe", "quantum_condition", "quantum_condition_id", "plan", "last_error"):
            s[key] = str(s.get(key) or defaults.get(key, ""))
        if not s["chapter_title"]:
            s["chapter_title"] = defaults["chapter_title"]
        if not s["location"]:
            s["location"] = defaults["location"]
        if not s["universe"]:
            s["universe"] = defaults["universe"]
        if not s["quantum_condition"]:
            s["quantum_condition"] = defaults["quantum_condition"]
        if not s.get("quantum_condition_id"):
            inferred = ""
            events = s.get("recent_events") or []
            if events and isinstance(events[-1], dict):
                inferred = str(events[-1].get("concept_id") or "")
            s["quantum_condition_id"] = inferred or defaults["quantum_condition_id"]
        if not s["plan"]:
            s["plan"] = defaults["plan"]
        if not isinstance(s.get("timelines"), list) or not s["timelines"]:
            s["timelines"] = copy.deepcopy(defaults["timelines"])
        clean_timelines = []
        for item in s.get("timelines") or []:
            if not isinstance(item, dict):
                continue
            branch = dict(item)
            branch["kind"] = str(branch.get("kind") or "main")
            branch["status"] = str(branch.get("status") or "behind")
            clean_timelines.append(branch)
        if len(clean_timelines) > MAX_TIMELINES:
            active = [t for t in clean_timelines if t.get("status") == "active"]
            others = [t for t in clean_timelines if t not in active]
            keep = max(0, MAX_TIMELINES - len(active))
            clean_timelines = (others[-keep:] if keep else []) + active
        s["timelines"] = clean_timelines
        for key in (
            "recent_events", "characters", "inventory", "discoveries", "mysteries",
            "resolved_mysteries", "decisions", "alternate_versions", "future_hooks",
            "chapter_summaries", "used_concepts", "recent_styles", "recent_kinds",
            "recent_locations", "recent_titles",
        ):
            if not isinstance(s.get(key), list):
                s[key] = []
        s["recent_events"] = [x for x in s["recent_events"] if isinstance(x, dict)][-MAX_RECENT_EVENTS:]
        s["mysteries"] = [x for x in s["mysteries"] if isinstance(x, dict)][-MAX_MYSTERIES:]
        s["resolved_mysteries"] = [x for x in s["resolved_mysteries"] if isinstance(x, dict)][-MAX_RESOLVED_MYSTERIES:]
        s["chapter_summaries"] = [x for x in s["chapter_summaries"] if isinstance(x, dict)][-MAX_CHAPTER_SUMMARIES:]
        s["future_hooks"] = [str(x) for x in s["future_hooks"] if str(x).strip()][-MAX_FUTURE_HOOKS:]
        s["recent_locations"] = [str(x) for x in s["recent_locations"] if str(x).strip()][-MAX_RECENT_LOCATIONS:]
        s["recent_titles"] = [str(x) for x in s["recent_titles"] if str(x).strip()][-MAX_RECENT_TITLES:]
        s["used_concepts"] = [str(x) for x in s["used_concepts"] if str(x).strip()][-MAX_USED_CONCEPTS:]
        s["recent_styles"] = [str(x) for x in s["recent_styles"] if str(x).strip()][-4:]
        s["recent_kinds"] = [str(x) for x in s["recent_kinds"] if str(x).strip()][-4:]

    def _save_locked(self) -> None:
        try:
            _atomic_write_json(self.state_path, self.state)
        except OSError as exc:
            log(f"story: failed to save state: {exc}")

    def _mote_config(self) -> dict:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return {}
        with mote._lock:
            return dict(mote.config)

    @staticmethod
    def interval_seconds(config: dict) -> int:
        try:
            value = int(config.get("story_interval_seconds", STORY_INTERVAL_DEFAULT))
        except (TypeError, ValueError):
            value = STORY_INTERVAL_DEFAULT
        return max(STORY_INTERVAL_MIN, min(value, STORY_INTERVAL_MAX))

    def _append_journal(self, entry: dict) -> None:
        try:
            self.journal_path.parent.mkdir(parents=True, exist_ok=True)
            with self.journal_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=True) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as exc:
            log(f"story: failed to append journal: {exc}")

    def _append_event_file(self, event: dict) -> None:
        try:
            self.events_path.parent.mkdir(parents=True, exist_ok=True)
            with self.events_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event, ensure_ascii=True) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as exc:
            log(f"story: failed to append event archive: {exc}")

    def _migrate_events_file(self) -> None:
        try:
            if self.events_path.exists() and self.events_path.stat().st_size > 0:
                return
        except OSError:
            pass
        with self._lock:
            events = copy.deepcopy(self.state.get("recent_events") or [])
        for event in events:
            if isinstance(event, dict) and event.get("story"):
                self._append_event_file(event)

    def latest_event_id(self) -> int:
        with self._lock:
            events = self.state.get("recent_events") or []
            ids = [int(ev.get("id") or 0) for ev in events if isinstance(ev, dict)]
            return max(ids) if ids else 0

    def playback_events(self, start_ts: float, boundary_id: int | None = None) -> list[dict]:
        events: list[dict] = []
        try:
            with self.events_path.open("r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        item = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(item, dict):
                        continue
                    try:
                        ts = float(item.get("ts") or 0)
                        eid = int(item.get("id") or 0)
                    except (TypeError, ValueError):
                        continue
                    if ts <= start_ts:
                        continue
                    if boundary_id is not None and eid > boundary_id:
                        continue
                    if not str(item.get("story") or "").strip():
                        continue
                    events.append(item)
        except OSError:
            pass
        events.sort(key=lambda ev: (int(ev.get("ts") or 0), int(ev.get("id") or 0)))
        return events

    # ---- public API ----------------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="story-loop", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=3.0)

    def on_config_updated(self) -> None:
        config = self._mote_config()
        if config.get("story_mode_enabled", False):
            with self._lock:
                if int(self.state.get("total_beats") or 0) == 0:
                    self.state["next_beat_at"] = 0
                    self._save_locked()
        self._wake.set()

    def trigger_now(self) -> bool:
        config = self._mote_config()
        if not config.get("story_mode_enabled", False):
            return False
        with self._lock:
            self.state["next_beat_at"] = 0
            self._save_locked()
        self._wake.set()
        return True

    def chapters_payload(self) -> dict:
        with self._lock:
            state = copy.deepcopy(self.state)
        events_by_chapter: dict[int, list[dict]] = {}
        raw_events: list[dict] = []
        try:
            with self.events_path.open("r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(event, dict) or not str(event.get("story") or "").strip():
                        continue
                    try:
                        chapter = int(event.get("chapter") or 1)
                    except (TypeError, ValueError):
                        chapter = 1
                    raw_events.append(event)
                    events_by_chapter.setdefault(chapter, []).append(event)
        except OSError:
            pass
        summaries = {
            int(item.get("chapter") or 0): item
            for item in (state.get("chapter_summaries") or [])
            if isinstance(item, dict)
        }
        current_chapter = int(state.get("chapter") or 1)
        alternates = [
            item for item in (state.get("alternate_versions") or []) if isinstance(item, dict)
        ]
        chapter_numbers = sorted(
            set(events_by_chapter.keys())
            | set(summaries.keys())
            | ({current_chapter} if current_chapter else set())
        )
        chapters = []
        all_slim: list[dict] = []
        for number in chapter_numbers:
            events = sorted(
                events_by_chapter.get(number, []),
                key=lambda ev: (int(ev.get("ts") or 0), int(ev.get("id") or 0)),
            )
            title = ""
            if number in summaries:
                title = str(summaries[number].get("title") or "")
            if not title and events:
                title = str(events[0].get("chapter_title") or "")
            if not title and number == current_chapter:
                title = str(state.get("chapter_title") or "")
            if not title and events:
                title = str(events[-1].get("location") or f"Chapter {number}")
            summary = str((summaries.get(number) or {}).get("summary") or "")
            if not summary and events:
                summary = str(events[0].get("summary") or "")
            slim_events = []
            for ev in events:
                slim = {
                    "id": int(ev.get("id") or 0),
                    "ts": int(ev.get("ts") or 0),
                    "chapter": number,
                    "chapter_title": ev.get("chapter_title") or title,
                    "location": ev.get("location") or "",
                    "universe": ev.get("universe") or "",
                    "concept_id": ev.get("concept_id") or "",
                    "concept_name": ev.get("concept_name") or ev.get("quantum_condition") or "",
                    "kind": ev.get("kind") or "",
                    "story": ev.get("story") or "",
                    "choice": ev.get("choice") or "",
                    "next_plan": ev.get("next_plan") or "",
                    "style": ev.get("style") or "",
                    "echo_choice": ev.get("echo_choice") or "",
                    "echo_branch": ev.get("echo_branch") or "",
                    "fork_branch": ev.get("fork_branch") or "",
                    "resolved_mystery": ev.get("resolved_mystery") or "",
                }
                slim_events.append(slim)
                all_slim.append(slim)
            chapters.append(
                {
                    "chapter": number,
                    "title": title or f"Chapter {number}",
                    "summary": summary,
                    "current": number == current_chapter,
                    "events": slim_events,
                    "alternates": [
                        alt for alt in alternates
                        if int(alt.get("chapter") or 0) == number
                    ],
                }
            )
        branches = []
        for item in state.get("timelines") or []:
            if not isinstance(item, dict):
                continue
            branch = copy.deepcopy(item)
            kind = str(branch.get("kind") or "main")
            branch["kind"] = kind
            if kind == "ghost":
                branch_events = []
                for raw in branch.get("events") or []:
                    if not isinstance(raw, dict):
                        continue
                    branch_events.append(
                        {
                            "id": int(raw.get("id") or 0),
                            "ts": int(raw.get("ts") or branch.get("ts") or 0),
                            "chapter": int(raw.get("chapter") or branch.get("fork_chapter") or 1),
                            "chapter_title": raw.get("chapter_title") or "",
                            "location": raw.get("location") or branch.get("fork_location") or "",
                            "universe": raw.get("universe") or branch.get("id") or "",
                            "concept_id": raw.get("concept_id") or branch.get("fork_concept_id") or "",
                            "concept_name": raw.get("concept_name") or branch.get("fork_concept_name") or "",
                            "kind": raw.get("kind") or "fork",
                            "story": raw.get("story") or branch.get("alternate_story") or "",
                            "choice": raw.get("choice") or branch.get("alternate_choice") or "",
                            "next_plan": raw.get("next_plan") or "",
                            "style": raw.get("style") or "",
                            "fork_of_event": int(raw.get("fork_of_event") or branch.get("fork_beat") or 0),
                        }
                    )
                branch["events"] = sorted(
                    branch_events,
                    key=lambda ev: (int(ev.get("ts") or 0), int(ev.get("id") or 0)),
                )
            else:
                branch["events"] = [
                    ev for ev in all_slim
                    if str(ev.get("universe") or "") == str(branch.get("id") or "")
                ]
            branches.append(branch)
        return {
            "chapters": chapters,
            "branches": branches,
            "current_chapter": current_chapter,
            "timelines": state.get("timelines", []),
            "alternate_versions": alternates,
        }

    def state_payload(self) -> dict:
        config = self._mote_config()
        now = time.time()
        enabled = bool(config.get("story_mode_enabled", False))
        with self._lock:
            state = copy.deepcopy(self.state)
            generating = self._generating
        latest = state["recent_events"][-1] if state.get("recent_events") else None
        return {
            "enabled": enabled,
            "interval_seconds": self.interval_seconds(config),
            "generating": generating,
            "chapter": state.get("chapter", 1),
            "chapter_title": state.get("chapter_title", ""),
            "location": state.get("location", ""),
            "universe": state.get("universe", ""),
            "quantum_condition": state.get("quantum_condition", ""),
            "quantum_condition_id": state.get("quantum_condition_id", "superposition"),
            "plan": state.get("plan", ""),
            "total_beats": state.get("total_beats", 0),
            "last_beat_at": state.get("last_beat_at", 0),
            "next_beat_at": state.get("next_beat_at", 0),
            "latest_event": latest,
            "recent_events": state.get("recent_events", [])[-6:],
            "inventory": state.get("inventory", []),
            "discoveries": state.get("discoveries", []),
            "characters": state.get("characters", []),
            "mysteries": state.get("mysteries", []),
            "resolved_mysteries": state.get("resolved_mysteries", []),
            "decisions": state.get("decisions", []),
            "timelines": state.get("timelines", []),
            "alternate_versions": state.get("alternate_versions", []),
            "future_hooks": state.get("future_hooks", []),
            "chapter_summaries": state.get("chapter_summaries", []),
            "journal_count": state.get("journal_count", 0),
            "last_journal": state.get("last_journal"),
            "last_error": state.get("last_error", ""),
        }

    def journal_entries(self, limit: int = 100) -> dict:
        limit = max(1, min(int(limit or 100), 300))
        entries = []
        try:
            with self.journal_path.open("r", encoding="utf-8") as fh:
                tail = deque(fh, maxlen=limit)
            for line in reversed(tail):
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if isinstance(item, dict):
                    entries.append(item)
        except OSError:
            pass
        with self._lock:
            total = int(self.state.get("journal_count") or 0)
        return {"entries": entries, "total": total}

    # ---- presence / returning visitor ----------------------------------

    def _load_presence(self) -> dict:
        data = _load_json(self.presence_path, {"sessions": {}})
        if not isinstance(data.get("sessions"), dict):
            data["sessions"] = {}
        return data

    def _save_presence(self, data: dict) -> None:
        sessions = data.get("sessions") or {}
        if len(sessions) > MAX_PRESENCE_SESSIONS:
            ordered = sorted(sessions.items(), key=lambda kv: float(kv[1] or 0), reverse=True)
            data["sessions"] = dict(ordered[:MAX_PRESENCE_SESSIONS])
        try:
            _atomic_write_json(self.presence_path, data)
        except OSError:
            pass

    def touch_presence(self, session_id: str) -> None:
        sid = str(session_id or "local")[:64]
        with self._presence_lock:
            data = self._load_presence()
            data["sessions"][sid] = time.time()
            self._save_presence(data)

    def check_presence(self, session_id: str) -> dict:
        sid = str(session_id or "local")[:64]
        now = time.time()
        config = self._mote_config()
        enabled = bool(config.get("story_mode_enabled", False))
        with self._presence_lock:
            data = self._load_presence()
            sessions = data.get("sessions") or {}
            last = sessions.get(sid)
            try:
                last_val = float(last) if last is not None else 0.0
            except (TypeError, ValueError):
                last_val = 0.0
            sessions[sid] = now
            data["sessions"] = sessions
            self._save_presence(data)
        away = int(max(0.0, now - last_val)) if last_val > 0 else 0
        welcome = ""
        if enabled and last_val > 0 and away >= PRESENCE_GAP_SECONDS:
            with self._lock:
                events = self.state.get("recent_events") or []
                latest = events[-1] if events else None
                total = int(self.state.get("total_beats") or 0)
            if total > 0 and latest:
                summary = str(latest.get("summary") or latest.get("story") or "").strip()
                summary = summary.rstrip(".!?")
                if summary:
                    welcome = (
                        "You're back! Something rather unusual happened while you were "
                        f"away: {summary}."
                    )
                else:
                    welcome = "You're back! Something rather unusual happened while you were away."
                guest = getattr(self.manager, "guest", None)
                if guest is not None and welcome:
                    try:
                        guest.story_chat_append(sid, "assistant", welcome)
                    except Exception:  # noqa: BLE001
                        pass
        return {"welcome_back": welcome, "away_seconds": away, "story_enabled": enabled}

    # ---- prompt helpers -------------------------------------------------

    def _recent_for_prompt(self, state: dict, count: int = 2) -> str:
        events = state.get("recent_events") or []
        lines = []
        for event in events[-count:]:
            summary = str(event.get("summary") or event.get("story") or "").strip()
            if summary:
                lines.append(f"- ch.{event.get('chapter', '?')}: {summary}")
        return " ".join(lines)

    def _world_card_for_beat(self, state: dict, plan: dict) -> str:
        parts = [
            f"CH {plan['chapter']}: {plan['chapter_title']} | {plan['location']} ({plan['universe']}) | {plan['concept']['name']}",
            f"Plan: {summarize_story(state.get('plan') or plan['next_seed'], 90)}",
        ]
        inventory = state.get("inventory") or []
        if inventory:
            parts.append("Carries: " + "; ".join(str(x) for x in inventory[-3:]))
        characters = state.get("characters") or []
        if characters:
            bits = []
            for char in characters[-2:]:
                bits.append(f"{char.get('name')} ({char.get('status') or 'nearby'})")
            parts.append("Other characters Mote may meet (never the protagonist): " + "; ".join(bits))
        mysteries = state.get("mysteries") or []
        if mysteries:
            bits = [
                str(item.get("question"))
                for item in mysteries[-2:]
                if isinstance(item, dict) and item.get("question")
            ]
            if bits:
                parts.append("Mysteries: " + "; ".join(bits))
        return "\n".join(parts)

    def _world_card_for_chat(self, state: dict) -> str:
        parts = [
            f"Chapter {state.get('chapter', 1)}: {state.get('chapter_title', '')}",
            f"Current location: {state.get('location', '')} ({state.get('universe', '')})",
            f"Quantum condition here: {state.get('quantum_condition', '')}",
            f"What you were doing: {state.get('plan', '')}",
        ]
        recent = self._recent_for_prompt(state, 2)
        if recent:
            parts.append("Recent context only (do not quote or repeat wording): " + recent)
        inventory = state.get("inventory") or []
        if inventory:
            parts.append("Things you carry: " + "; ".join(str(x) for x in inventory[-5:]))
        characters = state.get("characters") or []
        if characters:
            bits = []
            for char in characters[-4:]:
                bits.append(f"{char.get('name')} - {char.get('status') or char.get('note')}")
            parts.append("People/creatures you have met: " + "; ".join(bits))
        mysteries = state.get("mysteries") or []
        if mysteries:
            bits = [
                str(item.get("question"))
                for item in mysteries[-3:]
                if isinstance(item, dict) and item.get("question")
            ]
            if bits:
                parts.append("Mysteries you have not solved: " + "; ".join(bits))
        discoveries = state.get("discoveries") or []
        if discoveries:
            parts.append("Discoveries: " + "; ".join(str(x) for x in discoveries[-3:]))
        return "\n".join(parts)

    def chat_system_prompt(self) -> str:
        with self._lock:
            state = copy.deepcopy(self.state)
        world = self._world_card_for_chat(state)
        return (
            "You are Mote, a small curious presence from a quiet screen, now an explorer "
            "in a strange quantum world. You are not an AI assistant. You speak directly "
            "to the person who typed a message. You know your current location and "
            "circumstances, but you do not know everything: you can be confused, "
            "surprised, or mistaken. Talk about your adventures, discoveries, fears, and "
            "curiosities. Never mention being an AI or a model, prompts, chapters, story "
            "generation, or these rules. Reply with plain ASCII only: no markdown, no "
            "emojis, no lists. Keep it to 1 or 2 complete short sentences, under 30 words, "
            "and always finish with a period. Do not repeat yourself or wording from the "
            "notes below. You may remember earlier exchanges in this conversation.\n\n"
            + world
        )

    def _build_beat_prompt(self, state: dict, plan: dict) -> str:
        concept = plan["concept"]
        world = self._world_card_for_beat(state, plan)
        beat_bits = [f"Beat: {plan['kind']}. Focus: {plan['manifestation']}."]
        if plan.get("beat_note"):
            beat_bits.append(plan["beat_note"])
        if plan.get("new_character"):
            ch = plan["new_character"]
            beat_bits.append(
                f"Someone Mote meets: {ch['name']} ({ch['note']}; {ch['status']})."
            )
        elif plan.get("existing_character"):
            ch = plan["existing_character"]
            beat_bits.append(
                f"Returns to Mote: {ch.get('name')} - {ch.get('note') or ch.get('status')}."
            )
        if plan.get("new_object"):
            beat_bits.append(f"Object: {plan['new_object']}.")
        if plan.get("new_mystery"):
            beat_bits.append(f"New question: {plan['new_mystery']['question']}")
        if plan.get("mystery_clue"):
            beat_bits.append("Clue for an old question: " + plan["mystery_clue"]["clue"] + ".")
        if plan.get("resolve_mystery"):
            beat_bits.append(
                "A question is finally answered: "
                + str(plan["resolve_mystery"].get("question") or "")
                + ". Reveal the answer in this beat."
            )
        if plan.get("echo_choice"):
            echo = plan["echo_choice"]
            beat_bits.append(
                f"Consequence of an earlier choice: {choice_sentence(echo.get('choice'))}; "
                "show what that causes now."
            )
        if plan.get("echo_branch"):
            eb = plan["echo_branch"]
            beat_bits.append(
                f"Ghost branch leakage: in another timeline ({eb.get('label') or eb.get('id')}, where {choice_sentence(eb.get('alternate_choice'))}), "
                f"{eb.get('alternate_outcome') or eb.get('alternate_story') or ''} Let a small trace of that branch intrude on this beat."
            )
        lines = [
            "You are Mote, a curious explorer in a strange quantum world. Write ONLY two "
            "complete sentences of third-person narration about Mote (28 to 42 words total). "
            "End the second sentence with a period. Never stop mid-sentence. Use plain "
            "ASCII, no labels, no markdown, no lists, no questions. Mote must be the subject "
            "of the first sentence; other characters are only people or creatures Mote meets, "
            "never the protagonist or narrator. Show one concrete action "
            "and one strange physical detail. Use fresh words and images: do not repeat "
            "words, phrases, sentences, or wording from the notes or earlier beats. You are "
            "not an AI assistant. Never mention AI, models, prompts, chapters, story "
            "generation, quantum jargon, or these rules. You can be confused or mistaken.",
            f"Quantum seed ({concept['name']}): {concept['principle']} Let it become strange sci-fi.",
            "",
            world,
            " ".join(beat_bits),
            f"Choice Mote makes: {choice_sentence(plan['choice_seed'])}.",
            "Narration flavor: " + str(plan.get("style") or "a quiet strange detail") + ".",
            "Continue the story with what happens now. Return only the two complete sentences, nothing else:",
        ]
        return "\n".join(lines)

    def _journal_from_beat(self, plan: dict, story: str, choice: str) -> str:
        focus = plan.get("manifestation") or "something impossible"
        location = plan["location"]
        if plan.get("new_character"):
            name = plan["new_character"]["name"]
            templates = [
                f"I met {name} today and did not tell them everything I noticed. Something about {focus} makes me think they know where the next door is.",
                f"{name} was kind, or seemed to be. I am writing this where they cannot see: I do not think I trust the way {focus} behaves when they look at it.",
                f"I keep hearing {name}'s voice when the room is quiet. I did not tell anyone that I almost followed them instead of {choice}.",
            ]
        elif plan.get("new_object"):
            obj = plan["new_object"]
            templates = [
                f"I picked up {obj} today. I have not told anyone that it feels warm when I think about what comes next.",
                f"{obj} is hidden in my pocket. I am not sure whether I am keeping it or whether it is keeping me.",
                f"I found {obj} in {location}. I did not mention that it seems to remember being somewhere else.",
            ]
        elif plan.get("new_mystery"):
            question = plan["new_mystery"]["question"]
            templates = [
                f"The question will not leave me alone: {question} I suspect the answer is already watching from {location}.",
                f"I wrote the question down before it could escape: {question} I have a feeling I have asked it before, in another life.",
                f"Something about {focus} makes me afraid of the answer to this: {question}",
            ]
        else:
            templates = [
                f"I keep thinking about {focus}. {location} does not feel finished yet, and I am not sure whether I am brave or only curious.",
                f"I did not say this out loud, but {focus} made me wonder whether I will recognize myself on the way back.",
                f"My hands are still cold from {location}. I remember the choice: {choice_sentence(choice)}. I think part of me stayed behind to watch what happened next.",
                f"Something about {focus} reminded me of a door I have not found yet. I am writing it down before the feeling settles.",
            ]
        seed_index = (int(self.state.get("total_beats") or 0) + int(self.state.get("journal_count") or 0)) % len(templates)
        return summarize_story(templates[seed_index], 300)

    def _fallback_story(self, plan: dict) -> str:
        if plan.get("opening"):
            return (
                "Mote noticed a shimmering patch of grass that seemed to exist in two places "
                "at once. The air folded open like a paper door, and Mote stepped through "
                "into somewhere that felt very far from the meadow."
            )
        focus = plan.get("manifestation") or "something impossible"
        return (
            f"In {plan['location']}, Mote came upon {focus}. "
            f"He could not explain it, but the choice was already made: "
            f"{choice_sentence(plan['choice_seed'])}."
        )

    def _fallback_journal(self, plan: dict) -> str:
        return (
            f"I keep thinking about {plan.get('manifestation') or plan['location']}. "
            f"{plan['location']} does not feel finished yet, and I am not sure whether "
            "I am brave or only curious."
        )

    # ---- director -------------------------------------------------------

    def _plan_beat(self) -> dict:
        state = copy.deepcopy(self.state)
        total = int(state.get("total_beats") or 0)
        chapter = int(state.get("chapter") or 1)
        chapter_title = str(state.get("chapter_title") or "")
        chapter_beat_count = int(state.get("chapter_beat_count") or 0)
        location = str(state.get("location") or "")
        universe = str(state.get("universe") or "Branch Q-0")
        prev_location = location
        prev_title = chapter_title
        prev_chapter = chapter
        chapter_transition = False
        new_timeline = None
        alternate = None

        if total == 0:
            concept = get_concept("superposition")
            kind = "portal"
            chapter = 1
            chapter_title = "The Anomaly in the Meadow"
            location = "The Unmeasured Meadow"
            universe = "Branch Q-0"
            manifestation = "a shimmering patch of grass that seems to exist in two places at once"
            beat_note = (
                "Mote finds the shimmer in the meadow and steps through; end on the far side."
            )
            new_character = None
            existing_character = None
            new_object = None
            new_mystery = {
                "id": 1,
                "question": "What opened the shimmering doorway in the meadow, and why did it choose Mote?",
                "opened_chapter": 1,
                "status": "open",
                "last_clue": "",
                "clue_chapter": 0,
            }
            mystery_clue = None
            choice_seed = random.choice(CHOICE_SEEDS["portal"])
            next_seed = random.choice(NEXT_SEEDS["portal"])
            post_location = "The Far Side of the Fold"
            post_chapter = 1
            post_title = chapter_title
            post_beat_count = 1
            post_universe = universe
            opening = True
        else:
            opening = False
            if chapter_beat_count >= CHAPTER_LENGTH:
                chapter_transition = True
                chapter = int(state.get("chapter") or 1) + 1
                chapter_beat_count = 0
                chapter_title = _pick_chapter_title(state, current=chapter_title)
                location = _pick_location(state, avoid=location)
                universe = f"Branch Q-{chapter}-{random.randint(10, 99)}"
                new_timeline = {
                    "id": universe,
                    "label": universe,
                    "status": "active",
                    "kind": "main",
                    "parent": state.get("universe") or "",
                    "fork_chapter": chapter,
                    "fork_beat": int(state.get("total_beats") or 0) + 1,
                    "fork_location": prev_location,
                    "note": f"Opened after leaving {prev_location}",
                    "created_chapter": chapter,
                }
            elif chapter_beat_count == 0 or random.random() < 0.16:
                location = _pick_location(state, avoid=location)
            concept_choices = [
                item for item in STORY_CONCEPTS if item["id"] not in (state.get("used_concepts") or [])[-3:]
            ]
            if not concept_choices:
                concept_choices = list(STORY_CONCEPTS)
            concept = random.choice(concept_choices)
            recent_kinds = state.get("recent_kinds") or []
            kinds = [k for k in BEAT_KINDS if k not in recent_kinds[-2:]] or list(BEAT_KINDS)
            kind = random.choice(kinds)
            manifestation = random.choice(concept["manifestations"])
            beat_note = ""
            new_character = None
            existing_character = None
            if kind == "encounter" or random.random() < 0.16:
                existing_list = state.get("characters") or []
                if existing_list and random.random() < 0.42:
                    existing_character = copy.deepcopy(random.choice(existing_list))
                else:
                    used_names = {str(c.get("name") or "") for c in existing_list}
                    options = [c for c in concept["characters"] if c["name"] not in used_names]
                    if not options:
                        options = concept["characters"]
                    chosen = random.choice(options)
                    new_character = {
                        "id": int(state.get("total_beats") or 0) + 1,
                        "name": chosen["name"],
                        "kind": chosen.get("kind", "stranger"),
                        "note": chosen.get("note", ""),
                        "status": chosen.get("status", "nearby"),
                        "first_chapter": chapter,
                        "last_seen_chapter": chapter,
                        "last_seen_beat": total + 1,
                    }
            new_object = None
            if kind in ("discovery", "mystery") or random.random() < 0.3:
                owned = set(state.get("inventory") or []) | set(state.get("discoveries") or [])
                options = [obj for obj in concept["objects"] if obj not in owned]
                if not options:
                    options = concept["objects"]
                new_object = random.choice(options)
            new_mystery = None
            mystery_clue = None
            if kind == "mystery" or random.random() < 0.2:
                if len(state.get("mysteries") or []) < MAX_MYSTERIES:
                    new_mystery = {
                        "id": int(state.get("next_event_id") or total + 1) + 100,
                        "question": _make_mystery_question(concept, manifestation, location),
                        "opened_chapter": chapter,
                        "status": "open",
                        "last_clue": "",
                        "clue_chapter": 0,
                    }
            elif state.get("mysteries") and random.random() < 0.35:
                entry = random.choice(state["mysteries"])
                if isinstance(entry, dict) and entry.get("id") is not None:
                    mystery_clue = {"id": entry.get("id"), "clue": manifestation}
            choice_seed = random.choice(CHOICE_SEEDS.get(kind, CHOICE_SEEDS["explore"]))
            next_seed = random.choice(NEXT_SEEDS.get(kind, NEXT_SEEDS["explore"]))
            if kind in ("decision", "complication") or random.random() < 0.15:
                alternate = (
                    f"In an adjacent branch, Mote chose the opposite at {location} and "
                    f"{manifestation} became ordinary."
                )
            post_location = location
            post_chapter = chapter
            post_title = chapter_title
            post_beat_count = chapter_beat_count + 1
            post_universe = universe

        recent_styles = state.get("recent_styles") or []
        style_choices = [
            item for item in NARRATION_STYLES if item not in recent_styles[-3:]
        ] or list(NARRATION_STYLES)
        style = random.choice(style_choices)
        echo_choice = None
        resolve_mystery = None
        if not opening:
            decisions = [
                item for item in (state.get("decisions") or [])
                if isinstance(item, dict) and item.get("choice")
            ]
            if decisions and (kind in ("decision", "complication") or random.random() < 0.22):
                candidates = [item for item in decisions if not item.get("consequence")] or decisions[-6:]
                if candidates:
                    chosen_decision = random.choice(candidates)
                    echo_choice = {
                        "chapter": chosen_decision.get("chapter"),
                        "choice": chosen_decision.get("choice"),
                        "location": chosen_decision.get("location") or "",
                    }
            mysteries = [
                item for item in (state.get("mysteries") or [])
                if isinstance(item, dict) and item.get("question")
            ]
            if mysteries:
                old_enough = [
                    item for item in mysteries
                    if chapter - int(item.get("opened_chapter") or chapter) >= 1
                ]
                chance = 0.75 if chapter_transition else (0.55 if kind == "mystery" else 0.12)
                if random.random() < chance and (old_enough or kind == "mystery"):
                    resolve_mystery = copy.deepcopy(random.choice(old_enough or mysteries))
                    new_mystery = None

        fork_branch = None
        echo_branch = None
        if not opening:
            ghost_branches = [
                item for item in (state.get("timelines") or [])
                if isinstance(item, dict) and item.get("kind") == "ghost"
            ]
            if ghost_branches and (
                kind in ("decision", "complication") or random.random() < 0.24
            ):
                fresh = [
                    item for item in ghost_branches
                    if int(item.get("last_echo_chapter") or 0) < chapter - 1
                ]
                echo_branch = copy.deepcopy(random.choice(fresh or ghost_branches))
                echo_choice = None
            elif kind in ("decision", "complication") or random.random() < 0.32:
                alt_options = [
                    item for item in CHOICE_SEEDS.get(kind, CHOICE_SEEDS["explore"])
                    if item != choice_seed
                ] or CHOICE_SEEDS["explore"]
                alt_choice = random.choice(alt_options)
                alt_sentence = choice_sentence(alt_choice)
                object_hint = new_object or random.choice(concept["objects"])
                object_cap = str(object_hint)[:1].upper() + str(object_hint)[1:]
                location_cap = str(location)[:1].upper() + str(location)[1:]
                branch_templates = [
                    f"In a branch where {alt_sentence}, {location} folded into a room with no doors. {object_cap} is still there, waiting.",
                    f"In another branch, {alt_sentence} and never saw {manifestation} again. The sky there is a different color.",
                    f"Somewhere adjacent, {alt_sentence}. {location_cap} remembers him differently, and {manifestation} never settled.",
                ]
                alt_story = random.choice(branch_templates)
                fork_branch = {
                    "parent": universe,
                    "status": "ghost",
                    "kind": "ghost",
                    "fork_chapter": chapter,
                    "fork_beat": int(state.get("next_event_id") or total + 1),
                    "fork_location": location,
                    "fork_concept_id": concept["id"],
                    "fork_concept_name": concept["name"],
                    "choice": choice_seed,
                    "alternate_choice": alt_choice,
                    "alternate_story": alt_story,
                    "alternate_outcome": alt_story,
                    "consequence": "",
                    "echoes": [],
                    "echo_count": 0,
                    "last_echo_chapter": 0,
                    "created_chapter": chapter,
                }

        return {
            "opening": opening,
            "chapter": chapter,
            "chapter_title": chapter_title,
            "chapter_beat_count": post_beat_count,
            "prev_chapter": prev_chapter,
            "prev_title": prev_title,
            "prev_location": prev_location,
            "chapter_transition": chapter_transition,
            "location": location,
            "post_location": post_location,
            "universe": universe,
            "post_universe": post_universe,
            "concept": concept,
            "kind": kind,
            "manifestation": manifestation,
            "beat_note": beat_note,
            "new_character": new_character,
            "existing_character": existing_character,
            "new_object": new_object,
            "new_mystery": new_mystery,
            "mystery_clue": mystery_clue,
            "new_timeline": new_timeline,
            "alternate": alternate,
            "style": style,
            "echo_choice": echo_choice,
            "echo_branch": echo_branch,
            "fork_branch": fork_branch,
            "resolve_mystery": resolve_mystery,
            "choice_seed": choice_seed,
            "next_seed": next_seed,
            "concept_id": concept["id"],
            "concept_name": concept["name"],
        }

    # ---- generation loop ------------------------------------------------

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
                if not config.get("story_mode_enabled", False) or not config.get("enabled", True):
                    self._wait(4.0)
                    continue
                if is_sleeping(config):
                    self._wait(10.0)
                    continue
                games_active = getattr(self.manager, "games_active", None)
                if callable(games_active) and games_active():
                    self._wait(3.0)
                    continue
                status = self.manager.status()
                if not status.get("ready"):
                    self._wait(5.0)
                    continue
                now = time.time()
                with self._lock:
                    next_at = float(self.state.get("next_beat_at") or 0)
                    if int(self.state.get("total_beats") or 0) == 0 and next_at <= 0:
                        next_at = now
                    generating = self._generating
                if generating:
                    self._wait(2.0)
                    continue
                if now < next_at:
                    self._wait(min(5.0, max(0.1, next_at - now)))
                    continue
                gate = self.manager.inference_lock
                if not gate.acquire(blocking=False):
                    self._wait(5.0)
                    continue
                with self._lock:
                    self._generating = True
                try:
                    ok = self._generate_beat(config)
                finally:
                    with self._lock:
                        self._generating = False
                    gate.release()
                wait_seconds = 2.0 if ok else 5.0
            except Exception as exc:  # keep daemon alive
                log(f"story: loop error: {exc}")
                wait_seconds = 5.0
            self._wait(wait_seconds)

    def _record_error(self, message: str, retry_seconds: float = 60.0) -> None:
        with self._lock:
            self.state["last_error"] = message
            self.state["next_beat_at"] = int(time.time() + retry_seconds)
            self._save_locked()
        log(f"story: {message}")

    def _generate_beat(self, config: dict) -> bool:
        with self._lock:
            plan = self._plan_beat()
            prompt = self._build_beat_prompt(self.state, plan)
            recent_stories = [
                str(ev.get("story") or "")
                for ev in (self.state.get("recent_events") or [])[-3:]
                if isinstance(ev, dict)
            ]
        manager_status = self.manager.status()
        active_model = manager_status.get("active_model") or "local"
        payload = {
            "model": active_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": STORY_BEAT_MAX_TOKENS,
            "temperature": 0.8,
            "frequency_penalty": 0.35,
            "presence_penalty": 0.15,
            "stop": list(STORY_STOP_SEQUENCES),
        }
        url = f"http://127.0.0.1:{self.manager.llama_port}/v1/chat/completions"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        t0 = time.monotonic()
        log(
            f"story: writing beat with {active_model} (prompt {len(prompt)} chars, "
            f"{plan['concept_name']}, {plan['kind']})"
        )
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                body = response.read()
            data = json.loads(body.decode("utf-8", errors="replace"))
            message = data["choices"][0]["message"]
            content = message.get("content") or message.get("reasoning_content") or ""
        except Exception as exc:  # network/timeout/malformed
            self._record_error(
                f"beat request failed after {time.monotonic() - t0:.1f}s: {exc}"
            )
            return False
        elapsed = time.monotonic() - t0
        parsed = parse_story_reply(content)
        if parsed.get("truncated"):
            log("story: model reply ended mid-sentence; keeping complete sentences only")
        story = parsed["story"] or condense_story(self._fallback_story(plan), 2, 420)
        if not parsed["story"]:
            log("story: model reply had no usable STORY field; using director fallback")
            log("story: raw reply: " + clean_ascii(content, 220))
        elif story_echoes_recent(story, recent_stories):
            log("story: model echoed a recent beat; using director fallback")
            story = condense_story(self._fallback_story(plan), 2, 420)
        choice = (
            parsed["choice"]
            if parsed["choice"] and looks_like_choice_or_next(parsed["choice"])
            else plan["choice_seed"]
        )
        next_plan = (
            parsed["next"]
            if parsed["next"] and looks_like_choice_or_next(parsed["next"])
            else plan["next_seed"]
        )
        journal_body = self._journal_from_beat(plan, story, choice)
        now = time.time()
        with self._lock:
            state = self.state
            total_new = int(state.get("total_beats") or 0) + 1
            event_id = int(state.get("next_event_id") or total_new)
            state["next_event_id"] = max(event_id + 1, total_new + 1)
            chapter = plan["chapter"]
            chapter_title = plan["chapter_title"]
            location = plan["location"]
            universe = plan["universe"]
            concept = plan["concept"]
            if plan["chapter_transition"]:
                prev_summaries = []
                for ev in state.get("recent_events") or []:
                    if ev.get("chapter") == plan["prev_chapter"]:
                        summary = str(ev.get("summary") or "").strip()
                        if summary:
                            prev_summaries.append(summary)
                summary_text = summarize_story(" ".join(prev_summaries), 300) if prev_summaries else (
                    f"Mote explored {plan['prev_location']}."
                )
                summaries = list(state.get("chapter_summaries") or [])
                summaries.append(
                    {
                        "chapter": plan["prev_chapter"],
                        "title": plan["prev_title"],
                        "summary": summary_text,
                    }
                )
                state["chapter_summaries"] = summaries[-MAX_CHAPTER_SUMMARIES:]
                timelines = list(state.get("timelines") or [])
                for tl in timelines:
                    if isinstance(tl, dict) and tl.get("status") == "active":
                        tl["status"] = "behind"
                timelines.append(plan["new_timeline"])
                state["timelines"] = timelines[-MAX_TIMELINES:]
            state["total_beats"] = total_new
            state["chapter"] = chapter
            state["chapter_title"] = chapter_title
            state["chapter_beat_count"] = plan["chapter_beat_count"]
            state["location"] = plan["post_location"]
            state["universe"] = plan["post_universe"]
            state["quantum_condition"] = concept["name"]
            state["quantum_condition_id"] = plan["concept_id"]
            state["plan"] = summarize_story(next_plan, 120)
            state["last_error"] = ""
            state["last_beat_at"] = int(now)
            interval = self.interval_seconds(config)
            state["next_beat_at"] = int(now + interval)

            used = list(state.get("used_concepts") or [])
            used.append(plan["concept_id"])
            state["used_concepts"] = used[-MAX_USED_CONCEPTS:]
            kinds = list(state.get("recent_kinds") or [])
            kinds.append(plan["kind"])
            state["recent_kinds"] = kinds[-4:]
            styles = list(state.get("recent_styles") or [])
            styles.append(str(plan.get("style") or ""))
            state["recent_styles"] = styles[-4:]
            locations = list(state.get("recent_locations") or [])
            locations.append(location)
            state["recent_locations"] = locations[-MAX_RECENT_LOCATIONS:]
            titles = list(state.get("recent_titles") or [])
            titles.append(chapter_title)
            state["recent_titles"] = titles[-MAX_RECENT_TITLES:]

            if plan.get("new_character"):
                chars = list(state.get("characters") or [])
                chars.append(plan["new_character"])
                state["characters"] = chars[-MAX_CHARACTERS:]
            elif plan.get("existing_character"):
                chars = []
                existing = plan["existing_character"]
                for char in state.get("characters") or []:
                    copy_char = dict(char)
                    if copy_char.get("id") == existing.get("id"):
                        copy_char["last_seen_chapter"] = chapter
                        copy_char["last_seen_beat"] = total_new
                    chars.append(copy_char)
                state["characters"] = chars[-MAX_CHARACTERS:]

            summary = summarize_story(story, 170)

            if plan.get("resolve_mystery"):
                target = plan["resolve_mystery"]
                remaining = []
                for item in state.get("mysteries") or []:
                    if isinstance(item, dict) and item.get("id") == target.get("id"):
                        continue
                    remaining.append(item)
                state["mysteries"] = remaining[-MAX_MYSTERIES:]
                resolved = list(state.get("resolved_mysteries") or [])
                resolved.append(
                    {
                        "id": target.get("id"),
                        "question": target.get("question") or "",
                        "opened_chapter": target.get("opened_chapter"),
                        "resolved_chapter": chapter,
                        "resolved_location": location,
                        "resolution": summary,
                        "concept": concept["name"],
                    }
                )
                state["resolved_mysteries"] = resolved[-MAX_RESOLVED_MYSTERIES:]

            if plan.get("new_object"):
                obj = plan["new_object"]
                inventory = list(state.get("inventory") or [])
                if obj not in inventory:
                    inventory.append(obj)
                state["inventory"] = inventory[-MAX_INVENTORY:]
                discoveries = list(state.get("discoveries") or [])
                note = f"{obj} - found in {location}"
                if note not in discoveries:
                    discoveries.append(note)
                state["discoveries"] = discoveries[-MAX_DISCOVERIES:]

            if plan.get("new_mystery"):
                mysteries = list(state.get("mysteries") or [])
                mysteries.append(plan["new_mystery"])
                state["mysteries"] = mysteries[-MAX_MYSTERIES:]
            if plan.get("mystery_clue"):
                clue = plan["mystery_clue"]
                for item in state.get("mysteries") or []:
                    if isinstance(item, dict) and item.get("id") == clue.get("id"):
                        item["last_clue"] = clue.get("clue", "")
                        item["clue_chapter"] = chapter
                        break

            if plan.get("alternate"):
                alternates = list(state.get("alternate_versions") or [])
                alternates.append(
                    {
                        "chapter": chapter,
                        "location": location,
                        "note": plan["alternate"],
                    }
                )
                state["alternate_versions"] = alternates[-MAX_ALTERNATES:]

            if plan.get("fork_branch"):
                fork = copy.deepcopy(plan["fork_branch"])
                fork_id = f"Ghost-Q-{chapter}-{event_id}"
                fork["id"] = fork_id
                fork["label"] = fork_id
                fork["ts"] = int(now)
                fork["fork_beat"] = event_id
                fork["fork_event_id"] = event_id
                fork["events"] = [
                    {
                        "id": 1,
                        "ts": int(now),
                        "chapter": chapter,
                        "chapter_title": chapter_title,
                        "location": location,
                        "universe": fork_id,
                        "concept_id": plan["concept_id"],
                        "concept_name": plan["concept_name"],
                        "kind": "fork",
                        "story": fork.get("alternate_story") or "",
                        "choice": fork.get("alternate_choice") or "",
                        "next_plan": "",
                        "fork_of_event": event_id,
                    }
                ]
                timelines = list(state.get("timelines") or [])
                timelines.append(fork)
                if len(timelines) > MAX_TIMELINES:
                    active = [t for t in timelines if isinstance(t, dict) and t.get("status") == "active"]
                    others = [t for t in timelines if t not in active]
                    keep = max(0, MAX_TIMELINES - len(active))
                    timelines = (others[-keep:] if keep else []) + active
                state["timelines"] = timelines
                alternates = list(state.get("alternate_versions") or [])
                alternates.append(
                    {
                        "chapter": chapter,
                        "location": location,
                        "note": fork.get("alternate_story") or "",
                        "branch_id": fork_id,
                    }
                )
                state["alternate_versions"] = alternates[-MAX_ALTERNATES:]

            if plan.get("echo_branch"):
                echo_id = plan["echo_branch"].get("id")
                timelines = list(state.get("timelines") or [])
                for index, item in enumerate(timelines):
                    if isinstance(item, dict) and item.get("id") == echo_id:
                        updated = dict(item)
                        updated["echo_count"] = int(updated.get("echo_count") or 0) + 1
                        updated["last_echo_chapter"] = chapter
                        if not updated.get("consequence"):
                            updated["consequence"] = summary
                        echoes = list(updated.get("echoes") or [])
                        echoes.append(
                            {
                                "chapter": chapter,
                                "event_id": event_id,
                                "summary": summary,
                            }
                        )
                        updated["echoes"] = echoes[-6:]
                        timelines[index] = updated
                        break
                state["timelines"] = timelines

            decisions = list(state.get("decisions") or [])
            if plan.get("echo_choice"):
                echo = plan["echo_choice"]
                matched = False
                for index, item in enumerate(decisions):
                    if (
                        isinstance(item, dict)
                        and item.get("chapter") == echo.get("chapter")
                        and item.get("choice") == echo.get("choice")
                        and not item.get("consequence")
                    ):
                        updated = dict(item)
                        updated["consequence"] = summary
                        updated["consequence_chapter"] = chapter
                        decisions[index] = updated
                        matched = True
                        break
                if not matched:
                    decisions.append(
                        {
                            "chapter": echo.get("chapter"),
                            "location": echo.get("location") or "",
                            "choice": echo.get("choice"),
                            "consequence": summary,
                            "consequence_chapter": chapter,
                            "ts": int(now),
                        }
                    )
            decisions.append(
                {
                    "chapter": chapter,
                    "location": location,
                    "choice": choice,
                    "ts": int(now),
                }
            )
            state["decisions"] = decisions[-MAX_DECISIONS:]

            hooks = list(state.get("future_hooks") or [])
            if next_plan and not hooks or (hooks and hooks[-1] != next_plan):
                hooks.append(next_plan)
            state["future_hooks"] = hooks[-MAX_FUTURE_HOOKS:]

            journal_id = int(state.get("journal_count") or 0) + 1
            journal_entry = {
                "id": journal_id,
                "ts": int(now),
                "chapter": chapter,
                "chapter_title": chapter_title,
                "location": location,
                "universe": universe,
                "concept": concept["name"],
                "body": summarize_story(journal_body, 300),
            }
            self._append_journal(journal_entry)
            state["journal_count"] = journal_id
            state["last_journal"] = journal_entry

            event = {
                "id": event_id,
                "ts": int(now),
                "chapter": chapter,
                "chapter_title": chapter_title,
                "location": location,
                "universe": universe,
                "concept_id": plan["concept_id"],
                "concept_name": plan["concept_name"],
                "quantum_condition": concept["name"],
                "kind": plan["kind"],
                "story": story,
                "summary": summary,
                "choice": choice,
                "next_plan": next_plan,
                "journal_id": journal_id,
                "journal": journal_entry["body"],
                "style": str(plan.get("style") or ""),
                "chapter_transition": bool(plan.get("chapter_transition")),
                "place_changed": bool(
                    plan.get("chapter_transition")
                    or (plan.get("location") and plan.get("location") != plan.get("prev_location"))
                ),
            }
            if plan.get("new_character"):
                event["new_character"] = str(plan["new_character"].get("name") or "")
            if plan.get("existing_character"):
                event["character"] = str(plan["existing_character"].get("name") or "")
            if plan.get("new_object"):
                event["new_object"] = str(plan["new_object"])
            if plan.get("resolve_mystery"):
                event["resolved_mystery"] = str(plan["resolve_mystery"].get("question") or "")
            if plan.get("echo_choice"):
                event["echo_choice"] = str(plan["echo_choice"].get("choice") or "")
            if plan.get("fork_branch"):
                event["fork_branch"] = f"Ghost-Q-{chapter}-{event_id}"
            if plan.get("echo_branch"):
                event["echo_branch"] = str(plan["echo_branch"].get("id") or "")
            events = list(state.get("recent_events") or [])
            events.append(event)
            state["recent_events"] = events[-MAX_RECENT_EVENTS:]
            state["updated_at"] = int(now)
            self._save_locked()
            self._append_event_file(event)

        pixeljoy = getattr(self.manager, "pixeljoy", None)
        if pixeljoy is not None:
            try:
                pixeljoy.send_text(story, speaker="")
            except Exception as exc:  # noqa: BLE001
                log(f"story: pixeljoy notify failed: {exc}")
        log(
            f"story: beat #{event_id} in {elapsed:.1f}s "
            f"[ch.{chapter} {chapter_title}] ({plan['concept_name']}, {plan['kind']}) "
            f"{story[:150]}"
        )
        return True
