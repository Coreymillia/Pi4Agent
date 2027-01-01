"""Background trivia question generator and game service.

Fills a bank of trivia questions while no trivia game is being played, pauses
generation while a game is active (unless the bank is completely empty so the
game can make progress), retires each question after one use, and refills only
after enough questions have been used.

Questions are anchored to curated simple facts so Qwen 0.5B cannot invent wrong
answers: the model rewrites the question and supplies three wrong choices; the
correct choice is guaranteed server-side.
"""

from __future__ import annotations

import json
import random
import re
import threading
import time
import unicodedata
import urllib.request
from pathlib import Path

try:
    from mote import clean_ascii, is_sleeping, log
    from trivia_facts import FACTS
    from trivia_store import TriviaStore, normalize_question, question_fingerprint
except ImportError:  # imported as app.trivia
    from .mote import clean_ascii, is_sleeping, log
    from .trivia_facts import FACTS
    from .trivia_store import TriviaStore, normalize_question, question_fingerprint

TRIVIA_PAUSE_SECONDS = 28.0
TRIVIA_SESSION_TTL = 45.0

STOPWORDS = {
    "the", "and", "but", "for", "from", "with", "that", "this", "these",
    "those", "there", "here", "what", "which", "who", "when", "where",
    "why", "how", "not", "are", "was", "were", "has", "have", "does",
    "can", "is", "its", "into", "than", "then", "they", "their", "them",
    "your", "you", "our", "out", "off", "one", "two", "three", "four",
    "five", "six", "seven", "eight", "nine", "ten", "many", "much",
    "most", "more", "called", "known", "used", "usually", "commonly",
}


def _content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z]{3,}", str(text or "").lower())
    return {w for w in words if w not in STOPWORDS}


def build_rewrite_prompt(fact_question: str) -> str:
    return (
        "Rewrite this trivia question in different words, keeping the same "
        "meaning. Keep it simple and clear. Reply with only the rewritten "
        "question, starting with a question word and ending with a question "
        "mark. Never give the answer.\n"
        f"Question: {fact_question}"
    )


def build_wrongs_prompt(fact_question: str, answer: str) -> str:
    return (
        "Write three different wrong answers for this trivia question.\n"
        f"Question: {fact_question}\n"
        f"Correct answer: {answer}\n"
        "The wrong answers must be short, plausible, different from each "
        "other, and different from the correct answer. Reply with exactly "
        "three lines, one wrong answer per line, with no numbers or letters."
    )


def _clean_text(value: str, limit: int = 240) -> str:
    text = str(value or "")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"\s+", " ", text).strip()
    text = text.strip("\"'` ")
    return text[:limit].strip()


def parse_rewritten_question(
    content: str, fact_question: str, correct_answer: str = ""
) -> str | None:
    raw = str(content or "").replace("\r\n", "\n").replace("\r", "\n")
    candidates = []
    for line in raw.splitlines():
        cleaned = line.strip().strip("`").strip()
        cleaned = re.sub(r"^\s*[-*]\s+", "", cleaned)
        cleaned = re.sub(
            r"^(?:Q\d*|Question(?:\s*\d+)?|Rewritten question)\s*[:.)-]\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        if not cleaned:
            continue
        low = cleaned.lower()
        if low.startswith(
            ("here is", "here's", "sure", "rewritten", "correct answer", "answer:")
        ):
            continue
        candidates.append(cleaned)
    if not candidates:
        return None
    chosen = next((line for line in candidates if "?" in line), candidates[0])
    question = _clean_text(chosen, 240)
    if not question or len(question) < 6:
        return None
    low_q = question.lower()
    if any(
        marker in low_q
        for marker in (
            "<question>",
            "write a",
            "now write",
            "do not repeat",
            "rewrite this",
            "different words",
            "same meaning",
            "correct answer",
        )
    ):
        return None
    if re.search(r"\b(?:not|never|except)\b", low_q):
        return None
    answer_clean = _clean_text(correct_answer, 90)
    if answer_clean and answer_clean.lower() in low_q:
        return None
    if question[-1] not in "?!":
        question += "?"
    if len(question) > 220:
        return None
    fact_words = _content_words(fact_question)
    if fact_words:
        q_words = _content_words(question)
        min_overlap = min(2, len(fact_words))
        if len(fact_words & q_words) < min_overlap:
            return None
    return question


def parse_wrong_answers(content: str, correct_answer: str) -> list[str] | None:
    correct = _clean_text(correct_answer, 90)
    if not correct:
        return None
    raw = str(content or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    candidates: list[str] = []
    seen: set[str] = set()

    def add_candidate(text: str) -> None:
        pieces = [text]
        if len(lines) == 1 and ("," in text or ";" in text):
            pieces = re.split(r"[,;]", text)
        for piece in pieces:
            cleaned = piece.strip().strip("`").strip()
            cleaned = re.sub(
                r"^\s*(?:[-*]|\d+[\).:-]?|[A-Da-d][\).:-])\s*", "", cleaned
            )
            cleaned = re.sub(
                r"^(?:wrong(?:\s*answer)?\s*\d*|incorrect(?:\s*answer)?\s*\d*)"
                r"\s*[:.)-]\s*",
                "",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = _clean_text(cleaned, 90).strip(" .")
            if not cleaned:
                continue
            low = cleaned.lower()
            if low.startswith(
                ("here are", "here's", "sure", "wrong answer", "incorrect answer")
            ):
                continue
            if low == correct.lower() or correct.lower() in low:
                continue
            if len(cleaned) > 80 or low in seen:
                continue
            seen.add(low)
            candidates.append(cleaned)

    for line in lines:
        add_candidate(line)
        if len(candidates) >= 3:
            break
    if len(candidates) < 3:
        return None
    return candidates[:3]


class TriviaService:
    def __init__(self, manager, state_dir: str | Path) -> None:
        self.manager = manager
        self.state_dir = Path(state_dir)
        self.store = TriviaStore(self.state_dir / "trivia.db")
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._active_sessions: dict[str, float] = {}
        self._generating = False
        self._last_generated_at: int = 0
        self._last_error: str = ""
        self._recent_facts: list[str] = []

    # ---- lifecycle ------------------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="trivia-bank", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=3.0)
        self.store.close()

    def on_config_updated(self) -> None:
        self._wake.set()

    # ---- config / session helpers --------------------------------------

    def _config(self) -> dict:
        mote = getattr(self.manager, "mote", None)
        if mote is None:
            return {}
        lock = getattr(mote, "_lock", None)
        if lock is not None:
            with lock:
                return dict(mote.config)
        return dict(getattr(mote, "config", {}) or {})

    def _limit_bytes(self, config: dict | None = None) -> int:
        config = config if config is not None else self._config()
        try:
            gb = float(config.get("trivia_storage_gb", 1.0))
        except (TypeError, ValueError):
            gb = 1.0
        gb = max(0.05, min(gb, 50.0))
        return int(gb * 1024**3)

    def _prune_sessions_locked(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        for sid, expires in list(self._active_sessions.items()):
            if expires <= now:
                self._active_sessions.pop(sid, None)

    def touch_session(self, session_id: str, active: bool = True) -> None:
        sid = str(session_id or "local")
        with self._lock:
            now = time.time()
            self._prune_sessions_locked(now)
            if active:
                self._active_sessions[sid] = now + TRIVIA_SESSION_TTL
            else:
                self._active_sessions.pop(sid, None)
        self._wake.set()

    def _game_active(self) -> bool:
        with self._lock:
            self._prune_sessions_locked()
            return bool(self._active_sessions)

    def _wait(self, seconds: float) -> None:
        if self._stop.is_set():
            return
        self._wake.wait(max(0.1, seconds))
        self._wake.clear()

    # ---- generation loop ------------------------------------------------

    def _run(self) -> None:
        while not self._stop.is_set():
            config = self._config()
            limit_bytes = self._limit_bytes(config)
            self.store.enforce_limit(limit_bytes)
            if not config.get("trivia_enabled", True):
                self._wait(5.0)
                continue

            target = int(config.get("trivia_bank_target", 100) or 100)
            low_water = int(config.get("trivia_refill_below", 80) or 0)
            wants = self.store.should_refill(target, low_water)
            if not wants:
                self._wait(5.0)
                continue

            own_trivia_active = self._game_active()
            any_game = (
                self.manager.games_active()
                if hasattr(self.manager, "games_active")
                else own_trivia_active
            )
            unused = self.store.unused_count()
            if any_game and not (own_trivia_active and unused == 0):
                # Pause background generation while any game is being played
                # (except an empty trivia bank needs one emergency question).
                self._wait(3.0)
                continue

            if is_sleeping(config):
                self._wait(10.0)
                continue

            status = self.manager.status()
            if not status.get("ready"):
                self._wait(5.0)
                continue

            gate = self.manager.inference_lock
            if not gate.acquire(blocking=False):
                self._wait(2.0)
                continue

            ok = False
            with self._lock:
                self._generating = True
            try:
                ok = self._generate_question_locked(config)
            finally:
                with self._lock:
                    self._generating = False
                gate.release()

            self._wait(TRIVIA_PAUSE_SECONDS if ok else 20.0)

    def _completion_locked(
        self,
        active_model: str,
        prompt: str,
        max_tokens: int,
        temperature: float,
    ) -> str:
        payload = {
            "model": active_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        url = f"http://127.0.0.1:{self.manager.llama_port}/v1/chat/completions"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            body = response.read()
        data = json.loads(body.decode("utf-8", errors="replace"))
        message = data["choices"][0]["message"]
        return message.get("content") or message.get("reasoning_content") or ""

    def _generate_question_locked(self, config: dict) -> bool:
        with self._lock:
            recent = set(self._recent_facts[-10:])
            existing_facts = self.store.fact_keys()
        fresh = [
            fact
            for fact in FACTS
            if question_fingerprint(fact[1]) not in existing_facts
        ]
        pool = fresh or list(FACTS)
        candidates = [fact for fact in pool if fact[1] not in recent] or pool
        topic, fact_question, answer = random.choice(candidates)
        fact_key = question_fingerprint(fact_question)
        with self._lock:
            self._recent_facts.append(fact_question)
            if len(self._recent_facts) > 20:
                self._recent_facts = self._recent_facts[-20:]

        manager_status = self.manager.status()
        active_model = manager_status.get("active_model") or "local"
        t0 = time.monotonic()
        log(
            f"trivia: generating question with {active_model} (topic: {topic}, "
            f"fact: {fact_question[:70]}, unused "
            f"{self.store.unused_count()}/{config.get('trivia_bank_target', 100)})"
        )

        try:
            rewrite_reply = self._completion_locked(
                active_model, build_rewrite_prompt(fact_question), 70, 0.55
            )
        except Exception as exc:
            message = f"trivia rewrite request failed after {time.monotonic() - t0:.1f}s: {exc}"
            with self._lock:
                self._last_error = message
            log(f"trivia: {message}")
            return False
        question = parse_rewritten_question(rewrite_reply, fact_question, answer)
        if not question:
            snippet = clean_ascii(rewrite_reply, 160)
            with self._lock:
                self._last_error = f"rewrite rejected: {snippet!r}"
            log(f"trivia: rewrite rejected: {snippet!r}")
            return False

        try:
            wrongs_reply = self._completion_locked(
                active_model, build_wrongs_prompt(fact_question, answer), 60, 0.65
            )
        except Exception as exc:
            message = f"trivia wrong-answers request failed after {time.monotonic() - t0:.1f}s: {exc}"
            with self._lock:
                self._last_error = message
            log(f"trivia: {message}")
            return False
        wrongs = parse_wrong_answers(wrongs_reply, answer)
        if not wrongs:
            snippet = clean_ascii(wrongs_reply, 160)
            with self._lock:
                self._last_error = f"wrong answers rejected: {snippet!r}"
            log(f"trivia: wrong answers rejected: {snippet!r}")
            return False

        correct_clean = _clean_text(answer, 90)
        choices = [correct_clean] + wrongs
        random.shuffle(choices)
        parsed = {
            "question": question,
            "choices": choices,
            "answer": choices.index(correct_clean),
            "category": topic,
        }

        verified, verifier_choice = self._verify_answer_locked(active_model, parsed)
        if not verified:
            letter = "ABCD"[parsed["answer"]]
            with self._lock:
                self._last_error = (
                    f"answer failed self-check (stored {letter}, verifier {verifier_choice})"
                )
            log(
                f"trivia: rejected after self-check: {question[:100]} "
                f"-> stored {letter}, verifier {verifier_choice}"
            )
            return False

        if not normalize_question(question):
            with self._lock:
                self._last_error = "empty trivia question after normalization"
            return False

        record = self.store.add_question(
            question,
            choices,
            parsed["answer"],
            category=topic,
            source="generated",
            fact_key=fact_key,
        )
        if record is None:
            with self._lock:
                self._last_error = "duplicate trivia question skipped"
            log(f"trivia: duplicate question skipped: {question[:90]}")
            return False

        elapsed = time.monotonic() - t0
        with self._lock:
            self._last_generated_at = int(time.time())
            self._last_error = ""
        answer_letter = "ABCD"[parsed["answer"]]
        log(
            f"trivia: question #{record['id']} in {elapsed:.1f}s "
            f"[{topic}] {question[:100]} "
            f"-> {answer_letter}) {choices[parsed['answer']][:50]}"
        )
        self.store.enforce_limit(self._limit_bytes(config))
        return True

    def _verify_answer_locked(
        self, active_model: str, parsed: dict
    ) -> tuple[bool, str]:
        letters = ["A", "B", "C", "D"]
        option_lines = [
            f"{letters[i]}) {choice}" for i, choice in enumerate(parsed["choices"])
        ]
        prompt = (
            "Answer this multiple-choice trivia question with only one letter "
            "(A, B, C, or D).\n"
            + parsed["question"]
            + "\n"
            + "\n".join(option_lines)
            + "\nAnswer:"
        )
        try:
            content = self._completion_locked(active_model, prompt, 8, 0.0)
        except Exception as exc:
            log(f"trivia: self-check request failed: {exc}")
            return False, "error"
        match = re.search(r"\b([A-Da-d])\b", content)
        if not match:
            return False, clean_ascii(content, 30) or "empty"
        letter = match.group(1).upper()
        index = ord(letter) - ord("A")
        return index == int(parsed["answer"]), letter

    # ---- game API -------------------------------------------------------

    def state_payload(self) -> dict:
        config = self._config()
        counts = self.store.counts()
        limit_bytes = self._limit_bytes(config)
        limit_gb = round(limit_bytes / 1024**3, 2)
        storage_bytes = self.store.db_bytes()
        with self._lock:
            self._prune_sessions_locked()
            active_games = len(self._active_sessions)
            generating = self._generating
            last_generated_at = self._last_generated_at
            last_error = self._last_error
        return {
            "enabled": bool(config.get("trivia_enabled", True)),
            "bank_target": int(config.get("trivia_bank_target", 100) or 100),
            "refill_below": int(config.get("trivia_refill_below", 80) or 0),
            "unused": counts["unused"],
            "used": counts["used"],
            "total": counts["total"],
            "refill_active": self.store.refill_active(),
            "storage": {
                "bytes": storage_bytes,
                "limit_bytes": limit_bytes,
                "limit_gb": limit_gb,
                "percent": round(
                    (storage_bytes / limit_bytes * 100.0) if limit_bytes else 0.0, 2
                ),
            },
            "generating": generating,
            "active_games": active_games,
            "last_generated_at": last_generated_at,
            "last_error": last_error,
        }

    def next_question(self, session_id: str = "") -> dict | None:
        self.touch_session(session_id, True)
        record = self.store.next_unused()
        self._wake.set()
        if record is None:
            return None
        return {
            "id": record["id"],
            "question": record["question"],
            "choices": record["choices"],
            "category": record["category"],
            "remaining": self.store.unused_count(),
        }

    def check_answer(
        self, question_id: int, choice_index: int, session_id: str = ""
    ) -> dict | None:
        self.touch_session(session_id, True)
        return self.store.check_answer(question_id, choice_index)

    def scores(self, limit: int = 10) -> list[dict]:
        return self.store.scores(limit)

    def add_score(
        self,
        score: int,
        total: int,
        source: str = "local",
        session_id: str = "",
    ) -> dict:
        return self.store.add_score(score, total, source, session_id)
