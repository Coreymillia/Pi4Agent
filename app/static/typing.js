(() => {
  "use strict";

  const cfg = {
    randomUrl: "/api/guest/messages/random",
    scoresUrl: "/api/typing/scores",
    source: "local",
    getSessionId: null,
  };

  let els = null;
  let state = {
    target: "",
    chars: [],
    startTime: null,
    timer: null,
    finished: false,
    loading: false,
  };

  function buildDOM() {
    if (els) return;
    const existing = document.getElementById("typing-overlay");
    if (existing) {
      els = collect(existing);
      return;
    }
    const overlay = document.createElement("div");
    overlay.id = "typing-overlay";
    overlay.className = "overlay hidden";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Typing Speed Test");
    overlay.innerHTML = `
      <div class="panel typing-panel">
        <div class="panel-head">
          <span>Typing Speed Test</span>
          <button id="typing-close" class="close-btn" type="button" aria-label="Close">×</button>
        </div>
        <div class="typing-body">
          <div class="typing-stats">
            <div><span>WPM</span><strong id="typing-wpm">0</strong></div>
            <div><span>Accuracy</span><strong id="typing-acc">100%</strong></div>
            <div><span>Time</span><strong id="typing-time">0.0s</strong></div>
          </div>
          <div id="typing-target" class="typing-target"></div>
          <textarea id="typing-input" class="typing-input" rows="2"
            placeholder="Start typing the text above…" autocomplete="off"
            autocorrect="off" autocapitalize="off" spellcheck="false"></textarea>
          <div class="typing-actions">
            <button id="typing-new" class="action-btn secondary" type="button">New text</button>
            <button id="typing-restart" class="action-btn secondary" type="button">Restart</button>
          </div>
          <div id="typing-result" class="typing-result hidden"></div>
          <div class="typing-board">
            <div class="typing-board-head">Top scores</div>
            <div id="typing-scores" class="typing-scores"></div>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    els = collect(overlay);
  }

  function collect(overlay) {
    const $ = (id) => document.getElementById(id);
    const result = {
      overlay,
      close: $("typing-close"),
      wpm: $("typing-wpm"),
      acc: $("typing-acc"),
      time: $("typing-time"),
      target: $("typing-target"),
      input: $("typing-input"),
      newer: $("typing-new"),
      restart: $("typing-restart"),
      result: $("typing-result"),
      scores: $("typing-scores"),
    };
    if (!result.close.dataset.bound) {
      result.close.dataset.bound = "1";
      result.close.addEventListener("click", close);
      overlay.addEventListener("click", (event) => {
        if (event.target === overlay) close();
      });
      result.newer.addEventListener("click", () => loadNewText());
      result.restart.addEventListener("click", () => restartCurrent());
      result.input.addEventListener("input", onInput);
      result.input.addEventListener("keydown", (event) => {
        if (event.key === "Enter") event.preventDefault();
      });
    }
    return result;
  }

  function stopTimer() {
    if (state.timer) {
      clearInterval(state.timer);
      state.timer = null;
    }
  }

  function renderTarget() {
    els.target.textContent = "";
    const frag = document.createDocumentFragment();
    for (const ch of state.chars) {
      const span = document.createElement("span");
      span.className = "char pending";
      span.textContent = ch;
      frag.appendChild(span);
    }
    els.target.appendChild(frag);
  }

  function elapsedSeconds() {
    if (state.startTime == null) return 0;
    return Math.max(0, (performance.now() - state.startTime) / 1000);
  }

  function computeStats(value) {
    let correct = 0;
    for (let i = 0; i < value.length; i += 1) {
      if (value[i] === state.target[i]) correct += 1;
    }
    const elapsed = elapsedSeconds();
    const typed = value.length;
    const accuracy = typed > 0 ? (correct / typed) * 100 : 100;
    const wpm = elapsed > 0 ? (correct / 5) / (elapsed / 60) : 0;
    return { correct, typed, elapsed, accuracy, wpm };
  }

  function updateStats(value) {
    const stats = computeStats(value);
    els.wpm.textContent = stats.wpm.toFixed(stats.wpm >= 10 ? 0 : 1);
    els.acc.textContent = `${stats.accuracy.toFixed(1)}%`;
    els.time.textContent = `${stats.elapsed.toFixed(1)}s`;
  }

  function updateHighlights(value) {
    const spans = els.target.children;
    for (let i = 0; i < spans.length; i += 1) {
      let cls = "pending";
      if (state.finished) {
        if (i < value.length) cls = value[i] === state.target[i] ? "correct" : "wrong";
      } else if (i < value.length) {
        cls = value[i] === state.target[i] ? "correct" : "wrong";
      } else if (i === value.length) {
        cls = "current";
      }
      spans[i].className = `char ${cls}`;
    }
  }

  function startTimer() {
    if (state.timer) return;
    state.startTime = performance.now();
    state.timer = setInterval(() => {
      if (!state.finished) updateStats(els.input.value);
    }, 100);
  }

  function onInput() {
    if (state.finished || !state.target) return;
    const value = els.input.value;
    if (value.length > state.target.length) {
      els.input.value = value.slice(0, state.target.length);
    }
    const current = els.input.value;
    if (state.startTime == null && current.length > 0) startTimer();
    updateHighlights(current);
    updateStats(current);
    if (current.length >= state.target.length) {
      finishTest(current);
    }
  }

  function finishTest(value) {
    if (state.finished) return;
    state.finished = true;
    stopTimer();
    const stats = computeStats(value);
    els.wpm.textContent = stats.wpm.toFixed(stats.wpm >= 10 ? 0 : 1);
    els.acc.textContent = `${stats.accuracy.toFixed(1)}%`;
    els.time.textContent = `${stats.elapsed.toFixed(1)}s`;
    updateHighlights(value);
    els.input.disabled = true;
    els.result.classList.remove("hidden");
    els.result.textContent = `Done! ${stats.wpm.toFixed(1)} WPM · ${stats.accuracy.toFixed(1)}% accuracy · ${stats.elapsed.toFixed(1)}s`;
    saveScore({
      wpm: stats.wpm,
      accuracy: stats.accuracy,
      duration: Math.max(0.1, stats.elapsed),
      chars: state.target.length,
    });
  }

  function resetCurrentUI() {
    stopTimer();
    state.finished = false;
    state.startTime = null;
    els.input.disabled = false;
    els.input.value = "";
    els.input.maxLength = state.target.length;
    els.result.classList.add("hidden");
    updateStats("");
    updateHighlights("");
    els.input.focus();
  }

  function restartCurrent() {
    if (!state.target) return;
    resetCurrentUI();
  }

  async function fetchTargetText() {
    for (let attempt = 0; attempt < 6; attempt += 1) {
      try {
        const sep = cfg.randomUrl.includes("?") ? "&" : "?";
        const res = await fetch(`${cfg.randomUrl}${sep}max_len=140`, {
          cache: "no-store",
        });
        if (!res.ok) continue;
        const data = await res.json();
        const text = String(data.thought || "").replace(/\s+/g, " ").trim();
        if (text.length >= 25 && text.length <= 160) return text;
      } catch (_) {
        /* retry */
      }
    }
    try {
      const res = await fetch(cfg.randomUrl, { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        const text = String(data.thought || "").replace(/\s+/g, " ").trim();
        if (text) return text.slice(0, 180);
      }
    } catch (_) {
      /* fall through */
    }
    return "The quiet machine thinks in small bright pieces while the world waits outside.";
  }

  async function loadNewText() {
    if (state.loading) return;
    state.loading = true;
    stopTimer();
    state.finished = true;
    els.input.disabled = true;
    els.result.classList.add("hidden");
    els.target.textContent = "Loading…";
    els.target.classList.add("placeholder-text");
    const text = await fetchTargetText();
    els.target.classList.remove("placeholder-text");
    state.target = text;
    state.chars = Array.from(text);
    state.loading = false;
    renderTarget();
    resetCurrentUI();
  }

  function renderScores(scores) {
    els.scores.textContent = "";
    if (!Array.isArray(scores) || !scores.length) {
      const row = document.createElement("div");
      row.className = "typing-score-row empty";
      row.textContent = "No scores yet — be the first!";
      els.scores.appendChild(row);
      return;
    }
    scores.forEach((score, index) => {
      const row = document.createElement("div");
      row.className = "typing-score-row";
      const rank = document.createElement("span");
      rank.className = "typing-rank";
      rank.textContent = `#${index + 1}`;
      const value = document.createElement("span");
      value.className = "typing-score-value";
      value.textContent = `${Number(score.wpm || 0).toFixed(1)} WPM · ${Number(score.accuracy || 0).toFixed(1)}%`;
      const meta = document.createElement("span");
      meta.className = "typing-score-meta";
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
      const res = await fetch(cfg.scoresUrl, { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      renderScores(data.scores || []);
    } catch (_) {
      /* ignore */
    }
  }

  async function saveScore(score) {
    const payload = { ...score, source: cfg.source };
    const sid = typeof cfg.getSessionId === "function" ? cfg.getSessionId() : "";
    if (sid) payload.session_id = sid;
    try {
      const res = await fetch(cfg.scoresUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.scores)) renderScores(data.scores);
        return;
      }
    } catch (_) {
      /* ignore */
    }
    loadScores();
  }

  function open() {
    buildDOM();
    els.overlay.classList.remove("hidden");
    loadScores();
    loadNewText();
  }

  function close() {
    buildDOM();
    stopTimer();
    els.overlay.classList.add("hidden");
  }

  function isOpen() {
    const overlay = document.getElementById("typing-overlay");
    return Boolean(overlay && !overlay.classList.contains("hidden"));
  }

  function init(options = {}) {
    Object.assign(cfg, options);
    buildDOM();
  }

  window.TypingGame = { init, open, close, isOpen };
})();
