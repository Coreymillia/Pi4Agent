"""Manual playback for Mote's story / thought stream.

Playback returns messages generated since the last time the user pressed
Playback (oldest -> newest), up to a snapshot boundary captured at click time.
Messages keep generating in the background; playback holds its snapshot and
after finishing the normal live stream resumes.

If the last Playback click was more than PLAYBACK_MAX_LOOKBACK_SECONDS ago (or
there has never been one), playback starts at the beginning of the current
local day instead.
"""

from __future__ import annotations

import copy
import threading
import time
from datetime import datetime
from pathlib import Path

try:
    from mote import _atomic_write_json, _load_json, log
except ImportError:  # imported as app.playback
    from .mote import _atomic_write_json, _load_json, log

PLAYBACK_MAX_LOOKBACK_SECONDS = 12 * 3600
MAX_PLAYBACK_EVENTS = 500


class PlaybackService:
    def __init__(self, manager, state_dir: str | Path) -> None:
        self.manager = manager
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "playback_state.json"
        self._lock = threading.RLock()
        self.state = _load_json(self.state_path, {"modes": {}})
        if not isinstance(self.state.get("modes"), dict):
            self.state = {"modes": {}}

    def _mote_config(self) -> dict:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return {}
        with mote._lock:
            return dict(mote.config)

    @staticmethod
    def _local_day_start(now: float) -> float:
        local = datetime.fromtimestamp(now).astimezone()
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        return start.timestamp()

    def _save_locked(self) -> None:
        try:
            _atomic_write_json(self.state_path, self.state)
        except OSError as exc:
            log(f"playback: failed to save state: {exc}")

    def _story_events(self, story, start_ts: float, boundary_id: int) -> list[dict]:
        events = []
        raw = story.playback_events(start_ts, boundary_id)
        for ev in raw:
            story_text = str(ev.get("story") or "").strip()
            if not story_text:
                continue
            events.append(
                {
                    "kind": "story",
                    "id": int(ev.get("id") or 0),
                    "ts": int(ev.get("ts") or 0),
                    "text": story_text,
                    "story": story_text,
                    "chapter": ev.get("chapter"),
                    "chapter_title": ev.get("chapter_title") or "",
                    "location": ev.get("location") or "",
                    "universe": ev.get("universe") or "",
                    "quantum_condition": ev.get("quantum_condition") or "",
                    "concept_name": ev.get("concept_name") or "",
                    "choice": ev.get("choice") or "",
                    "next_plan": ev.get("next_plan") or "",
                }
            )
        return events

    def _mote_events(self, mote, start_ts: float, boundary_id: int) -> list[dict]:
        if boundary_id <= 0:
            return []
        collected: list[dict] = []
        before = boundary_id + 1
        for _ in range(200):
            page = mote.messages.get_messages(before_id=before, limit=100)
            messages = page.get("messages") or []
            if not messages:
                break
            stop = False
            for rec in messages:
                try:
                    ts = float(rec.get("ts") or 0)
                except (TypeError, ValueError):
                    ts = 0.0
                if ts <= start_ts:
                    stop = True
                    break
                if rec.get("kind") != "thought":
                    continue
                thought = str(rec.get("thought") or "").strip()
                if not thought:
                    continue
                collected.append(rec)
                if len(collected) >= MAX_PLAYBACK_EVENTS:
                    stop = True
                    break
            if stop or not page.get("has_more"):
                break
            ids = [int(r["id"]) for r in messages if isinstance(r.get("id"), int)]
            if not ids:
                break
            before = min(ids)
            if before <= 1:
                break
        collected.reverse()
        events = []
        for rec in collected:
            thought = str(rec.get("thought") or "").strip()
            events.append(
                {
                    "kind": "thought",
                    "id": int(rec.get("id") or 0),
                    "ts": int(rec.get("ts") or 0),
                    "text": thought,
                    "thought": thought,
                    "mood": rec.get("mood") or "unsettled",
                    "wonder": rec.get("wonder") or "",
                    "source": rec.get("source") or "",
                }
            )
        return events

    def start(self, mode: str | None = None) -> dict:
        config = self._mote_config()
        story_enabled = bool(config.get("story_mode_enabled", False))
        mode = str(mode or "").strip().lower()
        if mode not in ("story", "mote"):
            mode = "story" if story_enabled else "mote"
        if mode == "story" and not story_enabled:
            return {"ok": False, "error": "Story mode is off"}
        now = time.time()
        day_start = self._local_day_start(now)
        with self._lock:
            modes = self.state.get("modes") or {}
            previous = copy.deepcopy(modes.get(mode) or {})
            try:
                last_playback_at = float(previous.get("last_playback_at") or 0)
            except (TypeError, ValueError):
                last_playback_at = 0.0
            if (
                last_playback_at > 0
                and 0 <= now - last_playback_at <= PLAYBACK_MAX_LOOKBACK_SECONDS
            ):
                start_ts = last_playback_at
                used_day_start = False
            else:
                start_ts = day_start
                used_day_start = True

        boundary_id = 0
        events: list[dict] = []
        if mode == "story":
            story = getattr(self.manager, "story", None)
            if story is None:
                return {"ok": False, "error": "Story mode is not available"}
            boundary_id = story.latest_event_id()
            events = self._story_events(story, start_ts, boundary_id)
        else:
            mote = getattr(self.manager, "mote", None)
            if mote is None:
                return {"ok": False, "error": "Mote is not available"}
            latest = mote.messages.latest_thought()
            try:
                boundary_id = int(latest.get("id") or 0) if latest else 0
            except (TypeError, ValueError):
                boundary_id = 0
            events = self._mote_events(mote, start_ts, boundary_id)

        with self._lock:
            modes = self.state.setdefault("modes", {})
            modes[mode] = {
                "last_playback_at": int(now),
                "start_ts": int(start_ts),
                "boundary_event_id": int(boundary_id),
                "used_day_start": bool(used_day_start),
                "event_count": len(events),
            }
            self._save_locked()
        log(
            f"playback: mode={mode} events={len(events)} "
            f"from={'day start' if used_day_start else 'last playback'} boundary={boundary_id}"
        )
        return {
            "ok": True,
            "mode": mode,
            "now": int(now),
            "start_ts": int(start_ts),
            "day_start": int(day_start),
            "used_day_start": used_day_start,
            "last_playback_at": int(last_playback_at),
            "boundary_event_id": int(boundary_id),
            "count": len(events),
            "events": events,
        }
