"""Shared ambient pet state for Mote.

Local controllers and guest touch controls both post movement/actions here.
Every Mote page polls the same snapshot so a guest interacting on a phone is
mirrored on the installation screen (and vice versa).
"""

from __future__ import annotations

import threading
import time

PET_ACTIONS = {"boop", "hop", "zoomies", "sit", "look"}
MOVE_TTL_SECONDS = 3.0


class PetController:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sources: dict[str, tuple[int, float]] = {}
        self._seq = 0
        self._boops = 0
        self._last_action = ""
        self._last_action_at = 0.0
        self._last_source = ""

    def _prune_locked(self, now: float) -> None:
        for sid, (_direction, expires) in list(self._sources.items()):
            if expires <= now:
                self._sources.pop(sid, None)

    def _snapshot_locked(self, now: float) -> dict:
        directions = [direction for direction, _exp in self._sources.values()]
        total = max(-1, min(1, sum(directions)))
        return {
            "now": now,
            "moving": total != 0,
            "direction": total,
            "moving_sources": len(directions),
            "boops": self._boops,
            "seq": self._seq,
            "last_action": self._last_action,
            "last_action_at": self._last_action_at,
            "last_source": self._last_source,
        }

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
        with self._lock:
            self._prune_locked(now)
            self._seq += 1
            if name == "boop":
                self._boops += 1
            self._last_action = name
            self._last_action_at = now
            self._last_source = sid
            return self._snapshot_locked(now)

    def snapshot(self) -> dict:
        now = time.time()
        with self._lock:
            self._prune_locked(now)
            return self._snapshot_locked(now)
