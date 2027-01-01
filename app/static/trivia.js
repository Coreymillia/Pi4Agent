(() => {
  "use strict";

  const ROUND_SIZE = 10;
  const HEARTBEAT_MS = 15000;

  const cfg = {
    apiBase: "/api/trivia",
    source: "local",
    getSessionId: null,
  };

  let els = null;
  let heartbeatTimer = null;
  let retryTimer = null;
  let gameSessionId = "";

  const state = {
    question: null,
    roundScore: 0,
    roundTotal: 0,
    locked: false,
    loading: false,
    finished: false,
    lastInfo: null,
  };

  function $(id) {
    return document.getElementById(id);
  }

  function buildDOM() {
    if (els) return;
    const existing = document.getElementById("trivia-overlay");
    if (existing) {
      els = collect(existing);
      return;
    }
    const overlay = document.createElement("div");
    overlay.id = "trivia-overlay";
    overlay.className = "overlay hidden";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Trivia with Mote");
    overlay.innerHTML = `
      <div class="panel trivia-panel">
        <div class="panel-head">
          <span>Trivia with Mote</span>
          <button id="trivia-close" class="close-btn" type="button" aria-label="Close">×</button>
        </div>
        <div class="trivia-body">
          <div class="trivia-meta">
            <span id="trivia-progress">Question 1 of ${ROUND_SIZE}</span>
            <span id="trivia-score">Score 0</span>
            <span id="trivia-bank">Bank: —</span>
          </div>
          <div id="trivia-question" class="trivia-question"></div>
          <div id="trivia-choices" class="trivia-choices"></div>
          <div id="trivia-feedback" class="trivia-feedback hidden"></div>
          <div id="trivia-waiting" class="trivia-waiting hidden"></div>
          <div class="trivia-actions">
            <button id="trivia-next" class="action-btn hidden" type="button">Next question</button>
            <button id="trivia-replay" class="action-btn hidden" type="button">Play again</button>
          </div>
          <div class="trivia-board">
            <div class="trivia-board-head">Top scores</div>
            <div id="trivia-scores" class="trivia-scores"></div>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    els = collect(overlay);
  }

  function collect(overlay) {
    const result = {
      overlay,
      close: $("trivia-close"),
      progress: $("trivia-progress"),
      score: $("trivia-score"),
      bank: $("trivia-bank"),
      question: $("trivia-question"),
      choices: $("trivia-choices"),
      feedback: $("trivia-feedback"),
      waiting: $("trivia-waiting"),
      next: $("trivia-next"),
      replay: $("trivia-replay"),
      scores: $("trivia-scores"),
    };
    if (!result.close.dataset.bound) {
      result.close.dataset.bound = "1";
      result.close.addEventListener("click", close);
      overlay.addEventListener("click", (event) => {
        if (event.target === overlay) close();
      });
      result.next.addEventListener("click", nextQuestion);
      result.replay.addEventListener("click", startRound);
      document.addEventListener("keydown", onKeyDown);
    }
    return result;
  }

  function sessionId() {
    if (!gameSessionId) {
      const supplied =
        typeof cfg.getSessionId === "function" ? cfg.getSessionId() : "";
      if (supplied) {
        gameSessionId = `trivia-${supplied}`.slice(0, 64);
      } else {
        gameSessionId =
          "local-" +
          Date.now().toString(36) +
          "-" +
          Math.random().toString(36).slice(2, 8);
      }
    }
    return gameSessionId;
  }

  async function api(path, options = {}) {
    const res = await fetch(cfg.apiBase + path, {
      cache: "no-store",
      ...options,
    });
    let data = {};
    try {
      data = await res.json();
    } catch (_) {
      data = {};
    }
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  function clearRetry() {
    if (retryTimer) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }
  }

  function startHeartbeat() {
    stopHeartbeat();
    const beat = () => {
      fetch(cfg.apiBase + "/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId(), active: true }),
      }).catch(() => {});
    };
    beat();
    heartbeatTimer = setInterval(beat, HEARTBEAT_MS);
  }

  function stopHeartbeat(notify = true) {
    if (heartbeatTimer) {
      clearInterval(heartbeatTimer);
      heartbeatTimer = null;
    }
    if (notify) {
      fetch(cfg.apiBase + "/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId(), active: false }),
        keepalive: true,
      }).catch(() => {});
    }
  }

  function updateMeta(info) {
    if (info) state.lastInfo = info;
    const cur = state.lastInfo || {};
    const unused = Number(cur.unused);
    const target = Number(cur.bank_target);
    if (Number.isFinite(unused)) {
      els.bank.textContent = Number.isFinite(target)
        ? `Bank: ${unused}/${target}`
        : `Bank: ${unused}`;
    } else {
      els.bank.textContent = "Bank: —";
    }
    const shown = state.locked && !state.finished
      ? Math.max(1, state.roundTotal)
      : Math.min(ROUND_SIZE, state.roundTotal + 1);
    els.progress.textContent = state.finished
      ? "Round complete"
      : `Question ${shown} of ${ROUND_SIZE}`;
    els.score.textContent = `Score ${state.roundScore}`;
  }

  function clearChoices() {
    els.choices.textContent = "";
  }

  function renderChoices(question) {
    clearChoices();
    const letters = ["A", "B", "C", "D"];
    question.choices.forEach((text, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "trivia-choice";
      button.dataset.index = String(index);
      const letter = document.createElement("span");
      letter.className = "trivia-choice-letter";
      letter.textContent = letters[index];
      const label = document.createElement("span");
      label.className = "trivia-choice-text";
      label.textContent = text;
      button.appendChild(letter);
      button.appendChild(label);
      button.addEventListener("click", () => chooseAnswer(index));
      els.choices.appendChild(button);
    });
  }

  function disableChoices() {
    for (const button of els.choices.querySelectorAll("button")) {
      button.disabled = true;
    }
  }

  function setWaiting(html, retry = false, delay = 3500) {
    clearRetry();
    els.waiting.innerHTML = html;
    els.waiting.classList.remove("hidden");
    if (retry) {
      retryTimer = setTimeout(() => {
        retryTimer = null;
        if (isOpen()) loadNextQuestion();
      }, delay);
    }
  }

  function clearWaiting() {
    clearRetry();
    els.waiting.classList.add("hidden");
    els.waiting.textContent = "";
  }

  function showQuestion(question) {
    state.question = question;
    state.locked = false;
    state.loading = false;
    clearWaiting();
    els.question.classList.remove("placeholder-text", "round-done");
    els.question.textContent = "";
    if (question.category) {
      const cat = document.createElement("span");
      cat.className = "trivia-category";
      cat.textContent = question.category;
      els.question.appendChild(cat);
      els.question.appendChild(document.createElement("br"));
    }
    const text = document.createElement("span");
    text.textContent = question.question;
    els.question.appendChild(text);
    renderChoices(question);
    els.feedback.classList.add("hidden");
    els.feedback.textContent = "";
    els.next.classList.add("hidden");
    els.replay.classList.add("hidden");
    updateMeta();
  }

  async function loadNextQuestion() {
    if (!isOpen() || state.loading || state.finished) return;
    state.loading = true;
    state.locked = false;
    state.question = null;
    clearWaiting();
    els.feedback.classList.add("hidden");
    els.next.classList.add("hidden");
    els.replay.classList.add("hidden");
    clearChoices();
    els.question.classList.add("placeholder-text");
    els.question.classList.remove("round-done");
    els.question.textContent = "Mote is choosing a question…";
    updateMeta();
    try {
      const data = await api(
        "/next?session_id=" + encodeURIComponent(sessionId())
      );
      if (!isOpen()) return;
      updateMeta(data.state);
      if (data.question) {
        showQuestion(data.question);
        return;
      }
      state.loading = false;
      await handleNoQuestion(data.state || {});
    } catch (err) {
      if (!isOpen()) return;
      state.loading = false;
      els.question.textContent = "Could not reach the trivia bank.";
      setWaiting(
        `<strong>Connection problem.</strong><br>${escapeText(err.message || err)}`,
        true,
        5000
      );
    }
  }

  async function handleNoQuestion(info) {
    updateMeta(info);
    if (info.enabled === false) {
      els.question.classList.add("placeholder-text");
      els.question.textContent = "Trivia generation is turned off.";
      setWaiting(
        "Turn on <strong>Trivia → Generate questions</strong> in Settings, then try again.",
        false
      );
      return;
    }
    els.question.classList.add("placeholder-text");
    els.question.textContent = "Mote is writing a new question…";
    setWaiting(
      "<strong>Mote is thinking up a question.</strong><br>" +
        "The bank is empty right now — keep this open or check back in a moment.",
      true,
      4000
    );
  }

  async function chooseAnswer(index) {
    if (!isOpen() || state.locked || !state.question || state.finished) return;
    state.locked = true;
    disableChoices();
    const buttons = Array.from(els.choices.querySelectorAll("button"));
    try {
      const result = await api("/answer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question_id: state.question.id,
          choice: index,
          session_id: sessionId(),
        }),
      });
      if (!isOpen()) return;
      buttons.forEach((btn) => {
        const idx = Number(btn.dataset.index);
        if (idx === result.answer_index) btn.classList.add("correct");
        else if (idx === index && !result.correct) btn.classList.add("wrong");
      });
      state.roundTotal += 1;
      if (result.correct) state.roundScore += 1;
      const letters = ["A", "B", "C", "D"];
      els.feedback.classList.remove("hidden");
      els.feedback.classList.remove("good", "bad");
      if (result.correct) {
        els.feedback.classList.add("good");
        els.feedback.textContent = "Correct!";
      } else {
        els.feedback.classList.add("bad");
        els.feedback.textContent = `Not quite — ${letters[result.answer_index]}) ${result.answer_text}`;
      }
      updateMeta();
      els.next.textContent =
        state.roundTotal >= ROUND_SIZE ? "See results" : "Next question";
      els.next.classList.remove("hidden");
      els.next.focus({ preventScroll: true });
    } catch (err) {
      state.locked = false;
      buttons.forEach((btn) => {
        btn.disabled = false;
      });
      els.feedback.classList.remove("hidden", "good");
      els.feedback.classList.add("bad");
      els.feedback.textContent = `Could not check answer: ${err.message || err}`;
    }
  }

  function nextQuestion() {
    if (!isOpen()) return;
    if (state.roundTotal >= ROUND_SIZE) {
      finishRound();
      return;
    }
    loadNextQuestion();
  }

  async function finishRound() {
    clearWaiting();
    state.finished = true;
    state.question = null;
    state.locked = true;
    clearChoices();
    els.feedback.classList.add("hidden");
    els.next.classList.add("hidden");
    els.replay.classList.remove("hidden");
    els.question.classList.remove("placeholder-text");
    els.question.classList.add("round-done");
    const score = state.roundScore;
    const total = state.roundTotal;
    if (total > 0) {
      const pct = Math.round((score / total) * 100);
      els.question.textContent = `Round complete — ${score} / ${total} correct (${pct}%)`;
    } else {
      els.question.textContent = "No questions answered this round.";
    }
    updateMeta();
    if (total > 0) {
      await saveScore(score, total);
    }
    await loadScores();
  }

  function escapeText(value) {
    const div = document.createElement("div");
    div.textContent = String(value == null ? "" : value);
    return div.innerHTML;
  }

  function onKeyDown(event) {
    if (!isOpen()) return;
    const tag = (event.target && event.target.tagName) || "";
    if (["INPUT", "TEXTAREA", "SELECT"].includes(tag)) return;
    if (state.locked) {
      if (event.key === "Enter" || event.key === " ") {
        if (!els.next.classList.contains("hidden")) {
          event.preventDefault();
          nextQuestion();
        } else if (!els.replay.classList.contains("hidden")) {
          event.preventDefault();
          startRound();
        }
      }
      return;
    }
    const key = event.key.toLowerCase();
    const letters = { a: 0, b: 1, c: 2, d: 3, "1": 0, "2": 1, "3": 2, "4": 3 };
    if (key in letters) {
      event.preventDefault();
      chooseAnswer(letters[key]);
    }
  }

  function renderScores(scores) {
    els.scores.textContent = "";
    if (!Array.isArray(scores) || !scores.length) {
      const row = document.createElement("div");
      row.className = "trivia-score-row empty";
      row.textContent = "No trivia scores yet — be the first!";
      els.scores.appendChild(row);
      return;
    }
    scores.forEach((score, index) => {
      const row = document.createElement("div");
      row.className = "trivia-score-row";
      const rank = document.createElement("span");
      rank.className = "trivia-rank";
      rank.textContent = `#${index + 1}`;
      const value = document.createElement("span");
      value.className = "trivia-score-value";
      const got = Number(score.score) || 0;
      const total = Number(score.total) || 0;
      const pct = total > 0 ? Math.round((got / total) * 100) : 0;
      value.textContent = `${got} / ${total} correct (${pct}%)`;
      const meta = document.createElement("span");
      meta.className = "trivia-score-meta";
      const date = score.ts ? new Date(Number(score.ts) * 1000).toLocaleDateString() : "";
      meta.textContent = `${score.source || "local"} · ${date}`;
      row.appendChild(rank);
      row.appendChild(value);
      row.appendChild(meta);
      els.scores.appendChild(row);
    });
  }

  async function loadScores() {
    try {
      const data = await api("/scores");
      if (isOpen() || els) renderScores(data.scores || []);
    } catch (_) {
      /* ignore */
    }
  }

  async function saveScore(score, total) {
    try {
      const data = await api("/scores", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          score,
          total,
          source: cfg.source,
          session_id: sessionId(),
        }),
      });
      if (Array.isArray(data.scores)) renderScores(data.scores);
    } catch (_) {
      /* ignore */
    }
  }

  function startRound() {
    clearWaiting();
    state.roundScore = 0;
    state.roundTotal = 0;
    state.locked = false;
    state.loading = false;
    state.finished = false;
    state.question = null;
    els.feedback.classList.add("hidden");
    els.next.classList.add("hidden");
    els.replay.classList.add("hidden");
    els.question.classList.remove("round-done");
    updateMeta();
    loadNextQuestion();
  }

  function open() {
    buildDOM();
    els.overlay.classList.remove("hidden");
    startHeartbeat();
    loadScores();
    api("/state")
      .then((info) => {
        if (isOpen()) updateMeta(info);
      })
      .catch(() => {});
    startRound();
  }

  function close() {
    buildDOM();
    clearWaiting();
    stopHeartbeat(true);
    els.overlay.classList.add("hidden");
    state.question = null;
    state.locked = true;
    state.finished = false;
  }

  function isOpen() {
    const overlay = document.getElementById("trivia-overlay");
    return Boolean(overlay && !overlay.classList.contains("hidden"));
  }

  function init(options = {}) {
    Object.assign(cfg, options);
    buildDOM();
    window.addEventListener("pagehide", () => {
      if (!isOpen()) return;
      try {
        const blob = new Blob(
          [
            JSON.stringify({
              session_id: sessionId(),
              active: false,
            }),
          ],
          { type: "application/json" }
        );
        navigator.sendBeacon(cfg.apiBase + "/session", blob);
      } catch (_) {
        /* ignore */
      }
    });
  }

  window.TriviaGame = { init, open, close, isOpen };
})();
