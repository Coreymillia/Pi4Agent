"""Shared ambient pet state for Mote.

Local controllers and guest touch controls both post movement/actions here.
Every Mote page polls the same snapshot so a guest interacting on a phone is
mirrored on the installation screen (and vice versa).
"""

from __future__ import annotations

import random
import threading
import time

PET_ACTIONS = {"boop", "hop", "zoomies", "sit", "look", "toggle_auto_walk"}
MOVE_TTL_SECONDS = 3.0
AUTO_WALK_MIN_SECONDS = 3.5
AUTO_WALK_MAX_SECONDS = 8.0
MANUAL_RESUME_DELAY = 1.5
ACTION_AUTO_PAUSE = {
    "boop": 1.3,
    "hop": 0.7,
    "sit": 7.0,
    "look": 3.5,
}


class PetController:
    def __init__(self, auto_walk: bool = True, on_auto_walk_change=None) -> None:
        self._lock = threading.RLock()
        self._sources: dict[str, tuple[int, float]] = {}
        self._seq = 0
        self._boops = 0
        self._last_action = ""
        self._last_action_at = 0.0
        self._last_source = ""
        self._auto_walk = bool(auto_walk)
        self._on_auto_walk_change = on_auto_walk_change
        self._auto_dir = random.choice((-1, 1))
        self._auto_next_flip = 0.0
        self._auto_resume_at = 0.0
        self._auto_pause_until = 0.0

    def _prune_locked(self, now: float) -> None:
        for sid, (_direction, expires) in list(self._sources.items()):
            if expires <= now:
                self._sources.pop(sid, None)

    def _snapshot_locked(self, now: float) -> dict:
        directions = [direction for direction, _exp in self._sources.values()]
        manual = max(-1, min(1, sum(directions)))
        total = manual
        if manual != 0:
            # Let manual control take over, and hold auto-walk briefly after release.
            self._auto_resume_at = now + MANUAL_RESUME_DELAY
            self._auto_next_flip = max(self._auto_next_flip, now + MANUAL_RESUME_DELAY)
        elif (
            self._auto_walk
            and now >= self._auto_resume_at
            and now >= self._auto_pause_until
        ):
            if now >= self._auto_next_flip:
                self._auto_dir = random.choice((-1, 1))
                self._auto_next_flip = now + random.uniform(
                    AUTO_WALK_MIN_SECONDS, AUTO_WALK_MAX_SECONDS
                )
            total = self._auto_dir
        return {
            "now": now,
            "moving": total != 0,
            "direction": total,
            "moving_sources": len(directions),
            "auto_walk": self._auto_walk,
            "boops": self._boops,
            "seq": self._seq,
            "last_action": self._last_action,
            "last_action_at": self._last_action_at,
            "last_source": self._last_source,
        }

    def set_auto_walk(self, enabled: bool, notify: bool = True) -> dict:
        now = time.time()
        changed = False
        with self._lock:
            value = bool(enabled)
            if value != self._auto_walk:
                self._auto_walk = value
                changed = True
                if value:
                    self._auto_next_flip = now + random.uniform(
                        AUTO_WALK_MIN_SECONDS, AUTO_WALK_MAX_SECONDS
                    )
                    self._auto_resume_at = 0.0
                    self._auto_pause_until = 0.0
            snapshot = self._snapshot_locked(now)
        if changed and notify and self._on_auto_walk_change:
            try:
                self._on_auto_walk_change(self._auto_walk)
            except Exception:
                pass
        return snapshot

    def set_move(self, source_id: str, direction: int) -> dict:
        sid = str(source_id or "local")[:64]
        try:
            direction = int(direction)
        except (TypeError, ValueError):
            direction = 0
        if direction not in (-1, 0, 1):
            direction = 0
        now = time.time()
        with self._lock:
            self._prune_locked(now)
            if direction == 0:
                self._sources.pop(sid, None)
            else:
                self._sources[sid] = (direction, now + MOVE_TTL_SECONDS)
            return self._snapshot_locked(now)

    def action(self, source_id: str, action: str) -> dict:
        name = str(action or "").strip().lower()
        if name not in PET_ACTIONS:
            raise ValueError("unknown pet action")
        sid = str(source_id or "local")[:64]
        now = time.time()
        changed_auto = None
        with self._lock:
            self._prune_locked(now)
            if name == "toggle_auto_walk":
                self._auto_walk = not self._auto_walk
                if self._auto_walk:
                    self._auto_next_flip = now + random.uniform(
                        AUTO_WALK_MIN_SECONDS, AUTO_WALK_MAX_SECONDS
                    )
                    self._auto_resume_at = 0.0
                    self._auto_pause_until = 0.0
                changed_auto = self._auto_walk
            else:
                if name == "boop":
                    self._boops += 1
                pause = ACTION_AUTO_PAUSE.get(name, 0.0)
                if pause:
                    self._auto_pause_until = max(self._auto_pause_until, now + pause)
            self._seq += 1
            self._last_action = name
            self._last_action_at = now
            self._last_source = sid
            snapshot = self._snapshot_locked(now)
        if changed_auto is not None and self._on_auto_walk_change:
            try:
                self._on_auto_walk_change(changed_auto)
            except Exception:
                pass
        return snapshot

    def snapshot(self) -> dict:
        now = time.time()
        with self._lock:
            self._prune_locked(now)
            return self._snapshot_locked(now)
