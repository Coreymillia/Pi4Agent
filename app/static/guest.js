(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const els = {
    stage: $("stage"),
    thought: $("thought"),
    wonderLine: $("wonder-line"),
    sleepLayer: $("sleep-layer"),
    sleepMessage: $("sleep-message"),
    weather: $("weather"),
    weatherIcon: $("weather-icon"),
    weatherText: $("weather-text"),
    weatherAlerts: $("weather-alerts"),
    guestBadge: $("guest-badge"),
    clock: $("clock"),
    playStatus: $("play-status"),
    playStatusIcon: $("play-status-icon"),
    playStatusText: $("play-status-text"),
    gamesBtn: $("games-btn"),
    gamesOverlay: $("games-overlay"),
    gamesClose: $("games-close"),
    gameTypingBtn: $("game-typing"),
    gameTriviaBtn: $("game-trivia"),
    gameTriviaSub: $("game-trivia-sub"),
    gameTetrisBtn: $("game-tetris"),
    talkBtn: $("talk-btn"),
    chatOverlay: $("chat-overlay"),
    chatMessages: $("chat-messages"),
    chatForm: $("chat-form"),
    chatInput: $("chat-input"),
    chatSend: $("chat-send"),
    chatClose: $("chat-close"),
    deleteChatCheckbox: $("delete-chat-checkbox"),
    guestbookForm: $("guestbook-form"),
    guestbookName: $("guestbook-name"),
    guestbookMessage: $("guestbook-message"),
    guestbookSubmit: $("guestbook-submit"),
    guestbookList: $("guestbook-list"),
    guestbookStats: $("guestbook-stats"),
    toast: $("toast"),
  };

  const MOOD_PALETTE = {
    casual: ["168, 180, 198", "#e3e9f1"],
    neutral: ["168, 180, 198", "#e3e9f1"],
    happy: ["255, 205, 100", "#f9ebb8"],
    joyful: ["255, 205, 100", "#f9ebb8"],
    excited: ["255, 150, 105", "#ffe0d0"],
    eager: ["255, 150, 105", "#ffe0d0"],
    sad: ["120, 140, 235", "#d8deff"],
    melancholy: ["120, 140, 235", "#d8deff"],
    cranky: ["255, 115, 85", "#ffd2c7"],
    grumpy: ["255, 115, 85", "#ffd2c7"],
    irritable: ["255, 115, 85", "#ffd2c7"],
    annoyed: ["255, 115, 85", "#ffd2c7"],
    calm: ["98, 210, 190", "#d9f3ee"],
    serene: ["110, 200, 190", "#dff4f0"],
    content: ["120, 200, 170", "#e2f4e8"],
    curious: ["110, 180, 255", "#dbeaff"],
    inquisitive: ["110, 180, 255", "#dbeaff"],
    thoughtful: ["150, 165, 230", "#e4e8ff"],
    dreamy: ["165, 160, 245", "#e7e3ff"],
    wistful: ["170, 150, 255", "#e6e0ff"],
    nostalgic: ["175, 150, 235", "#e9e1ff"],
    melancholic: ["140, 150, 210", "#e0e4f5"],
    lonely: ["140, 155, 200", "#e0e8f5"],
    amused: ["255, 196, 100", "#f7e6c8"],
    playful: ["255, 190, 110", "#f8e7cb"],
    uneasy: ["255, 130, 120", "#ffd9d5"],
    anxious: ["255, 140, 120", "#ffe0d8"],
    restless: ["240, 150, 130", "#ffe0d8"],
    suspicious: ["230, 150, 90", "#ffe2c6"],
    unsettled: ["160, 170, 190", "#e2e8f0"],
    default: ["160, 170, 190", "#e2e8f0"],
  };

  const sessionId = getSessionId();
  const gameActivityId = `game-${sessionId}`.slice(0, 64);
  let lastGameActivity = false;
  let lastGameActivitySent = 0;

  let motePayload = null;
  let history = [];
  let latestTs = 0;
  let currentEntryId = null;
  let typeToken = 0;
  let typeTimer = null;
  let holdTimer = null;
  let typing = false;
  let sleepingState = null;
  let pollTimer = null;
  let toastTimer = null;
  let chatMessages = [];
  let chatBusy = false;
  let chatIdleTimer = null;
  const CHAT_IDLE_MS = 12000;
  let lastWeather = null;
  let currentScene = "classic";
  let lastWindowWeatherSig = "";
  let wasMoodHeld = false;
  let initialized = false;
  let companionWasActive = false;
  let storyWasActive = false;

  const MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];
  const PLAY_ICON_NEW =
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M12 1.8l2.4 6.2 6.2 2.4-6.2 2.4L12 19l-2.4-6.2L3.4 10.4l6.2-2.4L12 1.8z"/>' +
    '<circle cx="19.2" cy="4.8" r="1.6"/></svg>';
  const PLAY_ICON_PAST =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" ' +
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.6V12l3 2"/></svg>';

  // ---- session --------------------------------------------------------

  function getSessionId() {
    try {
      let id = localStorage.getItem("pi4agent_guest_session");
      if (!id) {
        id =
          typeof crypto !== "undefined" && crypto.randomUUID
            ? crypto.randomUUID()
            : `g-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
        localStorage.setItem("pi4agent_guest_session", id);
      }
      return id;
    } catch (_) {
      return `g-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    }
  }

  // ---- mood / weather -------------------------------------------------

  function moodColors(mood) {
    const raw = String(mood || "").toLowerCase().trim();
    const key = raw.split(/\s+/)[0] || "unsettled";
    if (MOOD_PALETTE[key]) return MOOD_PALETTE[key];
    const keys = Object.keys(MOOD_PALETTE).filter((k) => k !== "default");
    for (const candidate of keys) {
      if (key.includes(candidate) || candidate.includes(key)) {
        return MOOD_PALETTE[candidate];
      }
    }
    let hash = 0;
    for (let i = 0; i < key.length; i += 1) hash = (hash * 31 + key.charCodeAt(i)) >>> 0;
    return MOOD_PALETTE[keys[hash % keys.length]] || MOOD_PALETTE.default;
  }

  function applyMood(mood) {
    const [rgb, text] = moodColors(mood);
    document.documentElement.style.setProperty("--mood-rgb", rgb);
    document.documentElement.style.setProperty("--mood-text", text);
  }

  function weatherIconSvg(shortForecast) {
    const f = String(shortForecast || "").toLowerCase();
    const base =
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">';
    if (f.includes("thunder") || f.includes("storm") || f.includes("lightning")) {
      return (
        base +
        '<path d="M7 15h9a4 4 0 0 0 .6-7.95A6 6 0 0 0 5.3 8.2 3.5 3.5 0 0 0 7 15z"/>' +
        '<path d="M12 12.5l-1.2 3h2.4l-1.2 3"/></svg>'
      );
    }
    if (f.includes("snow") || f.includes("flurr") || f.includes("sleet") || f.includes("ice")) {
      return (
        base +
        '<path d="M7 14h9a4 4 0 0 0 .6-7.95A6 6 0 0 0 5.3 7.2 3.5 3.5 0 0 0 7 14z"/>' +
        '<path d="M9 17.5v2M12 17.5v2M15 17.5v2"/></svg>'
      );
    }
    if (f.includes("rain") || f.includes("shower") || f.includes("drizzle")) {
      return (
        base +
        '<path d="M7 14h9a4 4 0 0 0 .6-7.95A6 6 0 0 0 5.3 7.2 3.5 3.5 0 0 0 7 14z"/>' +
        '<path d="M9 17l-.7 2M13 17l-.7 2M17 17l-.7 2"/></svg>'
      );
    }
    if (f.includes("fog") || f.includes("mist") || f.includes("haze")) {
      return base + '<path d="M4 9h13M7 13h13M4 17h12"/></svg>';
    }
    if (f.includes("wind") || f.includes("breez")) {
      return (
        base +
        '<path d="M3 8h11a2.5 2.5 0 1 0-2.5-2.5M3 12h16M3 16h9a2.5 2.5 0 1 1-2.5 2.5"/></svg>'
      );
    }
    if (f.includes("partly") || f.includes("mostly sunny") || f.includes("mostly clear")) {
      return (
        base +
        '<circle cx="9" cy="9" r="3.2"/>' +
        '<path d="M9 2.5v1.5M9 14v1.5M2.5 9H4M14 9h1.5M4.4 4.4l1 1M12.6 12.6l1 1M13.6 4.4l-1 1M5.4 12.6l-1 1"/>' +
        '<path d="M12 18h6a3 3 0 0 0 .4-5.95A4.5 4.5 0 0 0 9.9 11 2.8 2.8 0 0 0 12 18z" fill="rgba(15,20,28,0.85)"/></svg>'
      );
    }
    if (f.includes("cloud") || f.includes("overcast")) {
      return (
        base +
        '<path d="M7 16h9a4 4 0 0 0 .6-7.95A6 6 0 0 0 5.3 9.2 3.5 3.5 0 0 0 7 16z"/></svg>'
      );
    }
    return (
      base +
      '<circle cx="12" cy="12" r="4"/>' +
      '<path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.2 5.2l1.4 1.4M17.4 17.4l1.4 1.4M18.8 5.2l-1.4 1.4M6.6 17.4l-1.4 1.4"/></svg>'
    );
  }

  function updateWeather(payload) {
    const weather = payload && payload.weather;
    if (!weather || weather.temperature == null) {
      els.weather.classList.add("hidden");
      return;
    }
    els.weather.classList.remove("hidden");
    els.weatherIcon.innerHTML = weatherIconSvg(weather.short_forecast || "");
    const unit = weather.temperature_unit || "F";
    els.weatherText.textContent = `${weather.temperature}°${unit} · ${weather.short_forecast || ""}`;
    const alerts = Array.isArray(weather.alerts)
      ? weather.alerts.filter((x) => typeof x === "string" && x.trim())
      : [];
    els.weatherAlerts.textContent = "";
    if (alerts.length) {
      for (const alert of alerts.slice(0, 2)) {
        const line = document.createElement("div");
        line.textContent = `⚠ ${alert}`;
        els.weatherAlerts.appendChild(line);
      }
      els.weatherAlerts.classList.remove("hidden");
    } else {
      els.weatherAlerts.classList.add("hidden");
    }
  }

  // ---- clock / play status / scenes / window weather ------------------

  function isReplayable(item) {
    if (!item) return false;
    const source = String(item.source || "").toLowerCase();
    return source !== "nws" && source !== "weather";
  }

  function mstDateForTs(tsSeconds) {
    const ms = Number(tsSeconds) * 1000;
    if (!Number.isFinite(ms) || ms <= 0) return null;
    return new Date(ms - 7 * 60 * 60 * 1000);
  }

  function formatMstTime(date) {
    let h = date.getUTCHours();
    const m = date.getUTCMinutes();
    const suffix = h >= 12 ? "PM" : "AM";
    h = h % 12;
    if (h === 0) h = 12;
    return `${h}:${String(m).padStart(2, "0")} ${suffix}`;
  }

  function formatMessageWhen(ts) {
    const past = mstDateForTs(ts);
    if (!past) return "";
    const now = mstDate();
    const time = formatMstTime(past);
    const sameDay =
      past.getUTCFullYear() === now.getUTCFullYear() &&
      past.getUTCMonth() === now.getUTCMonth() &&
      past.getUTCDate() === now.getUTCDate();
    if (sameDay) return time;
    if (past.getUTCFullYear() === now.getUTCFullYear()) {
      return `${MONTHS[past.getUTCMonth()]} ${past.getUTCDate()}`;
    }
    return `${MONTHS[past.getUTCMonth()]} '${String(past.getUTCFullYear()).slice(-2)}`;
  }

  function formatFullWhen(ts) {
    const past = mstDateForTs(ts);
    if (!past) return "";
    return `${MONTHS[past.getUTCMonth()]} ${past.getUTCDate()}, ${past.getUTCFullYear()} ${formatMstTime(past)} MST`;
  }

  function hidePlayStatus() {
    if (!els.playStatus) return;
    els.playStatus.classList.add("hidden");
  }

  function updatePlayStatus(entry, isNew) {
    if (!els.playStatus || !entry) {
      hidePlayStatus();
      return;
    }
    const id = entry.id != null ? `#${entry.id}` : "";
    if (isNew) {
      els.playStatus.className = "play-status new";
      els.playStatusIcon.innerHTML = PLAY_ICON_NEW;
      els.playStatusText.textContent = id ? `NEW ${id}` : "NEW";
      els.playStatus.title = id ? `New thought ${id}` : "New thought";
    } else {
      const when = formatMessageWhen(entry.ts);
      els.playStatus.className = "play-status past";
      els.playStatusIcon.innerHTML = PLAY_ICON_PAST;
      if (id && when) els.playStatusText.textContent = `${id} · ${when}`;
      else if (id) els.playStatusText.textContent = id;
      else if (when) els.playStatusText.textContent = when;
      else els.playStatusText.textContent = "PAST";
      const fullWhen = formatFullWhen(entry.ts);
      els.playStatus.title = `Archived thought${id ? ` ${id}` : ""}${fullWhen ? ` · ${fullWhen}` : ""}`;
    }
  }

  function mstDate() {
    return new Date(Date.now() - 7 * 60 * 60 * 1000);
  }

  function currentTimeInfo() {
    const celestial =
      window.MoteScene && MoteScene.timeInfo
        ? MoteScene.timeInfo(motePayload)
        : null;
    if (celestial) return celestial;
    const now = mstDate();
    const h = now.getUTCHours() + now.getUTCMinutes() / 60;
    if (h >= 20 || h < 5.5) return { cls: "time-night", label: "Night" };
    if (h < 7.5) return { cls: "time-dawn", label: "Dawn" };
    if (h < 17.5) return { cls: "time-day", label: "Day" };
    if (h < 20) return { cls: "time-dusk", label: "Dusk" };
    return { cls: "time-night", label: "Night" };
  }

  function applyTimeClasses() {
    const info = currentTimeInfo();
    els.stage.classList.remove("time-night", "time-dawn", "time-day", "time-dusk");
    els.stage.classList.add(info.cls);
    return info;
  }

  function updateClock() {
    if (!els.clock) return;
    const now = mstDate();
    let h = now.getUTCHours();
    const m = now.getUTCMinutes();
    const suffix = h >= 12 ? "PM" : "AM";
    h = h % 12;
    if (h === 0) h = 12;
    els.clock.textContent = `${h}:${String(m).padStart(2, "0")} ${suffix} MST`;
    applyTimeClasses();
    renderWindowWeather();
  }

  function applyScene(scene) {
    const valid = ["classic", "window", "meadow"];
    const value = valid.includes(scene) ? scene : "classic";
    if (value !== currentScene || !els.stage.classList.contains(`scene-${value}`)) {
      currentScene = value;
      els.stage.classList.remove("scene-classic", "scene-window", "scene-meadow");
      els.stage.classList.add(`scene-${value}`);
      lastWindowWeatherSig = "";
    }
    if (value === "window") renderWindowWeather();
  }

  function renderWindowWeather() {
    const el = document.getElementById("window-weather");
    if (!el) return;
    const info = currentTimeInfo();
    const weather = lastWeather;
    const alerts = weather && Array.isArray(weather.alerts) ? weather.alerts.filter(Boolean) : [];
    const sig = JSON.stringify([
      info.label,
      weather && weather.temperature,
      weather && weather.temperature_unit,
      weather && weather.short_forecast,
      alerts[0] || "",
    ]);
    if (sig === lastWindowWeatherSig) return;
    lastWindowWeatherSig = sig;
    el.textContent = "";
    if (weather && weather.temperature != null) {
      const icon = document.createElement("span");
      icon.className = "window-weather-icon";
      icon.innerHTML = weatherIconSvg(weather.short_forecast || "");
      const text = document.createElement("span");
      text.textContent = `${weather.temperature}°${weather.temperature_unit || "F"} · ${weather.short_forecast || ""}`;
      const time = document.createElement("span");
      time.className = "window-weather-time";
      time.textContent = `· ${info.label}`;
      el.appendChild(icon);
      el.appendChild(text);
      el.appendChild(time);
      if (alerts.length) {
        const alert = document.createElement("div");
        alert.className = "window-alert";
        alert.textContent = `⚠ ${alerts[0]}`;
        el.appendChild(alert);
      }
    } else {
      el.textContent = info.label;
    }
  }

  function updateSceneEnvironment(payload) {
    lastWeather = (payload && payload.weather) || null;
    applyTimeClasses();
    if (window.MoteScene) MoteScene.update(payload || null);
    if (currentScene === "window") renderWindowWeather();
  }

  // ---- typewriter / random replay -------------------------------------

  function clearTimers() {
    if (typeTimer) {
      clearTimeout(typeTimer);
      typeTimer = null;
    }
    if (holdTimer) {
      clearTimeout(holdTimer);
      holdTimer = null;
    }
  }

  function stopPlayback() {
    typeToken += 1;
    clearTimers();
    typing = false;
  }

  function playEntry(entry, options = {}) {
    if (!entry) return;
    stopPlayback();
    const token = typeToken;
    currentEntryId = entry.id != null ? entry.id : null;
    updatePlayStatus(entry, Boolean(options && options.isNew));
    const heldMood = motePayload && motePayload.mood_hold_active ? motePayload.active_mood : "";
    const fallbackMood = motePayload && motePayload.state ? motePayload.state.mood : "";
    applyMood(heldMood || entry.mood || fallbackMood || "unsettled");
    els.thought.classList.remove("placeholder");
    els.thought.textContent = "";
    els.wonderLine.classList.add("hidden");
    els.wonderLine.textContent = "";
    const span = document.createElement("span");
    const cursor = document.createElement("span");
    cursor.className = "cursor";
    els.thought.appendChild(span);
    els.thought.appendChild(cursor);
    const text = String(entry.thought || "");
    const chars = Array.from(text);
    typing = true;
    let index = 0;
    const finish = () => {
      if (token !== typeToken) return;
      typing = false;
      if (entry.wonder) {
        els.wonderLine.textContent = `wondering: ${entry.wonder}`;
        els.wonderLine.classList.remove("hidden");
      }
      const hold = Math.max(4200, Math.min(16000, 3200 + text.length * 30));
      holdTimer = setTimeout(() => {
        holdTimer = null;
        if (token !== typeToken) return;
        playRandomPastThought(token);
      }, hold);
    };
    const tick = () => {
      if (token !== typeToken) return;
      if (index >= chars.length) {
        finish();
        return;
      }
      index += 1;
      span.textContent = chars.slice(0, index).join("");
      typeTimer = setTimeout(tick, 26);
    };
    typeTimer = setTimeout(tick, 180);
  }

  function fallbackPreviousEntry() {
    if (!history.length) return null;
    const currentIndex = history.findIndex(
      (item) => item && item.id === currentEntryId
    );
    for (let i = currentIndex + 1; i < history.length; i += 1) {
      if (history[i] && isReplayable(history[i])) return history[i];
    }
    const first = history.find((item) => item && isReplayable(item));
    return first || null;
  }

  async function playRandomPastThought(token) {
    if (token !== typeToken) return;
    let entry = null;
    try {
      const params = new URLSearchParams();
      if (currentEntryId != null) params.set("before_id", String(currentEntryId));
      const res = await fetch("/api/guest/messages/previous?" + params.toString(), {
        cache: "no-store",
      });
      if (res.ok) entry = await res.json();
    } catch (_) {
      /* fall back */
    }
    if (token !== typeToken) return;
    if (!entry) entry = fallbackPreviousEntry();
    if (entry) playEntry(entry);
    else showPlaceholder("…");
  }

  function showPlaceholder(text) {
    if (els.thought.classList.contains("placeholder") && els.thought.textContent === text) return;
    stopPlayback();
    hidePlayStatus();
    els.thought.classList.add("placeholder");
    els.thought.textContent = text;
    els.wonderLine.classList.add("hidden");
    els.wonderLine.textContent = "";
  }

  function syncFromPayload(payload) {
    motePayload = payload;
    const state = (payload && payload.state) || {};
    history = Array.isArray(state.history) ? state.history : [];
    const sleeping = Boolean(payload && payload.sleeping);
    const night = (payload && payload.night) || {};
    if (els.sleepMessage) {
      const sleepText = sleeping ? String(night.message || "") : "";
      if (els.sleepMessage.textContent !== sleepText) {
        els.sleepMessage.textContent = sleepText;
      }
    }
    updateWeather(payload);
    applyScene((payload && payload.scene) || "classic");
    updateSceneEnvironment(payload);
    const storyOn = Boolean(payload && payload.story && payload.story.enabled);
    const companionPayload =
      storyOn && payload.companion
        ? { ...payload, companion: { ...payload.companion, enabled: false } }
        : payload;
    const companionOn = window.MoteCompanion
      ? MoteCompanion.render(companionPayload)
      : false;
    const storyUiOn = window.MoteStoryUI
      ? MoteStoryUI.updateStoryUI(payload)
      : storyOn;
    const holdActive = Boolean(payload && payload.mood_hold_active);
    if (holdActive && payload.active_mood) {
      applyMood(payload.active_mood);
    } else if (wasMoodHeld && payload && payload.active_mood) {
      applyMood(payload.active_mood);
    }
    wasMoodHeld = holdActive;

    if (sleepingState === null || sleeping !== sleepingState) {
      sleepingState = sleeping;
      els.stage.classList.toggle("sleeping", sleeping);
      els.sleepLayer.classList.toggle("hidden", !sleeping);
      if (sleeping) {
        stopPlayback();
        hidePlayStatus();
        initialized = false;
        els.thought.textContent = "";
        els.thought.classList.remove("placeholder");
        els.wonderLine.classList.add("hidden");
      } else {
        latestTs = 0;
      }
    }
    if (sleeping) {
      companionWasActive = companionOn;
      storyWasActive = storyUiOn;
      return;
    }
    if (storyUiOn) {
      if (!storyWasActive) {
        stopPlayback();
        hidePlayStatus();
      }
      storyWasActive = true;
      companionWasActive = false;
      if (window.MoteStoryUI) MoteStoryUI.renderBubble(payload);
      if (payload && payload.active_mood) applyMood(payload.active_mood);
      return;
    }
    if (storyWasActive) {
      storyWasActive = false;
      initialized = false;
      latestTs = 0;
      stopPlayback();
    }
    if (companionOn) {
      if (!companionWasActive) {
        stopPlayback();
        hidePlayStatus();
      }
      companionWasActive = true;
      if (payload && payload.active_mood) applyMood(payload.active_mood);
      return;
    }
    if (companionWasActive) {
      companionWasActive = false;
      initialized = false;
      latestTs = 0;
      stopPlayback();
    }

    const latest = history[0];
    if (!initialized) {
      initialized = true;
      latestTs = latest ? Number(latest.ts) || 0 : 0;
      if (latest) {
        playEntry(latest, { isNew: false });
      } else {
        showPlaceholder(state.generating ? "…" : payload.ready ? "…" : "waking…");
      }
    } else if (latest && Number(latest.ts) > latestTs) {
      latestTs = Number(latest.ts);
      playEntry(latest, { isNew: true });
    } else if (!latest) {
      showPlaceholder(state.generating ? "…" : payload.ready ? "…" : "waking…");
    } else if (!typeTimer && !holdTimer && !typing) {
      playEntry(latest, { isNew: false });
    }
  }

  async function pollGuest() {
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
    try {
      const res = await fetch(
        `/api/guest/state?session_id=${encodeURIComponent(sessionId)}`,
        { cache: "no-store" }
      );
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const payload = await res.json();
      syncFromPayload(payload);
    } catch (_) {
      if (!history.length) showPlaceholder("…");
    } finally {
      pollTimer = setTimeout(pollGuest, 2000);
    }
  }

  // ---- toast ----------------------------------------------------------

  function toast(message, isError = false) {
    if (toastTimer) clearTimeout(toastTimer);
    els.toast.textContent = message;
    els.toast.style.borderColor = isError ? "rgba(255, 130, 120, 0.55)" : "";
    els.toast.classList.remove("hidden");
    toastTimer = setTimeout(() => {
      els.toast.classList.add("hidden");
      toastTimer = null;
    }, 2800);
  }

  // ---- visitors / guestbook -------------------------------------------

  function renderStats(stats) {
    if (!stats) return;
    const visitors = Number(stats.visitors) || 0;
    const today = Number(stats.today_visitors) || 0;
    const total = Number(stats.total_visits) || 0;
    els.guestbookStats.textContent = `Visitors: ${visitors} · Today: ${today} · Total visits: ${total}`;
    els.guestBadge.textContent = `MOTEGuestWiFi · Visitors: ${visitors}`;
  }

  function formatTime(ts) {
    try {
      return new Date(Number(ts) * 1000).toLocaleString();
    } catch (_) {
      return "";
    }
  }

  function renderGuestbook(entries) {
    els.guestbookList.textContent = "";
    if (!Array.isArray(entries) || !entries.length) {
      const empty = document.createElement("div");
      empty.className = "guestbook-empty";
      empty.textContent = "No messages yet — say hello!";
      els.guestbookList.appendChild(empty);
      return;
    }
    for (const entry of entries) {
      const item = document.createElement("div");
      item.className = "guestbook-entry";
      const head = document.createElement("div");
      head.className = "guestbook-entry-head";
      const name = document.createElement("span");
      name.className = "guestbook-entry-name";
      name.textContent = entry.name || "Anonymous";
      const time = document.createElement("span");
      time.textContent = formatTime(entry.ts);
      head.appendChild(name);
      head.appendChild(time);
      const body = document.createElement("div");
      body.className = "guestbook-entry-body";
      body.textContent = entry.message || "";
      item.appendChild(head);
      item.appendChild(body);
      els.guestbookList.appendChild(item);
    }
  }

  async function loadGuestbook() {
    try {
      const res = await fetch("/api/guest/guestbook", { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      renderGuestbook(data.entries || []);
      renderStats(data.stats || {});
    } catch (_) {
      /* ignore */
    }
  }

  async function recordVisit() {
    try {
      const res = await fetch("/api/guest/visit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
      if (res.ok) {
        const data = await res.json();
        renderStats(data.stats);
      }
    } catch (_) {
      /* ignore */
    }
  }

  async function submitGuestbook(event) {
    event.preventDefault();
    const message = els.guestbookMessage.value.trim();
    if (!message) {
      toast("Write a message first.");
      return;
    }
    els.guestbookSubmit.disabled = true;
    try {
      const res = await fetch("/api/guest/guestbook", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          name: els.guestbookName.value.trim(),
          message,
        }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      els.guestbookMessage.value = "";
      renderStats(data.stats || {});
      await loadGuestbook();
      toast("Thanks for signing the guestbook!");
    } catch (err) {
      toast(`Could not sign guestbook: ${err.message || err}`, true);
    } finally {
      els.guestbookSubmit.disabled = false;
    }
  }

  // ---- guest chat -----------------------------------------------------

  function addChatMessage(role, text) {
    const div = document.createElement("div");
    div.className = `chat-msg ${role}`;
    div.textContent = text;
    els.chatMessages.appendChild(div);
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
    return div;
  }

  function chatScroll() {
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
  }

  async function deleteGuestChat() {
    try {
      const body = JSON.stringify({ session_id: sessionId });
      const [res] = await Promise.all([
        fetch("/api/guest/chat/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body,
        }),
        fetch("/api/story/chat/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body,
        }),
      ]);
      if (res.ok) {
        toast("Chat history deleted");
      }
    } catch (_) {
      /* ignore */
    }
    chatMessages = [];
  }

  function clearChatIdle() {
    if (chatIdleTimer) {
      clearTimeout(chatIdleTimer);
      chatIdleTimer = null;
    }
  }

  function scheduleChatIdle() {
    clearChatIdle();
    if (els.chatOverlay.classList.contains("hidden")) return;
    if (chatBusy || els.chatInput.value.trim()) return;
    chatIdleTimer = setTimeout(() => {
      chatIdleTimer = null;
      if (els.chatOverlay.classList.contains("hidden")) return;
      if (chatBusy) {
        scheduleChatIdle();
        return;
      }
      if (els.chatInput.value.trim()) return;
      closeChat();
    }, CHAT_IDLE_MS);
  }

  function resetChatIdle() {
    clearChatIdle();
    scheduleChatIdle();
  }

  async function openChat() {
    els.chatOverlay.classList.remove("hidden");
    els.chatMessages.textContent = "";
    chatMessages = [];
    const storyChat = Boolean(motePayload && motePayload.story && motePayload.story.enabled);
    try {
      const url = storyChat
        ? `/api/story/chat?session_id=${encodeURIComponent(sessionId)}`
        : `/api/guest/chat?session_id=${encodeURIComponent(sessionId)}`;
      const res = await fetch(url, { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        for (const msg of data.messages || []) {
          if (
            (msg.role === "user" || msg.role === "assistant") &&
            typeof msg.content === "string"
          ) {
            chatMessages.push({ role: msg.role, content: msg.content });
            addChatMessage(msg.role, msg.content);
          }
        }
      }
      if (storyChat) {
        const pres = await fetch("/api/story/presence", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_id: sessionId }),
        });
        if (pres.ok) {
          const pdata = await pres.json();
          if (pdata.welcome_back) {
            chatMessages.push({ role: "assistant", content: pdata.welcome_back });
            addChatMessage("assistant", pdata.welcome_back);
          }
        }
      }
    } catch (_) {
      /* ignore */
    }
    if (!chatMessages.length) {
      addChatMessage("note", storyChat ? "Mote looks up from the story, listening." : "Mote is listening.");
    }
    setTimeout(() => els.chatInput.focus(), 60);
    scheduleChatIdle();
  }

  async function closeChat() {
    clearChatIdle();
    els.chatOverlay.classList.add("hidden");
    if (els.deleteChatCheckbox.checked) {
      await deleteGuestChat();
    }
  }

  async function sendChat(event) {
    event.preventDefault();
    if (chatBusy) return;
    const text = els.chatInput.value.trim();
    if (!text) return;
    els.chatInput.value = "";
    addChatMessage("user", text);
    chatMessages.push({ role: "user", content: text });
    const replyEl = addChatMessage("assistant", "…");
    clearChatIdle();
    chatBusy = true;
    els.chatInput.disabled = true;
    els.chatSend.disabled = true;

    try {
      const storyChat = Boolean(motePayload && motePayload.story && motePayload.story.enabled);
      const res = await fetch(storyChat ? "/api/story/chat" : "/api/guest/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: text }),
      });
      if (!res.ok) {
        let message = `HTTP ${res.status}`;
        try {
          const data = await res.json();
          message = data.error || message;
        } catch (_) {
          /* ignore */
        }
        throw new Error(message);
      }
      if (!res.body) throw new Error("Streaming not supported");
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let content = "";
      let finished = false;
      while (!finished) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let newline;
        while ((newline = buffer.indexOf("\n")) >= 0) {
          const line = buffer.slice(0, newline).trim();
          buffer = buffer.slice(newline + 1);
          if (!line.startsWith("data:")) continue;
          const payload = line.slice(5).trim();
          if (payload === "[DONE]") {
            finished = true;
            break;
          }
          let chunk;
          try {
            chunk = JSON.parse(payload);
          } catch (_) {
            continue;
          }
          if (chunk.error) throw new Error(chunk.error.message || "Stream error");
          const choice = chunk.choices && chunk.choices[0];
          if (!choice) continue;
          const delta = choice.delta || {};
          if (typeof delta.content === "string" && delta.content) {
            content += delta.content;
            replyEl.textContent = content;
            chatScroll();
          }
        }
      }
      content = content.trim();
      if (!content) content = "(silence)";
      replyEl.textContent = content;
      chatMessages.push({ role: "assistant", content });
      if (chatMessages.length > 10) chatMessages = chatMessages.slice(-10);
    } catch (err) {
      replyEl.remove();
      addChatMessage("note", `Could not reach Mote: ${err.message || err}`);
    } finally {
      chatBusy = false;
      els.chatInput.disabled = false;
      els.chatSend.disabled = false;
      els.chatInput.focus();
      chatScroll();
      scheduleChatIdle();
    }
  }

  // ---- events / init --------------------------------------------------

  async function openGames() {
    if (!els.gamesOverlay) return;
    els.gamesOverlay.classList.remove("hidden");
    if (els.gameTriviaSub) {
      try {
        const res = await fetch("/api/trivia/state", { cache: "no-store" });
        if (res.ok) {
          const data = await res.json();
          const unused = Number(data.unused) || 0;
          const target = Number(data.bank_target) || 100;
          els.gameTriviaSub.textContent = data.enabled === false
            ? `Question generation is off · ${unused} ready`
            : `${unused}/${target} questions ready · 10-question quiz`;
        }
      } catch (_) {
        /* keep default subtitle */
      }
    }
  }

  function closeGames() {
    if (els.gamesOverlay) els.gamesOverlay.classList.add("hidden");
  }

  function anyGameOpen() {
    return Boolean(
      (window.TypingGame && TypingGame.isOpen()) ||
        (window.TriviaGame && TriviaGame.isOpen()) ||
        (window.TetrisGame && TetrisGame.isOpen())
    );
  }

  function anyUiOverlayOpen() {
    return Boolean(
      !els.chatOverlay.classList.contains("hidden") ||
        (els.gamesOverlay && !els.gamesOverlay.classList.contains("hidden")) ||
        Boolean(window.MoteStoryUI && MoteStoryUI.isOpen && MoteStoryUI.isOpen()) ||
        anyGameOpen()
    );
  }

  function syncGameActivity(force = false) {
    const active = anyGameOpen();
    const now = Date.now();
    if (
      !force &&
      active === lastGameActivity &&
      (!active || now - lastGameActivitySent < 10000)
    ) {
      return;
    }
    lastGameActivity = active;
    lastGameActivitySent = now;
    fetch("/api/game/active", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: gameActivityId, active }),
      keepalive: !active,
    }).catch(() => {});
  }

  function bindEvents() {
    els.gamesBtn.addEventListener("click", openGames);
    els.gamesClose.addEventListener("click", closeGames);
    els.gamesOverlay.addEventListener("click", (event) => {
      if (event.target === els.gamesOverlay) closeGames();
    });
    els.gameTypingBtn.addEventListener("click", () => {
      closeGames();
      if (window.TypingGame) TypingGame.open();
      syncGameActivity(true);
    });
    els.gameTriviaBtn.addEventListener("click", () => {
      closeGames();
      if (window.TriviaGame) TriviaGame.open();
      syncGameActivity(true);
    });
    els.gameTetrisBtn.addEventListener("click", () => {
      closeGames();
      if (window.TetrisGame) TetrisGame.open();
      syncGameActivity(true);
    });
    els.talkBtn.addEventListener("click", openChat);
    els.chatClose.addEventListener("click", closeChat);
    els.chatOverlay.addEventListener("click", (event) => {
      if (event.target === els.chatOverlay) closeChat();
    });
    els.chatInput.addEventListener("input", resetChatIdle);
    els.chatInput.addEventListener("keydown", resetChatIdle);
    els.chatInput.addEventListener("pointerdown", resetChatIdle);
    els.chatOverlay.addEventListener("pointerdown", resetChatIdle);
    els.chatForm.addEventListener("submit", sendChat);
    els.guestbookForm.addEventListener("submit", submitGuestbook);

    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      if (window.TetrisGame && TetrisGame.isOpen()) {
        const consumed = TetrisGame.handleEscape && TetrisGame.handleEscape();
        if (!consumed) TetrisGame.close();
        return;
      }
      if (window.TriviaGame && TriviaGame.isOpen()) {
        TriviaGame.close();
        return;
      }
      if (els.gamesOverlay && !els.gamesOverlay.classList.contains("hidden")) {
        closeGames();
        return;
      }
      if (window.TypingGame && TypingGame.isOpen()) {
        TypingGame.close();
        return;
      }
      if (window.MoteStoryUI && MoteStoryUI.isOpen && MoteStoryUI.isOpen()) {
        MoteStoryUI.closePanel();
        return;
      }
      if (!els.chatOverlay.classList.contains("hidden")) {
        closeChat();
      }
    });

    window.addEventListener("pagehide", () => {
      if (lastGameActivity) {
        try {
          navigator.sendBeacon(
            "/api/game/active",
            new Blob(
              [JSON.stringify({ session_id: gameActivityId, active: false })],
              { type: "application/json" }
            )
          );
        } catch (_) {
          /* ignore */
        }
      }
      if (els.deleteChatCheckbox.checked) {
        try {
          const blob = new Blob(
            [JSON.stringify({ session_id: sessionId })],
            { type: "application/json" }
          );
          navigator.sendBeacon("/api/guest/chat/delete", blob);
          navigator.sendBeacon("/api/story/chat/delete", blob);
        } catch (_) {
          /* ignore */
        }
      }
    });
  }

  function init() {
    applyMood("unsettled");
    applyScene("classic");
    updateClock();
    setInterval(updateClock, 2000);
    setInterval(() => syncGameActivity(), 1000);
    if (window.TypingGame) {
      TypingGame.init({
        randomUrl: "/api/guest/messages/random",
        scoresUrl: "/api/typing/scores",
        source: "guest",
        getSessionId: () => sessionId,
      });
    }
    if (window.TriviaGame) {
      TriviaGame.init({
        apiBase: "/api/trivia",
        source: "guest",
        getSessionId: () => sessionId,
      });
    }
    if (window.TetrisGame) {
      TetrisGame.init({ showTouch: true });
    }
    if (window.MoteStoryUI) {
      MoteStoryUI.init({
        mode: "guest",
        toast,
        onPayload: (data) => {
          if (!data) return;
          syncFromPayload(data);
          updateWeather(data);
        },
      });
    }
    if (window.MotePet) {
      MotePet.init({
        mode: "guest",
        sourceId: `guest-pet-${sessionId}`.slice(0, 64),
        anyOverlayOpen: anyUiOverlayOpen,
        onTalk: openChat,
        onGames: openGames,
        getMood: () => (motePayload && motePayload.active_mood) || "",
        getTimeInfo: currentTimeInfo,
      });
    }
    bindEvents();
    recordVisit();
    loadGuestbook();
    pollGuest();
  }

  init();
})();
