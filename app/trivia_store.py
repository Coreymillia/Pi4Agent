"""SQLite-backed trivia question bank and scores.

Questions are stored until the configured storage limit is reached. Unused
questions are served in random order and marked used; used questions stay in
the table as a memory so they are not regenerated until storage pruning
removes them. Oldest used questions are pruned first when over the limit.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
import threading
import time
from pathlib import Path


def normalize_question(text: str) -> str:
    value = str(text or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def question_fingerprint(question: str) -> str:
    norm = normalize_question(question)
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()


class TriviaStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=FULL")
            self._conn.execute("PRAGMA wal_autocheckpoint=128")
            self._conn.execute("PRAGMA journal_size_limit=1048576")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    choice_a TEXT NOT NULL,
                    choice_b TEXT NOT NULL,
                    choice_c TEXT NOT NULL,
                    choice_d TEXT NOT NULL,
                    answer INTEGER NOT NULL DEFAULT 0,
                    category TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'generated',
                    fact_key TEXT NOT NULL DEFAULT '',
                    used INTEGER NOT NULL DEFAULT 0,
                    used_at INTEGER,
                    fingerprint TEXT NOT NULL UNIQUE
                );
                CREATE INDEX IF NOT EXISTS idx_trivia_unused
                    ON questions(used, id);
                CREATE TABLE IF NOT EXISTS trivia_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts INTEGER NOT NULL,
                    score INTEGER NOT NULL,
                    total INTEGER NOT NULL,
                    source TEXT NOT NULL DEFAULT 'local',
                    session_id TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            cols = {
                str(row["name"])
                for row in self._conn.execute("PRAGMA table_info(questions)")
            }
            if "fact_key" not in cols:
                self._conn.execute(
                    "ALTER TABLE questions ADD COLUMN fact_key TEXT NOT NULL DEFAULT ''"
                )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trivia_fact_key ON questions(fact_key)"
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass

    # ---- meta -----------------------------------------------------------

    def _get_meta_locked(self, key: str, default: str = "") -> str:
        row = self._conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return str(row["value"]) if row else default

    def _set_meta_locked(self, key: str, value: str) -> None:
        self._conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        self._conn.commit()

    def refill_active(self) -> bool:
        with self._lock:
            return self._get_meta_locked("refill_active", "0") == "1"

    # ---- questions ------------------------------------------------------

    def add_question(
        self,
        question: str,
        choices: list[str],
        answer: int,
        category: str = "",
        source: str = "generated",
        fact_key: str = "",
    ) -> dict | None:
        if len(choices) != 4 or not (0 <= int(answer) <= 3):
            return None
        fingerprint = question_fingerprint(question)
        if not fingerprint:
            return None
        now = int(time.time())
        with self._lock:
            try:
                cur = self._conn.execute(
                    "INSERT INTO questions("
                    "ts, question, choice_a, choice_b, choice_c, choice_d, answer, "
                    "category, source, fact_key, used, fingerprint"
                    ") VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                    (
                        now,
                        question,
                        choices[0],
                        choices[1],
                        choices[2],
                        choices[3],
                        int(answer),
                        category,
                        source,
                        fact_key,
                        fingerprint,
                    ),
                )
                self._conn.commit()
            except sqlite3.IntegrityError:
                self._conn.rollback()
                return None
            return {
                "id": int(cur.lastrowid),
                "ts": now,
                "question": question,
                "choices": list(choices),
                "answer": int(answer),
                "category": category,
                "source": source,
                "used": 0,
            }

    def next_unused(self) -> dict | None:
        now = int(time.time())
        with self._lock:
            row = self._conn.execute(
                "SELECT id, ts, question, choice_a, choice_b, choice_c, choice_d, "
                "answer, category, source, used FROM questions "
                "WHERE used=0 ORDER BY RANDOM() LIMIT 1"
            ).fetchone()
            if not row:
                return None
            self._conn.execute(
                "UPDATE questions SET used=1, used_at=? WHERE id=? AND used=0",
                (now, row["id"]),
            )
            self._conn.commit()
            return {
                "id": int(row["id"]),
                "ts": int(row["ts"]),
                "question": row["question"],
                "choices": [
                    row["choice_a"],
                    row["choice_b"],
                    row["choice_c"],
                    row["choice_d"],
                ],
                "answer": int(row["answer"]),
                "category": row["category"] or "",
                "source": row["source"] or "generated",
                "used": 1,
            }

    def check_answer(self, question_id: int, choice_index: int) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id, question, choice_a, choice_b, choice_c, choice_d, answer "
                "FROM questions WHERE id=?",
                (int(question_id),),
            ).fetchone()
            if not row:
                return None
            choices = [
                row["choice_a"],
                row["choice_b"],
                row["choice_c"],
                row["choice_d"],
            ]
            answer = int(row["answer"])
            chosen = int(choice_index)
            return {
                "question_id": int(row["id"]),
                "correct": chosen == answer,
                "choice": chosen,
                "answer_index": answer,
                "answer_text": choices[answer] if 0 <= answer < 4 else "",
            }

    # ---- counts / bank logic --------------------------------------------

    def counts(self) -> dict:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS total, "
                "COALESCE(SUM(CASE WHEN used=0 THEN 1 ELSE 0 END), 0) AS unused, "
                "COALESCE(SUM(CASE WHEN used=1 THEN 1 ELSE 0 END), 0) AS used "
                "FROM questions"
            ).fetchone()
            return {
                "total": int(row["total"] or 0),
                "unused": int(row["unused"] or 0),
                "used": int(row["used"] or 0),
            }

    def unused_count(self) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM questions WHERE used=0"
            ).fetchone()
            return int(row["n"] or 0)

    def fact_keys(self) -> set[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT DISTINCT fact_key FROM questions WHERE fact_key != ''"
            ).fetchall()
            return {str(row["fact_key"]) for row in rows}

    def should_refill(self, target: int, low_water: int) -> bool:
        target = max(1, int(target))
        low_water = max(0, min(int(low_water), target - 1))
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM questions WHERE used=0"
            ).fetchone()
            unused = int(row["n"] or 0)
            active = self._get_meta_locked("refill_active", "0") == "1"
            if unused >= target:
                if active:
                    self._set_meta_locked("refill_active", "0")
                return False
            if not active and unused <= low_water:
                self._set_meta_locked("refill_active", "1")
                active = True
            return active and unused < target

    # ---- storage limit --------------------------------------------------

    def _db_bytes_locked(self) -> int:
        total = 0
        for suffix in ("", "-wal"):
            try:
                total += Path(str(self.path) + suffix).stat().st_size
            except OSError:
                pass
        return total

    def db_bytes(self) -> int:
        with self._lock:
            return self._db_bytes_locked()

    def enforce_limit(self, max_bytes: int) -> int:
        """Delete oldest questions (used first) until the DB fits the limit."""
        max_bytes = max(4096, int(max_bytes))
        deleted_total = 0
        with self._lock:
            try:
                self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
            for _ in range(12):
                size = self._db_bytes_locked()
                if size <= max_bytes:
                    break
                row = self._conn.execute(
                    "SELECT COUNT(*) AS n, "
                    "COALESCE(AVG(LENGTH(question) + LENGTH(choice_a) + "
                    "LENGTH(choice_b) + LENGTH(choice_c) + LENGTH(choice_d) + 120), 220) "
                    "AS avg_len FROM questions"
                ).fetchone()
                total_questions = int(row["n"] or 0)
                over = size - max_bytes
                avg = max(160.0, float(row["avg_len"] or 220.0) * 1.5)
                batch = int(over / avg) + 25
                batch = max(25, min(batch, 100000))
                deleted = 0
                for where in ("used=1", "used=0"):
                    limit = max(0, batch - deleted)
                    if limit <= 0:
                        break
                    cur = self._conn.execute(
                        "DELETE FROM questions WHERE id IN ("
                        "SELECT id FROM questions WHERE "
                        + where
                        + " ORDER BY id ASC LIMIT ?)",
                        (limit,),
                    )
                    n = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
                    deleted += n
                if deleted == 0:
                    cur = self._conn.execute(
                        "DELETE FROM trivia_scores WHERE id IN ("
                        "SELECT id FROM trivia_scores ORDER BY id ASC LIMIT ?)",
                        (max(25, batch),),
                    )
                    deleted = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
                if deleted == 0:
                    break
                self._conn.commit()
                deleted_total += deleted
                try:
                    self._conn.execute("VACUUM")
                    self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error:
                    pass
        return deleted_total

    # ---- scores ---------------------------------------------------------

    def add_score(
        self,
        score: int,
        total: int,
        source: str = "local",
        session_id: str = "",
    ) -> dict:
        now = int(time.time())
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO trivia_scores(ts, score, total, source, session_id) "
                "VALUES(?, ?, ?, ?, ?)",
                (now, int(score), int(total), source, session_id),
            )
            self._conn.commit()
            return {
                "id": int(cur.lastrowid),
                "ts": now,
                "score": int(score),
                "total": int(total),
                "source": source,
            }

    def scores(self, limit: int = 10) -> list[dict]:
        limit = max(1, min(int(limit), 50))
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, ts, score, total, source FROM trivia_scores "
                "ORDER BY (CAST(score AS REAL) / MAX(total, 1)) DESC, "
                "score DESC, ts DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [
                {
                    "id": int(row["id"]),
                    "ts": int(row["ts"]),
                    "score": int(row["score"]),
                    "total": int(row["total"]),
                    "source": row["source"] or "local",
                }
                for row in rows
            ]
