(() => {
  "use strict";

  const cfg = {
    toast: () => {},
    getMode: () => "mote",
    applyMood: () => {},
    onActiveChange: () => {},
    onFinished: () => {},
  };

  let els = null;
  const state = {
    active: false,
    events: [],
    index: 0,
    token: 0,
    typeTimer: null,
    holdTimer: null,
    meta: null,
  };

  function collect() {
    const $ = (id) => document.getElementById(id);
    els = {
      stage: $("stage"),
      btn: $("playback-btn"),
      strip: $("playback-strip"),
      thought: $("thought"),
      wonderLine: $("wonder-line"),
      playStatus: $("play-status"),
    };
  }

  function clearTimers() {
    if (state.typeTimer) {
      clearTimeout(state.typeTimer);
      state.typeTimer = null;
    }
    if (state.holdTimer) {
      clearTimeout(state.holdTimer);
      state.holdTimer = null;
    }
  }

  function fmtTime(ts) {
    const n = Number(ts) || 0;
    if (!n) return "";
    const d = new Date(n * 1000 - 7 * 60 * 60 * 1000);
    let h = d.getUTCHours();
    const m = d.getUTCMinutes();
    const suffix = h >= 12 ? "PM" : "AM";
    h = h % 12 || 12;
    return `${h}:${String(m).padStart(2, "0")} ${suffix}`;
  }

  function updateStrip(ev) {
    if (!els || !els.strip) return;
    const n = state.index + 1;
    const total = state.events.length;
    let label = `▶ PLAYBACK ${n}/${total} · `;
    if (ev.kind === "story") {
      label += `CH ${ev.chapter || 1} · ${ev.chapter_title || ""} · ${ev.location || ""}`;
      els.strip.title = `${ev.location || ""} (${ev.universe || ""}) · ${ev.quantum_condition || ""}`;
    } else {
      label += `#${ev.id || ""} · ${fmtTime(ev.ts)}`;
      els.strip.title = `Mote message #${ev.id || ""}`;
    }
    els.strip.textContent = label;
    els.strip.classList.remove("hidden");
  }

  function finish(manual = false) {
    if (!state.active) return;
    state.token += 1;
    clearTimers();
    state.active = false;
    state.events = [];
    state.index = 0;
    if (els) {
      if (els.stage) els.stage.classList.remove("playback-active");
      if (els.btn) els.btn.classList.remove("active");
      if (els.strip) els.strip.classList.add("hidden");
    }
    cfg.onActiveChange(false);
    cfg.toast(manual ? "Playback stopped" : "Playback finished");
    cfg.onFinished();
  }

  function playCurrent(token) {
    if (token !== state.token || !state.active) return;
    if (state.index >= state.events.length) {
      finish(false);
      return;
    }
    if (!els || !els.thought) return;
    const ev = state.events[state.index];
    updateStrip(ev);
    if (ev.kind !== "story" && ev.mood) {
      cfg.applyMood(ev.mood);
    }
    if (els.wonderLine) {
      els.wonderLine.textContent = "";
      els.wonderLine.classList.add("hidden");
    }
    const text = String(ev.text || ev.story || ev.thought || "").trim();
    els.thought.classList.remove("placeholder");
    els.thought.textContent = "";
    const span = document.createElement("span");
    const cursor = document.createElement("span");
    cursor.className = "cursor";
    els.thought.appendChild(span);
    els.thought.appendChild(cursor);
    const chars = Array.from(text);
    let index = 0;
    const charDelay = chars.length > 240 ? 12 : 18;
    const tick = () => {
      if (token !== state.token) return;
      if (index >= chars.length) {
        cursor.remove();
        if (ev.wonder && els.wonderLine) {
          els.wonderLine.textContent = `wondering: ${ev.wonder}`;
          els.wonderLine.classList.remove("hidden");
        }
        const hold = Math.max(2800, Math.min(9000, 2200 + chars.length * 24));
        state.holdTimer = setTimeout(() => {
          state.holdTimer = null;
          if (token !== state.token) return;
          state.index += 1;
          playCurrent(token);
        }, hold);
        return;
      }
      index += 1;
      span.textContent = chars.slice(0, index).join("");
      state.typeTimer = setTimeout(tick, charDelay);
    };
    state.typeTimer = setTimeout(tick, 120);
  }

  async function start() {
    if (state.active) {
      finish(true);
      return;
    }
    if (!els) collect();
    if (els && els.btn) els.btn.disabled = true;
    try {
      const mode = cfg.getMode();
      const res = await fetch("/api/playback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok || !data.ok) {
        throw new Error(data.error || `HTTP ${res.status}`);
      }
      const events = Array.isArray(data.events) ? data.events : [];
      if (!events.length) {
        cfg.toast("No new messages since last playback");
        return;
      }
      state.token += 1;
      state.active = true;
      state.events = events;
      state.index = 0;
      state.meta = {
        mode: data.mode,
        usedDayStart: Boolean(data.used_day_start),
        count: events.length,
      };
      if (els && els.stage) els.stage.classList.add("playback-active");
      if (els && els.btn) els.btn.classList.add("active");
      if (els && els.playStatus) els.playStatus.classList.add("hidden");
      cfg.onActiveChange(true);
      playCurrent(state.token);
    } catch (err) {
      cfg.toast(`Playback unavailable: ${err.message || err}`, true);
    } finally {
      if (els && els.btn) els.btn.disabled = false;
    }
  }

  function bind() {
    if (els && els.btn) els.btn.addEventListener("click", start);
  }

  function init(options = {}) {
    Object.assign(cfg, options);
    collect();
    bind();
  }

  window.MotePlayback = {
    init,
    start,
    stop: () => finish(true),
    isActive: () => Boolean(state.active),
  };
})();
