"""Segmented append-only JSONL archive for Mote messages.

Stores every thought and Mote chat turn, rotating small segment files and
deleting the oldest segments when the configured storage limit is exceeded.
"""

from __future__ import annotations

import json
import os
import random
import re
import threading
from pathlib import Path

SEGMENT_MAX_BYTES = 4 * 1024 * 1024  # 4 MiB per segment
_SEG_RE = re.compile(r"^msgs-(\d+)\.jsonl$")


def _atomic_write_json(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, separators=(",", ":")))
        fh.flush()
        os.fsync(fh.fileno())
    tmp.replace(path)


class MessageStore:
    def __init__(self, directory: str | Path, max_bytes: int = 50 * 1024**3) -> None:
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.dir / "index.json"
        self.active_path = self.dir / "active.json"
        self._lock = threading.RLock()
        self.max_bytes = max(1, int(max_bytes))

        self.segments: list[dict] = []
        self._seq = 0
        self.active_file: str | None = None
        self.active_count = 0
        self.active_bytes = 0
        self.active_first_id: int | None = None
        self.active_last_id: int | None = None
        self.next_id = 1
        self.total_count = 0
        self._load()

    # ---- persistence ----------------------------------------------------

    def _max_seq(self, files: list[Path]) -> int:
        seq = 0
        for path in files:
            match = _SEG_RE.match(path.name)
            if match:
                seq = max(seq, int(match.group(1)))
        return seq

    def _save_index_locked(self) -> None:
        try:
            _atomic_write_json(
                self.index_path, {"segments": self.segments, "seq": self._seq}
            )
        except OSError:
            pass

    def _save_active_locked(self) -> None:
        try:
            _atomic_write_json(
                self.active_path,
                {
                    "active_file": self.active_file,
                    "active_count": self.active_count,
                    "active_bytes": self.active_bytes,
                    "active_first_id": self.active_first_id,
                    "active_last_id": self.active_last_id,
                    "next_id": self.next_id,
                },
            )
        except OSError:
            pass

    def _load(self) -> None:
        with self._lock:
            files = sorted(self.dir.glob("msgs-*.jsonl"))
            try:
                index = json.loads(self.index_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                index = None
            try:
                active = json.loads(self.active_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                active = None

            if isinstance(index, dict) and isinstance(index.get("segments"), list):
                segments: list[dict] = []
                known: set[str] = set()
                for seg in index["segments"]:
                    if not isinstance(seg, dict):
                        continue
                    name = seg.get("file")
                    path = self.dir / name if isinstance(name, str) else None
                    if path is None or not path.is_file():
                        continue
                    item = dict(seg)
                    item["bytes"] = path.stat().st_size
                    segments.append(item)
                    known.add(path.name)
                self.segments = segments
                self._seq = max(self._seq, int(index.get("seq") or 0), self._max_seq(files))

                active_ok = False
                if isinstance(active, dict):
                    active_file = active.get("active_file")
                    if isinstance(active_file, str) and (self.dir / active_file).is_file():
                        self.active_file = active_file
                        self.active_count = int(active.get("active_count") or 0)
                        self.active_bytes = (self.dir / active_file).stat().st_size
                        first_id = active.get("active_first_id")
                        last_id = active.get("active_last_id")
                        self.active_first_id = int(first_id) if isinstance(first_id, int) else None
                        self.active_last_id = int(last_id) if isinstance(last_id, int) else None
                        self.next_id = int(active.get("next_id") or 1)
                        known.add(active_file)
                        active_ok = True

                actual = {path.name for path in files}
                if actual - known:
                    # Crashed mid-rotation or untracked files -> rebuild for safety.
                    self._rebuild(files)
                    return
                if not active_ok and files and not self.segments:
                    self._rebuild(files)
                    return

                if not active_ok:
                    max_last = max(
                        [int(s.get("last_id") or 0) for s in self.segments] + [0]
                    )
                    self.next_id = max(self.next_id, max_last + 1)
                self.total_count = (
                    sum(int(s.get("count", 0)) for s in self.segments) + self.active_count
                )
                self._prune_locked()
                self._save_index_locked()
                self._save_active_locked()
                return

            self._rebuild(files)

    def _rebuild(self, files: list[Path]) -> None:
        segments: list[dict] = []
        next_id = 1
        total = 0
        for path in files:
            count = 0
            first_id = None
            last_id = None
            max_id = 0
            try:
                with path.open("r", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            rec = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        rid = rec.get("id")
                        if not isinstance(rid, int):
                            continue
                        count += 1
                        if first_id is None:
                            first_id = rid
                        last_id = rid
                        max_id = max(max_id, rid)
            except OSError:
                continue
            if count == 0:
                continue
            next_id = max(next_id, max_id + 1)
            total += count
            segments.append(
                {
                    "file": path.name,
                    "count": count,
                    "bytes": path.stat().st_size,
                    "first_id": first_id,
                    "last_id": last_id,
                }
            )

        if segments:
            active = segments.pop()
            self.segments = segments
            self.active_file = active["file"]
            self.active_count = active["count"]
            self.active_bytes = active["bytes"]
            self.active_first_id = active["first_id"]
            self.active_last_id = active["last_id"]
        else:
            self.segments = []
            self.active_file = None
            self.active_count = 0
            self.active_bytes = 0
            self.active_first_id = None
            self.active_last_id = None
        self._seq = self._max_seq(files)
        self.next_id = next_id
        self.total_count = total
        self._save_index_locked()
        self._save_active_locked()

    # ---- size / pruning -------------------------------------------------

    def _total_bytes_locked(self) -> int:
        return sum(int(s.get("bytes", 0)) for s in self.segments) + self.active_bytes

    def _stats_locked(self) -> dict:
        return {
            "count": self.total_count,
            "bytes": self._total_bytes_locked(),
            "limit_bytes": self.max_bytes,
            "segments": len(self.segments) + (1 if self.active_file else 0),
        }

    def stats(self) -> dict:
        with self._lock:
            return self._stats_locked()

    def set_max_bytes(self, max_bytes: int) -> None:
        with self._lock:
            self.max_bytes = max(1, int(max_bytes))
            self._prune_locked()
            self._save_index_locked()
            self._save_active_locked()

    def _prune_locked(self) -> None:
        changed = False
        while self.segments and self._total_bytes_locked() > self.max_bytes:
            seg = self.segments.pop(0)
            try:
                (self.dir / seg["file"]).unlink()
            except OSError:
                pass
            self.total_count = max(0, self.total_count - int(seg.get("count", 0)))
            changed = True
        if changed:
            self._save_index_locked()
            self._save_active_locked()

    # ---- writing --------------------------------------------------------

    def _finalize_active_locked(self) -> None:
        if self.active_file and self.active_count > 0:
            self.segments.append(
                {
                    "file": self.active_file,
                    "count": self.active_count,
                    "bytes": self.active_bytes,
                    "first_id": self.active_first_id,
                    "last_id": self.active_last_id,
                }
            )
            self._save_index_locked()
        self.active_file = None
        self.active_count = 0
        self.active_bytes = 0
        self.active_first_id = None
        self.active_last_id = None

    def append(self, record: dict) -> int:
        with self._lock:
            if self.active_file is None:
                self._seq += 1
                self.active_file = f"msgs-{self._seq:06d}.jsonl"
                self.active_count = 0
                self.active_bytes = 0
                self.active_first_id = None
                self.active_last_id = None

            rec = dict(record)
            rec["id"] = self.next_id
            line = json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"
            path = self.dir / self.active_file
            with path.open("a", encoding="utf-8") as fh:
                fh.write(line)
                fh.flush()
                os.fsync(fh.fileno())

            self.active_bytes = path.stat().st_size
            self.active_count += 1
            if self.active_first_id is None:
                self.active_first_id = self.next_id
            self.active_last_id = self.next_id
            self.next_id += 1
            self.total_count += 1

            if self.active_bytes >= SEGMENT_MAX_BYTES:
                self._finalize_active_locked()
            self._prune_locked()
            self._save_active_locked()
            return rec["id"]

    # ---- reading --------------------------------------------------------

    def random_thought(
        self,
        exclude_id: int | None = None,
        min_len: int = 0,
        max_len: int = 0,
        max_id: int | None = None,
        exclude_sources: set[str] | tuple[str, ...] | None = None,
    ) -> dict | None:
        with self._lock:
            entries: list[tuple[Path, int]] = []
            for seg in self.segments:
                count = int(seg.get("count", 0))
                if count > 0:
                    entries.append((self.dir / seg["file"], count))
            if self.active_file and self.active_count > 0:
                entries.append((self.dir / self.active_file, self.active_count))
            if not entries:
                return None
            total_weight = sum(count for _, count in entries)
            if total_weight <= 0:
                return None

            for _ in range(10):
                roll = random.random() * total_weight
                acc = 0
                chosen = entries[-1][0]
                for path, count in entries:
                    acc += count
                    if roll <= acc:
                        chosen = path
                        break
                try:
                    with chosen.open("r", encoding="utf-8", errors="replace") as fh:
                        lines = [line.strip() for line in fh if line.strip()]
                except OSError:
                    continue
                if not lines:
                    continue
                for _ in range(40):
                    try:
                        rec = json.loads(random.choice(lines))
                    except json.JSONDecodeError:
                        continue
                    if rec.get("kind") != "thought" or rec.get("id") == exclude_id:
                        continue
                    rid = rec.get("id")
                    if max_id is not None and isinstance(rid, int) and rid > max_id:
                        continue
                    if exclude_sources and str(rec.get("source") or "") in exclude_sources:
                        continue
                    text = str(rec.get("thought") or "")
                    if min_len and len(text) < min_len:
                        continue
                    if max_len and len(text) > max_len:
                        continue
                    return rec
            return None

    def previous_thought(
        self,
        before_id: int | None = None,
        exclude_sources: set[str] | tuple[str, ...] | None = None,
    ) -> dict | None:
        """Return the newest thought older than before_id (skipping excluded sources)."""
        before = before_id
        for _ in range(100):
            page = self.get_messages(before_id=before, limit=100)
            messages = page.get("messages") or []
            if not messages:
                return None
            for rec in messages:
                if rec.get("kind") != "thought":
                    continue
                if exclude_sources and str(rec.get("source") or "") in exclude_sources:
                    continue
                if not str(rec.get("thought") or "").strip():
                    continue
                return rec
            if not page.get("has_more"):
                return None
            ids = [int(r["id"]) for r in messages if isinstance(r.get("id"), int)]
            if not ids:
                return None
            before = min(ids)
            if before <= 1:
                return None
        return None

    def latest_thought(
        self, exclude_sources: set[str] | tuple[str, ...] | None = None
    ) -> dict | None:
        before = None
        for _ in range(100):
            page = self.get_messages(before_id=before, limit=100)
            messages = page.get("messages") or []
            if not messages:
                return None
            for rec in messages:
                if rec.get("kind") != "thought":
                    continue
                if exclude_sources and str(rec.get("source") or "") in exclude_sources:
                    continue
                if not str(rec.get("thought") or "").strip():
                    continue
                return rec
            if not page.get("has_more"):
                return None
            ids = [int(r["id"]) for r in messages if isinstance(r.get("id"), int)]
            if not ids:
                return None
            before = min(ids)
            if before <= 1:
                return None
        return None

    def get_messages(
        self, before_id: int | None = None, limit: int = 100, kind: str | None = None
    ) -> dict:
        with self._lock:
            limit = max(1, min(int(limit), 200))
            files: list[dict] = []
            if self.active_file:
                files.append(
                    {
                        "file": self.active_file,
                        "first_id": self.active_first_id,
                        "last_id": self.active_last_id,
                    }
                )
            for seg in reversed(self.segments):
                files.append(
                    {
                        "file": seg["file"],
                        "first_id": seg.get("first_id"),
                        "last_id": seg.get("last_id"),
                    }
                )

            messages: list[dict] = []
            for info in files:
                if len(messages) >= limit:
                    break
                first_id = info.get("first_id")
                if before_id is not None and first_id is not None and int(first_id) >= before_id:
                    continue
                path = self.dir / info["file"]
                try:
                    with path.open("r", encoding="utf-8", errors="replace") as fh:
                        lines = fh.readlines()
                except OSError:
                    continue
                for line in reversed(lines):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    rid = rec.get("id")
                    if not isinstance(rid, int):
                        continue
                    if before_id is not None and rid >= before_id:
                        continue
                    if kind and rec.get("kind") != kind:
                        continue
                    messages.append(rec)
                    if len(messages) >= limit:
                        break

            return {
                "messages": messages,
                "has_more": len(messages) >= limit,
                "storage": self._stats_locked(),
            }
