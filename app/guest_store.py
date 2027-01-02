"""SQLite storage for guest AP features: visitors, guestbook, chats, typing scores."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path


class GuestStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=FULL")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS visitors (
                    session_id TEXT PRIMARY KEY,
                    first_seen INTEGER NOT NULL,
                    last_seen INTEGER NOT NULL,
                    visits INTEGER NOT NULL DEFAULT 1,
                    ip TEXT NOT NULL DEFAULT '',
                    user_agent TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS guestbook (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts INTEGER NOT NULL,
                    name TEXT NOT NULL DEFAULT '',
                    message TEXT NOT NULL,
                    session_id TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS guest_chats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    ts INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_guest_chats_session
                    ON guest_chats(session_id);
                CREATE TABLE IF NOT EXISTS story_chats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    ts INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_story_chats_session
                    ON story_chats(session_id);
                CREATE TABLE IF NOT EXISTS typing_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts INTEGER NOT NULL,
                    wpm REAL NOT NULL,
                    accuracy REAL NOT NULL,
                    duration REAL NOT NULL,
                    chars INTEGER NOT NULL,
                    source TEXT NOT NULL DEFAULT 'local',
                    session_id TEXT NOT NULL DEFAULT ''
                );
                """
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass

    # ---- visitors -------------------------------------------------------

    def record_visit(self, session_id: str, ip: str, user_agent: str) -> dict:
        now = int(time.time())
        with self._lock:
            row = self._conn.execute(
                "SELECT visits FROM visitors WHERE session_id=?", (session_id,)
            ).fetchone()
            if row:
                self._conn.execute(
                    "UPDATE visitors SET last_seen=?, visits=visits+1, ip=?, user_agent=? "
                    "WHERE session_id=?",
                    (now, ip[:64], user_agent[:200], session_id),
                )
            else:
                self._conn.execute(
                    "INSERT INTO visitors(session_id, first_seen, last_seen, visits, ip, user_agent) "
                    "VALUES(?, ?, ?, 1, ?, ?)",
                    (session_id, now, now, ip[:64], user_agent[:200]),
                )
            self._conn.commit()
            return self._stats_locked()

    def touch_visitor(self, session_id: str) -> bool:
        now = int(time.time())
        with self._lock:
            cur = self._conn.execute(
                "UPDATE visitors SET last_seen=? WHERE session_id=?", (now, session_id)
            )
            self._conn.commit()
            return bool(cur.rowcount)

    def stats(self) -> dict:
        with self._lock:
            return self._stats_locked()

    def _stats_locked(self) -> dict:
        now = int(time.time())
        day_start = now - (now % 86400)
        visitors = self._conn.execute("SELECT COUNT(*) FROM visitors").fetchone()[0]
        total_visits = self._conn.execute(
            "SELECT COALESCE(SUM(visits), 0) FROM visitors"
        ).fetchone()[0]
        today_visitors = self._conn.execute(
            "SELECT COUNT(*) FROM visitors WHERE last_seen >= ?", (day_start,)
        ).fetchone()[0]
        active_visitors = self._conn.execute(
            "SELECT COUNT(*) FROM visitors WHERE last_seen >= ?", (now - 90,)
        ).fetchone()[0]
        return {
            "visitors": int(visitors),
            "total_visits": int(total_visits),
            "today_visitors": int(today_visitors),
            "active_visitors": int(active_visitors),
        }

    # ---- guestbook ------------------------------------------------------

    def guestbook_add(self, name: str, message: str, session_id: str = "") -> dict:
        now = int(time.time())
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO guestbook(ts, name, message, session_id) VALUES(?, ?, ?, ?)",
                (now, name, message, session_id),
            )
            self._conn.commit()
            return {
                "id": int(cur.lastrowid),
                "ts": now,
                "name": name,
                "message": message,
            }

    def guestbook_list(self, limit: int = 50) -> list[dict]:
        limit = max(1, min(int(limit), 200))
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, ts, name, message FROM guestbook ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    # ---- guest chat history --------------------------------------------

    def chat_append(self, session_id: str, role: str, content: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO guest_chats(session_id, ts, role, content) VALUES(?, ?, ?, ?)",
                (session_id, int(time.time()), role, content),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def chat_list(self, session_id: str, limit: int = 50) -> list[dict]:
        limit = max(1, min(int(limit), 200))
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, ts FROM ("
                "  SELECT id, role, content, ts FROM guest_chats "
                "  WHERE session_id=? ORDER BY id DESC LIMIT ?"
                ") ORDER BY id ASC",
                (session_id, limit),
            ).fetchall()
            return [
                {"role": row["role"], "content": row["content"], "ts": row["ts"]}
                for row in rows
            ]

    def chat_delete(self, session_id: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM guest_chats WHERE session_id=?", (session_id,)
            )
            self._conn.commit()
            return int(cur.rowcount or 0)

    # ---- story mode chat (separate from normal guest chats) -------------

    def story_chat_append(self, session_id: str, role: str, content: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO story_chats(session_id, ts, role, content) VALUES(?, ?, ?, ?)",
                (session_id, int(time.time()), role, content),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def story_chat_list(self, session_id: str, limit: int = 50) -> list[dict]:
        limit = max(1, min(int(limit), 200))
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, ts FROM ("
                "  SELECT id, role, content, ts FROM story_chats "
                "  WHERE session_id=? ORDER BY id DESC LIMIT ?"
                ") ORDER BY id ASC",
                (session_id, limit),
            ).fetchall()
            return [
                {"role": row["role"], "content": row["content"], "ts": row["ts"]}
                for row in rows
            ]

    def story_chat_delete(self, session_id: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM story_chats WHERE session_id=?", (session_id,)
            )
            self._conn.commit()
            return int(cur.rowcount or 0)

    # ---- typing scores --------------------------------------------------

    def typing_score_add(
        self,
        wpm: float,
        accuracy: float,
        duration: float,
        chars: int,
        source: str,
        session_id: str = "",
    ) -> dict:
        now = int(time.time())
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO typing_scores(ts, wpm, accuracy, duration, chars, source, session_id) "
                "VALUES(?, ?, ?, ?, ?, ?, ?)",
                (
                    now,
                    round(float(wpm), 2),
                    round(float(accuracy), 2),
                    round(float(duration), 2),
                    int(chars),
                    source[:16],
                    session_id[:64],
                ),
            )
            self._conn.commit()
            return {
                "id": int(cur.lastrowid),
                "ts": now,
                "wpm": round(float(wpm), 2),
                "accuracy": round(float(accuracy), 2),
                "duration": round(float(duration), 2),
                "chars": int(chars),
                "source": source[:16],
            }

    def typing_scores(self, limit: int = 10) -> list[dict]:
        limit = max(1, min(int(limit), 50))
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, ts, wpm, accuracy, duration, chars, source "
                "FROM typing_scores ORDER BY wpm DESC, accuracy DESC, ts DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]
