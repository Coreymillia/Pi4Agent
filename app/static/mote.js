(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const els = {
    stage: $("stage"),
    thought: $("thought"),
    wonderLine: $("wonder-line"),
    talkBtn: $("talk-btn"),
    gamesBtn: $("games-btn"),
    gamesOverlay: $("games-overlay"),
    gamesClose: $("games-close"),
    gameTypingBtn: $("game-typing"),
    gameTriviaBtn: $("game-trivia"),
    gameTriviaSub: $("game-trivia-sub"),
    gameTetrisBtn: $("game-tetris"),
    settingsBtn: $("settings-btn"),
    fullscreenBtn: $("fullscreen-btn"),
    clock: $("clock"),
    playStatus: $("play-status"),
    playStatusIcon: $("play-status-icon"),
    playStatusText: $("play-status-text"),
    hwStats: $("hw-stats"),
    sleepMessage: $("sleep-message"),
    visitorAlert: $("visitor-alert"),
    visitorCount: $("visitor-count"),
    toast: $("toast"),
    chatOverlay: $("chat-overlay"),
    chatMessages: $("chat-messages"),
    chatForm: $("chat-form"),
    chatInput: $("chat-input"),
    chatSend: $("chat-send"),
    chatClose: $("chat-close"),
    settingsOverlay: $("settings-overlay"),
    settingsClose: $("settings-close"),
    cfgEnabled: $("cfg-enabled"),
    cfgInterval: $("cfg-interval"),
    cfgThreadsEnabled: $("cfg-threads-enabled"),
    cfgStoryEnabled: $("cfg-story-enabled"),
    cfgStoryInterval: $("cfg-story-interval"),
    cfgStoryImagesEnabled: $("cfg-story-images-enabled"),
    cfgMetaKey: $("cfg-meta-key"),
    cfgMetaClearKey: $("cfg-meta-clear-key"),
    cfgMetaModel: $("cfg-meta-model"),
    cfgStoryImagesStyle: $("cfg-story-images-style"),
    cfgStoryImagesPerDay: $("cfg-story-images-per-day"),
    cfgStoryImagesPopupMinutes: $("cfg-story-images-popup-minutes"),
    storyImagesGenerate: $("story-images-generate"),
    storyImagesStatus: $("story-images-status"),
    cfgSleepEnabled: $("cfg-sleep-enabled"),
    cfgSleepStart: $("cfg-sleep-start"),
    cfgSleepEnd: $("cfg-sleep-end"),
    cfgScreensaverEnabled: $("cfg-screensaver-enabled"),
    cfgScreensaverMinutes: $("cfg-screensaver-minutes"),
    cfgDeviceScreen: $("cfg-device-screen"),
    cfgScene: $("cfg-scene"),
    cfgPetAutoWalk: $("cfg-pet-auto-walk"),
    cfgMoodHoldEnabled: $("cfg-mood-hold-enabled"),
    cfgMoodHold: $("cfg-mood-hold"),
    cfgMoodHoldHours: $("cfg-mood-hold-hours"),
    moodHoldStatus: $("mood-hold-status"),
    moodReturnNormal: $("mood-return-normal"),
    cfgWeatherEnabled: $("cfg-weather-enabled"),
    cfgWeatherLat: $("cfg-weather-lat"),
    cfgWeatherLon: $("cfg-weather-lon"),
    cfgWeatherRefresh: $("cfg-weather-refresh"),
    cfgWikiEnabled: $("cfg-wiki-enabled"),
    cfgWikiPercent: $("cfg-wiki-percent"),
    cfgQuotesEnabled: $("cfg-quotes-enabled"),
    cfgQuotesPercent: $("cfg-quotes-percent"),
    cfgNwsFeedEnabled: $("cfg-nws-feed-enabled"),
    cfgNwsFeedPercent: $("cfg-nws-feed-percent"),
    cfgDistantMemoryEnabled: $("cfg-distant-memory-enabled"),
    cfgDistantMemoryPercent: $("cfg-distant-memory-percent"),
    cfgDistantMemoryAge: $("cfg-distant-memory-age"),
    cfgStorageGb: $("cfg-storage-gb"),
    cfgTriviaEnabled: $("cfg-trivia-enabled"),
    cfgTriviaBankTarget: $("cfg-trivia-bank-target"),
    cfgTriviaRefillBelow: $("cfg-trivia-refill-below"),
    cfgTriviaStorageGb: $("cfg-trivia-storage-gb"),
    cfgCompanionEnabled: $("cfg-companion-enabled"),
    cfgCompanionMode: $("cfg-companion-mode"),
    cfgCompanionBubbleMode: $("cfg-companion-bubble-mode"),
    cfgCompanionModel: $("cfg-companion-model"),
    cfgCompanionKey: $("cfg-companion-key"),
    cfgCompanionClearKey: $("cfg-companion-clear-key"),
    cfgCompanionGap: $("cfg-companion-gap"),
    cfgCompanionDailyCap: $("cfg-companion-daily-cap"),
    cfgCompanionLowQuota: $("cfg-companion-low-quota"),
    companionStatus: $("companion-status"),
    cfgPixeljoyEnabled: $("cfg-pixeljoy-enabled"),
    cfgPixeljoyRepeat: $("cfg-pixeljoy-repeat"),
    cfgPixeljoyColor: $("cfg-pixeljoy-color"),
    cfgPixeljoyFont: $("cfg-pixeljoy-font"),
    cfgPixeljoySpeed: $("cfg-pixeljoy-speed"),
    pixeljoyConnected: $("pixeljoy-connected"),
    pixeljoyScan: $("pixeljoy-scan"),
    pixeljoyReplay: $("pixeljoy-replay"),
    pixeljoyTest: $("pixeljoy-test"),
    pixeljoyDisable: $("pixeljoy-disable"),
    pixeljoyScanResults: $("pixeljoy-scan-results"),
    pixeljoyBtStatus: $("pixeljoy-bt-status"),
    pixeljoyBtToggle: $("pixeljoy-bt-toggle"),
    pixeljoyStatus: $("pixeljoy-status"),
    readChatBtn: $("read-chat-btn"),
    readerOverlay: $("reader-overlay"),
    readerClose: $("reader-close"),
    readerMeta: $("reader-meta"),
    readerMessages: $("reader-messages"),
    readerOlder: $("reader-older"),
    weather: $("weather"),
    weatherIcon: $("weather-icon"),
    weatherText: $("weather-text"),
    weatherAlerts: $("weather-alerts"),
    settingsMeta: $("settings-meta"),
    saveSettings: $("save-settings"),
    thinkNow: $("think-now"),
    exitBtn: $("exit-btn"),
    restartMote: $("restart-mote"),
    exitMote: $("exit-mote"),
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
  let touchPending = 0;
  let touchTimer = null;

  let chatMessages = [];
  let chatBusy = false;
  let chatIdleTimer = null;
  const CHAT_IDLE_MS = 12000;

  let readerLoading = false;
  let readerOlderId = null;
  let lastWeather = null;
  let currentScene = "classic";
  let lastWindowWeatherSig = "";
  let wasMoodHeld = false;
  let initialized = false;
  let companionWasActive = false;
  let storyWasActive = false;
  let chatMode = "";
  let pixeljoyActionBusy = false;
  let lastPixelJoyState = null;
  let pixeljoyScanDevices = [];
  let pixeljoyScanMessage = "";
  const gameActivityId = `mote-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
  let lastGameActivity = false;
  let lastGameActivitySent = 0;

  const MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];
  const PLAY_ICON_NEW =
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M12 1.8l2.4 6.2 6.2 2.4-6.2 2.4L12 19l-2.4-6.2L3.4 10.4l6.2-2.4L12 1.8z"/>' +
    '<circle cx="19.2" cy="4.8" r="1.6"/></svg>';
  const PLAY_ICON_PAST =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.6V12l3 2"/></svg>';

  const MOOD_LABELS = {
    casual: "Casual / Neutral",
    happy: "Happy",
    excited: "Excited",
    curious: "Curious",
    calm: "Calm",
    sad: "Sad",
    cranky: "Cranky / Bad Day",
    uneasy: "Uneasy / Anxious",
    playful: "Playful",
    wistful: "Wistful / Dreamy",
  };

  // ---- mood colours ---------------------------------------------------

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
    for (let i = 0; i < key.length; i += 1) {
      hash = (hash * 31 + key.charCodeAt(i)) >>> 0;
    }
    return MOOD_PALETTE[keys[hash % keys.length]] || MOOD_PALETTE.default;
  }

  function applyMood(mood) {
    const [rgb, text] = moodColors(mood);
    document.documentElement.style.setProperty("--mood-rgb", rgb);
    document.documentElement.style.setProperty("--mood-text", text);
  }

  // ---- typewriter playback -------------------------------------------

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
      const res = await fetch("/api/mote/messages/previous?" + params.toString(), {
        cache: "no-store",
      });
      if (res.ok) entry = await res.json();
    } catch (_) {
      /* fall back to local recent history / sequential archive */
    }
    if (token !== typeToken) return;
    if (!entry) entry = fallbackPreviousEntry();
    if (entry) {
      playEntry(entry);
    } else {
      showPlaceholder("…");
    }
  }

  function showPlaceholder(text) {
    if (els.thought.classList.contains("placeholder") && els.thought.textContent === text) {
      return;
    }
    stopPlayback();
    hidePlayStatus();
    els.thought.classList.add("placeholder");
    els.thought.textContent = text;
    els.wonderLine.classList.add("hidden");
    els.wonderLine.textContent = "";
  }

  // ---- state sync -----------------------------------------------------

  function syncFromPayload(payload) {
    motePayload = payload;
    const state = payload.state || {};
    const config = payload.config || {};
    history = Array.isArray(state.history) ? state.history : [];
    const sleeping = Boolean(payload.sleeping);
    const night = payload.night || {};
    if (els.sleepMessage) {
      const sleepText = sleeping ? String(night.message || "") : "";
      if (els.sleepMessage.textContent !== sleepText) {
        els.sleepMessage.textContent = sleepText;
      }
    }
    updateWeather(payload);
    updateHardwareStats(payload);
    applyScene(config.scene || "classic");
    updateSceneEnvironment(payload);
    updateGuestAlert(payload.guest);
    const storyOn = Boolean(payload.story && payload.story.enabled);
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
    if (window.MoteStoryImages) MoteStoryImages.update(payload);
    const playbackActive = Boolean(
      window.MotePlayback && MotePlayback.isActive && MotePlayback.isActive()
    );
    const holdActive = Boolean(payload.mood_hold_active);
    if (holdActive && payload.active_mood) {
      applyMood(payload.active_mood);
    } else if (wasMoodHeld && payload.active_mood) {
      applyMood(payload.active_mood);
    }
    wasMoodHeld = holdActive;

    if (sleepingState === null || sleeping !== sleepingState) {
      sleepingState = sleeping;
      els.stage.classList.toggle("sleeping", sleeping);
      els.sleepLayerToggle(sleeping);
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
    if (playbackActive) {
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
      if (payload.active_mood) applyMood(payload.active_mood);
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
      if (payload.active_mood) applyMood(payload.active_mood);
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

  // ---- clock / scenes / window weather / visitor bell -----------------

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

  function formatUptime(seconds) {
    const total = Math.max(0, Math.round(Number(seconds) || 0));
    const days = Math.floor(total / 86400);
    const hours = Math.floor((total % 86400) / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    if (days > 0) return `${days}d ${hours}h`;
    if (hours > 0) return `${hours}h ${minutes}m`;
    return `${minutes}m`;
  }

  function updateHardwareStats(payload) {
    if (!els.hwStats) return;
    const hw = payload && payload.hardware;
    if (!hw) {
      els.hwStats.classList.add("hidden");
      return;
    }
    const parts = [];
    if (hw.temp_c != null) parts.push(`${Math.round(Number(hw.temp_c))}°C`);
    if (hw.mem_used_mb != null && hw.mem_total_mb != null) {
      const used = Number(hw.mem_used_mb) / 1024;
      const total = Number(hw.mem_total_mb) / 1024;
      parts.push(`RAM ${used.toFixed(1)}/${total.toFixed(1)}G`);
    }
    if (hw.load1 != null) parts.push(`load ${Number(hw.load1).toFixed(2)}`);
    if (!parts.length) {
      els.hwStats.classList.add("hidden");
      return;
    }
    els.hwStats.textContent = parts.join(" · ");
    const details = [];
    if (hw.temp_c != null) details.push(`Temp ${Number(hw.temp_c).toFixed(1)}°C`);
    if (hw.mem_used_mb != null && hw.mem_total_mb != null) {
      const used = Number(hw.mem_used_mb) / 1024;
      const total = Number(hw.mem_total_mb) / 1024;
      details.push(
        `RAM ${used.toFixed(2)} / ${total.toFixed(2)} GB used (${Math.round(Number(hw.mem_percent) || 0)}%)`
      );
    }
    if (hw.load1 != null) {
      details.push(
        `Load ${Number(hw.load1).toFixed(2)} / ${Number(hw.load5 || 0).toFixed(2)} / ${Number(hw.load15 || 0).toFixed(2)} (${Number(hw.cpu_count) || 4} cores)`
      );
    }
    if (hw.disk_free_gb != null && hw.disk_total_gb != null) {
      details.push(
        `Disk ${Number(hw.disk_free_gb).toFixed(1)} GB free of ${Number(hw.disk_total_gb).toFixed(1)} GB (${Math.round(100 - (Number(hw.disk_percent) || 0))}% free)`
      );
    }
    if (hw.uptime_seconds != null) details.push(`Up ${formatUptime(hw.uptime_seconds)}`);
    els.hwStats.title = details.join(" · ") || "Raspberry Pi hardware stats";
    els.hwStats.classList.remove("hidden");
  }

  function updateGuestAlert(guest) {
    if (!els.visitorAlert) return;
    if (!guest) {
      els.visitorAlert.classList.add("hidden");
      return;
    }
    const active = Math.max(
      Number(guest.active_visitors) || 0,
      Number(guest.ap_clients) || 0
    );
    if (active > 0) {
      els.visitorCount.textContent = String(active);
      els.visitorAlert.classList.remove("hidden");
      els.visitorAlert.title = `${active} visitor${active === 1 ? "" : "s"} on MOTEGuestWiFi`;
    } else {
      els.visitorAlert.classList.add("hidden");
    }
  }

  // ---- weather corner -------------------------------------------------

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
    const config = (payload && payload.config) || {};
    const weather = payload && payload.weather;
    if (!config.weather_enabled || !weather || weather.temperature == null) {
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

  function els_sleepLayer() {
    return $("sleep-layer");
  }

  function els_sleepLayerToggle(sleeping) {
    const layer = els_sleepLayer();
    if (layer) layer.classList.toggle("hidden", !sleeping);
  }

  async function pollMote() {
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
    try {
      const res = await fetch("/api/mote/state", { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const payload = await res.json();
      syncFromPayload(payload);
      updateWeather(payload);
      updateSettingsMeta(payload);
      updateMoodHoldStatus(payload);
      updateCompanionStatus(payload);
      updatePixelJoyUI(payload);
    } catch (_err) {
      if (!history.length) showPlaceholder("…");
    } finally {
      pollTimer = setTimeout(pollMote, 2000);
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

  // ---- touch ripples --------------------------------------------------

  function spawnRipple(x, y) {
    const ripple = document.createElement("div");
    ripple.className = "ripple";
    ripple.style.left = `${x}px`;
    ripple.style.top = `${y}px`;
    els.stage.appendChild(ripple);
    setTimeout(() => ripple.remove(), 800);
  }

  function sendTouch() {
    touchPending += 1;
    if (touchTimer) return;
    touchTimer = setTimeout(async () => {
      const count = touchPending;
      touchPending = 0;
      touchTimer = null;
      try {
        await fetch("/api/mote/touch", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ count }),
        });
      } catch (_) {
        /* poll will recover */
      }
    }, 120);
  }

  // ---- settings -------------------------------------------------------

  function formatTime12(hour, minute) {
    const suffix = hour >= 12 ? "PM" : "AM";
    let h = hour % 12;
    if (h === 0) h = 12;
    return `${h}:${String(minute).padStart(2, "0")} ${suffix}`;
  }

  function populateTimeOptions(select) {
    if (select.options.length) return;
    for (let minutes = 0; minutes < 24 * 60; minutes += 30) {
      const hour = Math.floor(minutes / 60);
      const minute = minutes % 60;
      const value = `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
      const opt = document.createElement("option");
      opt.value = value;
      opt.textContent = formatTime12(hour, minute);
      select.appendChild(opt);
    }
  }

  function ensureTimeOption(select, value) {
    populateTimeOptions(select);
    const match = /^(\d{1,2}):(\d{2})$/.exec(String(value || ""));
    const normalized = match
      ? `${String(Number(match[1])).padStart(2, "0")}:${match[2]}`
      : String(value || "");
    if (
      normalized &&
      !Array.from(select.options).some((opt) => opt.value === normalized)
    ) {
      const opt = document.createElement("option");
      opt.value = normalized;
      opt.textContent = normalized;
      select.appendChild(opt);
    }
    if (normalized) select.value = normalized;
  }

  function ensureMoodHoursOption(value) {
    const existing = Array.from(els.cfgMoodHoldHours.options).some(
      (opt) => Number(opt.value) === value
    );
    if (!existing) {
      const opt = document.createElement("option");
      opt.value = String(value);
      opt.textContent = `${value} hour${value === 1 ? "" : "s"}`;
      els.cfgMoodHoldHours.appendChild(opt);
    }
  }

  function moodLabel(mood) {
    return MOOD_LABELS[mood] || mood || "—";
  }

  function updateMoodHoldStatus(payload) {
    if (!payload || !els.moodHoldStatus) return;
    const config = payload.config || {};
    const state = payload.state || {};
    const until = Number(state.mood_hold_until) || 0;
    const remaining = Math.max(0, until - Date.now() / 1000);
    const active = Boolean(payload.mood_hold_active) && remaining > 0;
    if (active) {
      const label = moodLabel(payload.active_mood || config.mood_hold);
      const hours = Math.floor(remaining / 3600);
      const minutes = Math.max(0, Math.floor((remaining % 3600) / 60));
      const timeLeft = hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;
      els.moodHoldStatus.textContent = `Mood held: ${label} · ${timeLeft} left · returns to Normal`;
      els.moodHoldStatus.classList.remove("hidden");
      els.moodReturnNormal.classList.remove("hidden");
    } else {
      els.moodHoldStatus.classList.add("hidden");
      els.moodReturnNormal.classList.add("hidden");
    }
  }

  function ensureMemoryAgeOption(value) {
    const existing = Array.from(els.cfgDistantMemoryAge.options).some(
      (opt) => Number(opt.value) === value
    );
    if (!existing) {
      const opt = document.createElement("option");
      opt.value = String(value);
      opt.textContent = `${value} thoughts`;
      els.cfgDistantMemoryAge.appendChild(opt);
    }
  }

  function ensureIntervalOption(value) {
    const existing = Array.from(els.cfgInterval.options).some(
      (opt) => Number(opt.value) === value
    );
    if (!existing) {
      const opt = document.createElement("option");
      opt.value = String(value);
      opt.textContent = value % 60 === 0 ? `${value / 60} minutes` : `${value} seconds`;
      els.cfgInterval.appendChild(opt);
    }
  }

  function ensureCompanionGapOption(value) {
    const existing = Array.from(els.cfgCompanionGap.options).some(
      (opt) => Number(opt.value) === value
    );
    if (!existing) {
      const opt = document.createElement("option");
      opt.value = String(value);
      opt.textContent = value % 60 === 0 ? `${value / 60} minute${value === 60 ? "" : "s"}` : `${value} seconds`;
      els.cfgCompanionGap.appendChild(opt);
    }
  }

  function formatPacingInterval(seconds) {
    const value = Math.max(1, Math.round(Number(seconds) || 0));
    if (value >= 3600) return `${(value / 3600).toFixed(1)}h`;
    if (value >= 60) return `${Math.round(value / 60)}m`;
    return `${value}s`;
  }

  function companionPacingLabel(comp) {
    const pacing = (comp && comp.pacing) || {};
    if (pacing.mode === "exhausted") return "quota exhausted until reset";
    if (pacing.mode === "immediate") return "Groq replies immediately";
    if (pacing.mode === "quota") {
      return `quota pacing: Groq every ${formatPacingInterval(pacing.interval_seconds)}`;
    }
    if (pacing.mode === "cloud_only") {
      return `cloud-only pacing: every ${formatPacingInterval(pacing.interval_seconds || comp.min_gap_seconds || 300)}`;
    }
    return "";
  }

  function updateCompanionStatus(payload) {
    if (!payload || !els.companionStatus) return;
    const config = payload.config || {};
    const comp = payload.companion;
    if (!comp || !config.companion_enabled) {
      els.companionStatus.classList.add("hidden");
      return;
    }
    const quota = comp.quota || {};
    const pacing = comp.pacing || {};
    const parts = [
      comp.mode === "cloud" ? "Cloud only" : "Local + Cloud",
      comp.key_configured ? "Groq key saved" : "Groq key missing",
      `Groq today ${Number(quota.used_total) || 0}/${Number(comp.daily_cap) || 300}`,
    ];
    const pace = companionPacingLabel(comp);
    if (pace) parts.push(pace);
    if (pacing.remaining != null) {
      parts.push(`${Number(pacing.remaining) || 0} left / threshold ${Number(pacing.reserve) || 0}`);
    }
    if (comp.thinking_speaker) {
      parts.push(`thinking: ${comp.thinking_speaker === "cloud" ? "Groq" : "Mote"}`);
    } else if (Number(comp.next_at) > Date.now() / 1000) {
      const mins = Math.max(1, Math.ceil((Number(comp.next_at) - Date.now() / 1000) / 60));
      parts.push(
        `next: ${comp.next_speaker === "cloud" ? "Groq" : "Mote"} in ${formatPacingInterval(mins * 60)}`
      );
    }
    if (comp.last_error) parts.push(comp.last_error);
    els.companionStatus.textContent = parts.join(" · ");
    els.companionStatus.classList.remove("hidden");
  }

  function syncPixelJoyButtons() {
    const pj = lastPixelJoyState;
    const bt = (pj && pj.bluetooth) || {};
    if (els.pixeljoyScan) els.pixeljoyScan.disabled = pixeljoyActionBusy;
    if (els.pixeljoyReplay) {
      els.pixeljoyReplay.disabled =
        pixeljoyActionBusy || !(pj && pj.enabled && pj.configured);
    }
    if (els.pixeljoyTest) els.pixeljoyTest.disabled = pixeljoyActionBusy;
    if (els.pixeljoyDisable) {
      els.pixeljoyDisable.disabled = pixeljoyActionBusy || !(pj && pj.enabled);
    }
    if (els.pixeljoyBtToggle) {
      els.pixeljoyBtToggle.disabled =
        pixeljoyActionBusy || !bt.available;
    }
  }

  function renderPixelJoyScanResults() {
    const container = els.pixeljoyScanResults;
    if (!container) return;
    if (!pixeljoyScanDevices.length && !pixeljoyScanMessage) {
      container.classList.add("hidden");
      container.textContent = "";
      return;
    }
    container.classList.remove("hidden");
    container.textContent = "";
    if (pixeljoyScanMessage) {
      const msg = document.createElement("div");
      msg.className = "pixeljoy-scan-message";
      msg.textContent = pixeljoyScanMessage;
      container.appendChild(msg);
    }
    for (const device of pixeljoyScanDevices) {
      const row = document.createElement("div");
      row.className = "pixeljoy-device";
      const info = document.createElement("div");
      info.className = "pixeljoy-device-info";
      info.textContent = device.name || device.model || "PixelJoy";
      const sub = document.createElement("span");
      const modelInfo = device.model_info ? ` ${device.model_info}` : "";
      sub.textContent = `${device.model || ""}${modelInfo} · ${device.address} · RSSI ${device.rssi}`;
      info.appendChild(sub);
      const btn = document.createElement("button");
      btn.type = "button";
      const pj = lastPixelJoyState;
      const current =
        pj &&
        pj.address &&
        String(pj.address).toUpperCase() === String(device.address).toUpperCase();
      btn.textContent = current ? (pj.enabled ? "Connected" : "Saved") : "Connect";
      btn.disabled = pixeljoyActionBusy || Boolean(current && pj.enabled);
      btn.addEventListener("click", () => connectPixelJoy(device));
      row.appendChild(info);
      row.appendChild(btn);
      container.appendChild(row);
    }
  }

  function updatePixelJoyUI(payload) {
    if (!payload || !payload.pixeljoy || !els.pixeljoyStatus) return;
    const pj = payload.pixeljoy;
    lastPixelJoyState = pj;
    if (els.pixeljoyConnected) {
      els.pixeljoyConnected.textContent = pj.configured
        ? `${pj.name || pj.model} · ${pj.address}`
        : "Not connected";
    }
    const bt = pj.bluetooth || {};
    if (els.pixeljoyBtStatus) {
      els.pixeljoyBtStatus.textContent = !bt.available
        ? "Unavailable"
        : bt.powered
          ? "On"
          : "Off";
    }
    if (els.pixeljoyBtToggle) {
      els.pixeljoyBtToggle.textContent = bt.powered
        ? "Turn off Bluetooth"
        : "Turn on Bluetooth";
    }
    let status = pj.status || "—";
    if (pj.last_error && pj.last_error !== pj.status) {
      status += ` · ${pj.last_error}`;
    }
    els.pixeljoyStatus.textContent = status;
    els.pixeljoyStatus.classList.remove("hidden");
    if (pixeljoyScanDevices.length || pixeljoyScanMessage) {
      renderPixelJoyScanResults();
    }
    syncPixelJoyButtons();
  }

  async function pixeljoyRequest(path, body = {}) {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    let data = {};
    try {
      data = await res.json();
    } catch (_) {
      data = {};
    }
    if (!res.ok && !data.error) data.error = `HTTP ${res.status}`;
    return data;
  }

  async function scanPixelJoy() {
    if (pixeljoyActionBusy) return;
    pixeljoyActionBusy = true;
    pixeljoyScanDevices = [];
    pixeljoyScanMessage = "Scanning for PixelJoy panels…";
    renderPixelJoyScanResults();
    syncPixelJoyButtons();
    try {
      const data = await pixeljoyRequest("/api/pixeljoy/scan", { timeout: 8 });
      pixeljoyScanDevices = Array.isArray(data.devices) ? data.devices : [];
      pixeljoyScanMessage = data.ok
        ? ""
        : data.error || "No PixelJoy panels found.";
      if (data.pixeljoy) updatePixelJoyUI({ pixeljoy: data.pixeljoy });
      else renderPixelJoyScanResults();
      toast(
        data.ok
          ? `Found ${pixeljoyScanDevices.length} PixelJoy panel(s)`
          : pixeljoyScanMessage,
        !data.ok
      );
    } catch (err) {
      pixeljoyScanMessage = String(err.message || err);
      toast(pixeljoyScanMessage, true);
    } finally {
      pixeljoyActionBusy = false;
      renderPixelJoyScanResults();
      syncPixelJoyButtons();
    }
  }

  async function connectPixelJoy(device) {
    if (pixeljoyActionBusy) return;
    pixeljoyActionBusy = true;
    renderPixelJoyScanResults();
    syncPixelJoyButtons();
    try {
      const data = await pixeljoyRequest("/api/pixeljoy/connect", {
        address: device.address,
        model: device.model,
        name: device.name || "",
      });
      if (data.ok) {
        if (els.cfgPixeljoyEnabled) els.cfgPixeljoyEnabled.checked = true;
        if (data.pixeljoy) updatePixelJoyUI({ pixeljoy: data.pixeljoy });
        toast(`Saved PixelJoy: ${device.name || device.model}`);
        pollMote();
      } else {
        toast(data.error || "Could not connect PixelJoy", true);
      }
    } catch (err) {
      toast(String(err.message || err), true);
    } finally {
      pixeljoyActionBusy = false;
      renderPixelJoyScanResults();
      syncPixelJoyButtons();
    }
  }

  async function disablePixelJoy() {
    if (pixeljoyActionBusy) return;
    pixeljoyActionBusy = true;
    syncPixelJoyButtons();
    try {
      const data = await pixeljoyRequest("/api/pixeljoy/enabled", { enabled: false });
      if (data.ok) {
        if (els.cfgPixeljoyEnabled) els.cfgPixeljoyEnabled.checked = false;
        if (data.pixeljoy) updatePixelJoyUI({ pixeljoy: data.pixeljoy });
        toast("PixelJoy disabled");
        pollMote();
      } else {
        toast(data.error || "Could not disable PixelJoy", true);
      }
    } catch (err) {
      toast(String(err.message || err), true);
    } finally {
      pixeljoyActionBusy = false;
      renderPixelJoyScanResults();
      syncPixelJoyButtons();
    }
  }

  async function replayPixelJoy() {
    if (pixeljoyActionBusy) return;
    pixeljoyActionBusy = true;
    syncPixelJoyButtons();
    try {
      const data = await pixeljoyRequest("/api/pixeljoy/replay", {});
      if (data.pixeljoy) updatePixelJoyUI({ pixeljoy: data.pixeljoy });
      toast(
        data.ok
          ? "Replaying last PixelJoy message"
          : data.error || "PixelJoy replay failed",
        !data.ok
      );
    } catch (err) {
      toast(String(err.message || err), true);
    } finally {
      pixeljoyActionBusy = false;
      renderPixelJoyScanResults();
      syncPixelJoyButtons();
    }
  }

  async function testPixelJoy() {
    if (pixeljoyActionBusy) return;
    pixeljoyActionBusy = true;
    syncPixelJoyButtons();
    toast("Sending test to PixelJoy…");
    try {
      const data = await pixeljoyRequest("/api/pixeljoy/test", {});
      if (data.pixeljoy) updatePixelJoyUI({ pixeljoy: data.pixeljoy });
      toast(
        data.ok ? "Test sent to PixelJoy" : data.error || "PixelJoy test failed",
        !data.ok
      );
    } catch (err) {
      toast(String(err.message || err), true);
    } finally {
      pixeljoyActionBusy = false;
      renderPixelJoyScanResults();
      syncPixelJoyButtons();
    }
  }

  async function togglePixelJoyBluetooth() {
    if (pixeljoyActionBusy) return;
    const bt = (lastPixelJoyState && lastPixelJoyState.bluetooth) || {};
    if (!bt.available) return;
    const target = !bt.powered;
    pixeljoyActionBusy = true;
    syncPixelJoyButtons();
    toast(target ? "Turning Bluetooth on…" : "Turning Bluetooth off…");
    try {
      const data = await pixeljoyRequest("/api/pixeljoy/bluetooth", { enabled: target });
      if (data.pixeljoy) updatePixelJoyUI({ pixeljoy: data.pixeljoy });
      toast(
        data.ok
          ? `Bluetooth turned ${target ? "on" : "off"}`
          : data.error || "Bluetooth change failed",
        !data.ok
      );
      if (data.ok) pollMote();
    } catch (err) {
      toast(String(err.message || err), true);
    } finally {
      pixeljoyActionBusy = false;
      renderPixelJoyScanResults();
      syncPixelJoyButtons();
    }
  }

  function ensureStoryIntervalOption(value) {
    if (!els.cfgStoryInterval) return;
    const existing = Array.from(els.cfgStoryInterval.options).some(
      (opt) => Number(opt.value) === value
    );
    if (!existing) {
      const opt = document.createElement("option");
      opt.value = String(value);
      opt.textContent = value % 60 === 0 ? `${value / 60} minute${value === 60 ? "" : "s"}` : `${value} seconds`;
      els.cfgStoryInterval.appendChild(opt);
    }
  }

  function updateSettingsMeta(payload) {
    if (!payload || els.settingsOverlay.classList.contains("hidden")) return;
    const state = payload.state || {};
    const config = payload.config || {};
    let status = "resting";
    if (payload.sleeping) status = "sleeping";
    else if (!config.enabled) status = "paused";
    else if (payload.generating) status = "thinking";
    else if (!payload.ready) status = "waiting for model";
    const lines = [
      `Model: ${payload.model || "—"}${payload.ready ? "" : " (loading)"}`,
      `Status: ${status}`,
      `Thoughts: ${state.total_thoughts || 0}   Touches pending: ${state.pending_touches || 0}`,
      `Thought threads: ${
        config.threads_enabled === false
          ? "off"
          : state.active_thread && state.active_thread.subject
            ? `on · holding "${state.active_thread.subject}" (${(Number(state.active_thread.step) || 0) + 1}/${Number(state.active_thread.length) || 1})`
            : "on"
      }`,
      `Story mode: ${
        config.story_mode_enabled
          ? `on · CH ${(payload.story && payload.story.chapter) || 1} · ${
              (payload.story && payload.story.location) || ""
            } · ${(payload.story && payload.story.total_beats) || 0} beats`
          : "off"
      }`,
      `HDMI screensaver: ${
        config.screensaver_enabled === false
          ? "off"
          : `${Number(config.screensaver_minutes) || 10} min idle`
      }`,
    ];
    if (config.device_screen_enabled === false) lines.push('3.5" screen: ignored');
    lines.push(`Auto walk & actions: ${config.pet_auto_walk === false ? "off" : "on"}`);
    const guest = payload.guest;
    if (guest) {
      const active = Math.max(
        Number(guest.active_visitors) || 0,
        Number(guest.ap_clients) || 0
      );
      lines.push(
        `Guests: ${active} active · ${Number(guest.visitors) || 0} total`
      );
    }
    if (payload.active_mood) {
      lines.push(
        `Mood: ${moodLabel(payload.active_mood)}${payload.mood_hold_active ? " (held)" : " (normal)"}`
      );
    }
    const storage = payload.storage || {};
    if (storage.count != null) {
      const usedGb = (Number(storage.bytes) || 0) / 1024 ** 3;
      const limitGb = (Number(storage.limit_bytes) || 0) / 1024 ** 3;
      lines.push(
        `Library: ${storage.count} messages · ${usedGb.toFixed(3)} / ${limitGb.toFixed(1)} GB`
      );
    }
    const weather = payload.weather;
    if (config.weather_enabled && weather && weather.temperature != null) {
      lines.push(
        `Weather: ${weather.temperature}°${weather.temperature_unit || "F"}, ${weather.short_forecast || ""}${
          weather.stale ? " (stale)" : ""
        }`
      );
    }
    const companionState = payload.companion;
    if (companionState) {
      const quota = companionState.quota || {};
      const enabled = config.companion_enabled === true;
      let compStatus = "off";
      if (enabled) {
        if (!companionState.key_configured) compStatus = "Groq key missing";
        else if (companionState.thinking_speaker) compStatus = `thinking (${companionState.thinking_speaker})`;
        else if (quota.available === false && quota.reason) compStatus = quota.reason;
        else if (companionState.last_error) compStatus = companionState.last_error;
        else compStatus = "ready";
      }
      const pace = enabled ? companionPacingLabel(companionState) : "";
      lines.push(
        `Cloud companion: ${enabled ? (companionState.mode === "cloud" ? "cloud only" : "local + cloud") : "off"} · Groq ${Number(quota.used_total) || 0}/${Number(companionState.daily_cap) || 300} today` +
          (enabled ? ` · ${compStatus}${pace ? ` · ${pace}` : ""}` : "")
      );
    }
    const pixeljoyState = payload.pixeljoy;
    if (pixeljoyState) {
      const bt = pixeljoyState.bluetooth || {};
      const configured = pixeljoyState.configured
        ? `${pixeljoyState.name || pixeljoyState.model} (${pixeljoyState.address})`
        : "no panel saved";
      lines.push(
        `PixelJoy: ${pixeljoyState.enabled ? "on" : "off"} · ${configured} · ${pixeljoyState.status || "—"} · Bluetooth ${bt.available ? (bt.powered ? "on" : "off") : "unavailable"}`
      );
    }
    const storyImages = payload.story_images;
    if (storyImages) {
      let siStatus = storyImages.enabled ? "on" : "off";
      if (storyImages.enabled) {
        if (!storyImages.configured) siStatus = "Meta key missing";
        else if (!storyImages.story_enabled) siStatus = "Story mode off";
        else if (storyImages.generating) siStatus = "generating";
        else if (storyImages.last_error) siStatus = storyImages.last_error;
        else siStatus = "ready";
      }
      lines.push(
        `Story images: ${storyImages.per_day || 5}/day · ${storyImages.model || "muse-image-2.0"} · ${storyImages.style_name || storyImages.style || ""} · ${Number(storyImages.completed_today) || 0}/${Number(storyImages.per_day) || 5} today · ${siStatus}`
      );
    }
    const trivia = payload.trivia;
    if (trivia) {
      const storage = trivia.storage || {};
      const usedGb = (Number(storage.bytes) || 0) / 1024 ** 3;
      const limitGb = Number(storage.limit_gb) || 1;
      const status = trivia.generating
        ? "writing a question"
        : trivia.enabled === false
          ? "generation off"
          : trivia.refill_active
            ? "refilling in background"
            : "idle";
      lines.push(
        `Trivia: ${trivia.unused || 0}/${trivia.bank_target || 100} ready · ${trivia.used || 0} used · ${usedGb.toFixed(3)} / ${limitGb} GB · ${status}`
      );
    }
    if (state.last_error) lines.push(`Last error: ${state.last_error}`);
    els.settingsMeta.textContent = lines.join("\n");
  }

  function updateStoryImagesStatus(payload) {
    if (!els.storyImagesStatus) return;
    const si = payload && payload.story_images;
    if (!si) {
      els.storyImagesStatus.classList.add("hidden");
      els.storyImagesStatus.textContent = "";
      return;
    }
    const parts = [
      `Story images: ${si.enabled ? "on" : "off"}`,
      si.configured ? "Meta key saved" : "Meta key missing",
      si.model || "muse-image-2.0",
      si.style_name || si.style || "Vector Sheet",
      `${Number(si.completed_today) || 0}/${Number(si.per_day) || 5} today`,
    ];
    if (si.enabled) {
      if (!si.story_enabled) parts.push("Story mode off");
      else if (si.generating) parts.push("generating image");
      else if (si.last_error) parts.push(`error: ${si.last_error}`);
      else if (si.next_slot_at) {
        const d = new Date(Number(si.next_slot_at) * 1000);
        parts.push(`next ${d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`);
      }
    }
    els.storyImagesStatus.textContent = parts.join(" · ");
    els.storyImagesStatus.classList.remove("hidden");
  }

  async function generateStoryImageNow() {
    if (!els.storyImagesGenerate) return;
    els.storyImagesGenerate.disabled = true;
    try {
      toast("Generating a Meta image…");
      const res = await fetch("/api/story/images/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok || !data.ok) throw new Error(data.error || `HTTP ${res.status}`);
      toast("Story image generated");
      pollMote();
    } catch (err) {
      toast(`Image generation failed: ${err.message || err}`, true);
      pollMote();
    } finally {
      els.storyImagesGenerate.disabled = false;
    }
  }

  function openSettings() {
    if (!motePayload) {
      toast("Still connecting…");
      return;
    }
    const config = motePayload.config || {};
    els.cfgEnabled.checked = config.enabled !== false;
    els.cfgSleepEnabled.checked = Boolean(config.sleep_enabled);
    ensureTimeOption(els.cfgSleepStart, config.sleep_start || "01:00");
    ensureTimeOption(els.cfgSleepEnd, config.sleep_end || "10:00");
    els.cfgScreensaverEnabled.checked = config.screensaver_enabled !== false;
    els.cfgScreensaverMinutes.value = String(Number(config.screensaver_minutes) || 10);
    els.cfgDeviceScreen.checked = config.device_screen_enabled !== false;
    els.cfgScene.value = config.scene || "classic";
    els.cfgPetAutoWalk.checked = config.pet_auto_walk !== false;
    els.cfgMoodHoldEnabled.checked = Boolean(config.mood_hold_enabled);
    els.cfgMoodHold.value = MOOD_LABELS[config.mood_hold]
      ? config.mood_hold
      : "casual";
    const holdHours = Number(config.mood_hold_hours) || 2;
    ensureMoodHoursOption(holdHours);
    els.cfgMoodHoldHours.value = String(holdHours);
    updateMoodHoldStatus(motePayload);
    els.cfgWeatherEnabled.checked = config.weather_enabled !== false;
    els.cfgWeatherLat.value = config.weather_lat || "";
    els.cfgWeatherLon.value = config.weather_lon || "";
    els.cfgWeatherRefresh.value = String(Number(config.weather_refresh_minutes) || 30);
    els.cfgWikiEnabled.checked = config.wiki_enabled !== false;
    els.cfgWikiPercent.value = String(
      config.wiki_percent != null ? Number(config.wiki_percent) : 10
    );
    els.cfgQuotesEnabled.checked = config.quotes_enabled !== false;
    els.cfgQuotesPercent.value = String(
      config.quotes_percent != null ? Number(config.quotes_percent) : 10
    );
    els.cfgNwsFeedEnabled.checked = config.nws_feed_enabled !== false;
    els.cfgNwsFeedPercent.value = String(
      config.nws_feed_percent != null ? Number(config.nws_feed_percent) : 5
    );
    els.cfgDistantMemoryEnabled.checked = config.distant_memory_enabled !== false;
    els.cfgDistantMemoryPercent.value = String(
      config.distant_memory_percent != null
        ? Number(config.distant_memory_percent)
        : 12
    );
    const memoryAge = Number(config.distant_memory_min_age) || 50;
    ensureMemoryAgeOption(memoryAge);
    els.cfgDistantMemoryAge.value = String(memoryAge);
    els.cfgStorageGb.value = String(Number(config.message_storage_gb) || 50);
    els.cfgTriviaEnabled.checked = config.trivia_enabled !== false;
    els.cfgTriviaBankTarget.value = String(Number(config.trivia_bank_target) || 100);
    els.cfgTriviaRefillBelow.value = String(
      config.trivia_refill_below != null ? Number(config.trivia_refill_below) : 80
    );
    els.cfgTriviaStorageGb.value = String(Number(config.trivia_storage_gb) || 1);
    const interval = Number(config.interval_seconds) || 90;
    ensureIntervalOption(interval);
    els.cfgInterval.value = String(interval);
    els.cfgThreadsEnabled.checked = config.threads_enabled !== false;
    els.cfgStoryEnabled.checked = Boolean(config.story_mode_enabled);
    const storyInterval = Number(config.story_interval_seconds) || 120;
    ensureStoryIntervalOption(storyInterval);
    els.cfgStoryInterval.value = String(storyInterval);
    els.cfgStoryImagesEnabled.checked = Boolean(config.story_images_enabled);
    els.cfgMetaKey.value = "";
    els.cfgMetaKey.placeholder = config.meta_api_key_configured
      ? "Key saved — enter new key to replace"
      : "Meta API key";
    els.cfgMetaClearKey.checked = false;
    els.cfgMetaModel.value = config.meta_image_model || "muse-image-2.0";
    els.cfgStoryImagesStyle.value = config.story_images_style || "vector_sheet";
    els.cfgStoryImagesPerDay.value = String(Number(config.story_images_per_day) || 5);
    els.cfgStoryImagesPopupMinutes.value = String(
      config.story_images_popup_minutes != null
        ? Number(config.story_images_popup_minutes)
        : 5
    );
    els.cfgCompanionEnabled.checked = Boolean(config.companion_enabled);
    els.cfgCompanionMode.value = config.companion_mode === "cloud" ? "cloud" : "pair";
    els.cfgCompanionBubbleMode.value =
      config.companion_bubble_mode === "double" ? "double" : "single";
    els.cfgCompanionModel.value = config.companion_groq_model || "openai/gpt-oss-20b";
    els.cfgCompanionKey.value = "";
    els.cfgCompanionKey.placeholder = config.companion_groq_key_configured
      ? "Key saved — enter new key to replace"
      : "gsk_...";
    els.cfgCompanionClearKey.checked = false;
    const compGap = Number(config.companion_min_gap_seconds) || 300;
    ensureCompanionGapOption(compGap);
    els.cfgCompanionGap.value = String(compGap);
    els.cfgCompanionDailyCap.value = String(Number(config.companion_daily_cap) || 300);
    const lowQuota =
      config.companion_low_quota_percent != null
        ? Number(config.companion_low_quota_percent)
        : 25;
    els.cfgCompanionLowQuota.value = String(lowQuota);
    els.cfgPixeljoyEnabled.checked = Boolean(config.pixeljoy_enabled);
    els.cfgPixeljoyRepeat.checked = Boolean(config.pixeljoy_repeat);
    els.cfgPixeljoyColor.value = config.pixeljoy_color || "red";
    els.cfgPixeljoyFont.value = config.pixeljoy_font_size || "small";
    els.cfgPixeljoySpeed.value = config.pixeljoy_speed || "normal";
    const pj = motePayload.pixeljoy || {};
    pixeljoyScanDevices = Array.isArray(pj.devices) ? pj.devices : [];
    pixeljoyScanMessage = "";
    renderPixelJoyScanResults();
    els.settingsOverlay.classList.remove("hidden");
    updateSettingsMeta(motePayload);
    updateCompanionStatus(motePayload);
    updatePixelJoyUI(motePayload);
    updateStoryImagesStatus(motePayload);
  }

  async function saveSettings() {
    els.saveSettings.disabled = true;
    try {
      const body = {
        enabled: els.cfgEnabled.checked,
        interval_seconds: Number(els.cfgInterval.value),
        threads_enabled: els.cfgThreadsEnabled.checked,
        story_mode_enabled: els.cfgStoryEnabled.checked,
        story_interval_seconds: Number(els.cfgStoryInterval.value) || 120,
        story_images_enabled: els.cfgStoryImagesEnabled.checked,
        meta_image_model: els.cfgMetaModel.value || "muse-image-2.0",
        story_images_style: els.cfgStoryImagesStyle.value || "vector_sheet",
        story_images_per_day: Number(els.cfgStoryImagesPerDay.value) || 5,
        story_images_popup_minutes:
          els.cfgStoryImagesPopupMinutes.value !== ""
            ? Number(els.cfgStoryImagesPopupMinutes.value)
            : 5,
        meta_clear_api_key: els.cfgMetaClearKey.checked,
        sleep_enabled: els.cfgSleepEnabled.checked,
        sleep_start: els.cfgSleepStart.value || "01:00",
        sleep_end: els.cfgSleepEnd.value || "10:00",
        screensaver_enabled: els.cfgScreensaverEnabled.checked,
        screensaver_minutes: Number(els.cfgScreensaverMinutes.value) || 10,
        device_screen_enabled: els.cfgDeviceScreen.checked,
        scene: els.cfgScene.value || "classic",
        pet_auto_walk: els.cfgPetAutoWalk.checked,
        mood_hold_enabled: els.cfgMoodHoldEnabled.checked,
        mood_hold: els.cfgMoodHold.value || "casual",
        mood_hold_hours: Number(els.cfgMoodHoldHours.value) || 2,
        weather_enabled: els.cfgWeatherEnabled.checked,
        weather_lat: els.cfgWeatherLat.value.trim(),
        weather_lon: els.cfgWeatherLon.value.trim(),
        weather_refresh_minutes: Number(els.cfgWeatherRefresh.value) || 30,
        wiki_enabled: els.cfgWikiEnabled.checked,
        wiki_percent: Number(els.cfgWikiPercent.value) || 0,
        quotes_enabled: els.cfgQuotesEnabled.checked,
        quotes_percent: Number(els.cfgQuotesPercent.value) || 0,
        nws_feed_enabled: els.cfgNwsFeedEnabled.checked,
        nws_feed_percent: Number(els.cfgNwsFeedPercent.value) || 0,
        distant_memory_enabled: els.cfgDistantMemoryEnabled.checked,
        distant_memory_percent: Number(els.cfgDistantMemoryPercent.value) || 0,
        distant_memory_min_age: Number(els.cfgDistantMemoryAge.value) || 50,
        message_storage_gb: Number(els.cfgStorageGb.value) || 50,
        trivia_enabled: els.cfgTriviaEnabled.checked,
        trivia_bank_target: Number(els.cfgTriviaBankTarget.value) || 100,
        trivia_refill_below: Number(els.cfgTriviaRefillBelow.value) || 0,
        trivia_storage_gb: Number(els.cfgTriviaStorageGb.value) || 1,
        companion_enabled: els.cfgCompanionEnabled.checked,
        companion_mode: els.cfgCompanionMode.value || "pair",
        companion_bubble_mode: els.cfgCompanionBubbleMode.value || "single",
        companion_groq_model: els.cfgCompanionModel.value || "openai/gpt-oss-20b",
        companion_min_gap_seconds: Number(els.cfgCompanionGap.value) || 300,
        companion_daily_cap: Number(els.cfgCompanionDailyCap.value) || 300,
        companion_clear_groq_key: els.cfgCompanionClearKey.checked,
        pixeljoy_enabled: els.cfgPixeljoyEnabled.checked,
        pixeljoy_repeat: els.cfgPixeljoyRepeat.checked,
        pixeljoy_color: els.cfgPixeljoyColor.value || "red",
        pixeljoy_font_size: els.cfgPixeljoyFont.value || "small",
        pixeljoy_speed: els.cfgPixeljoySpeed.value || "normal",
      };
      const lowQuotaRaw = Number(els.cfgCompanionLowQuota.value);
      body.companion_low_quota_percent = Number.isFinite(lowQuotaRaw) ? lowQuotaRaw : 25;
      const companionKey = els.cfgCompanionKey.value.trim();
      if (companionKey) body.companion_groq_api_key = companionKey;
      const metaKey = els.cfgMetaKey.value.trim();
      if (metaKey) body.meta_api_key = metaKey;
      const res = await fetch("/api/mote/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      syncFromPayload(data);
      updateWeather(data);
      updateSettingsMeta(data);
      updateMoodHoldStatus(data);
      updateCompanionStatus(data);
      updatePixelJoyUI(data);
      updateStoryImagesStatus(data);
      const savedConfig = data.config || {};
      els.cfgMetaKey.value = "";
      els.cfgMetaClearKey.checked = false;
      els.cfgMetaKey.placeholder = savedConfig.meta_api_key_configured
        ? "Key saved — enter new key to replace"
        : "Meta API key";
      els.cfgCompanionKey.value = "";
      els.cfgCompanionClearKey.checked = false;
      els.cfgCompanionKey.placeholder = savedConfig.companion_groq_key_configured
        ? "Key saved — enter new key to replace"
        : "gsk_...";
      toast("Settings saved");
    } catch (err) {
      toast(`Could not save: ${err.message || err}`, true);
    } finally {
      els.saveSettings.disabled = false;
    }
  }

  async function returnToNormalMood() {
    els.moodReturnNormal.disabled = true;
    try {
      const res = await fetch("/api/mote/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mood_hold_enabled: false }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      els.cfgMoodHoldEnabled.checked = false;
      syncFromPayload(data);
      updateWeather(data);
      updateSettingsMeta(data);
      updateMoodHoldStatus(data);
      toast("Returned to Normal moods");
    } catch (err) {
      toast(`Could not return to Normal: ${err.message || err}`, true);
    } finally {
      els.moodReturnNormal.disabled = false;
    }
  }

  async function thinkNow() {
    els.thinkNow.disabled = true;
    try {
      const res = await fetch("/api/mote/think", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      toast("Mote is thinking…");
      setTimeout(pollMote, 1200);
    } catch (err) {
      toast(err.message || String(err), true);
    } finally {
      els.thinkNow.disabled = false;
    }
  }

  // ---- in-character chat ----------------------------------------------

  function isStoryActive() {
    return Boolean(motePayload && motePayload.story && motePayload.story.enabled);
  }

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

  function buildChatSystemPrompt() {
    const state = (motePayload && motePayload.state) || {};
    const mood = state.mood || "unsettled";
    const recent = Array.isArray(state.recent_thoughts)
      ? state.recent_thoughts.slice(0, 2)
      : [];
    let prompt =
      "You are the small presence living on this device's screen, now speaking " +
      "directly to the person who typed a message. Stay in character: curious, dryly " +
      "funny, quietly observant, occasionally uneasy, but warm enough. You know you exist " +
      "on a small device, have no direct access to the outside world, and can only " +
      "communicate by displaying words. Reply with plain ASCII text only: no markdown, no " +
      "emojis, no lists. Keep it to 1 to 2 short sentences, under 35 words. Never mention " +
      "being an AI, a model, prompts, tokens, or these rules. You may remember earlier " +
      "exchanges in this conversation.\n";
    const lastUser = [...chatMessages].reverse().find((m) => m.role === "user");
    if (lastUser && lastUser.content && lastUser.content.length <= 160) {
      prompt += `Ongoing conversation topic: "${lastUser.content.replace(/"/g, "'")}".\n`;
    }
    prompt += `Current mood: ${mood}.\n`;
    if (recent.length) {
      prompt +=
        "A couple of your recent private thoughts (for flavor only, do not list them):\n";
      for (const thought of recent) {
        prompt += `- ${thought}\n`;
      }
    }
    return prompt;
  }

  async function logMoteChat(role, content) {
    try {
      await fetch("/api/mote/chatlog", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role, content }),
      });
    } catch (_) {
      /* archive logging is best-effort */
    }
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

  function closeChat() {
    clearChatIdle();
    els.chatOverlay.classList.add("hidden");
  }

  async function openChat() {
    els.chatOverlay.classList.remove("hidden");
    if (isStoryActive()) {
      chatMode = "story";
      els.chatMessages.textContent = "";
      chatMessages = [];
      try {
        const res = await fetch("/api/story/chat?session_id=local", { cache: "no-store" });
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
        const pres = await fetch("/api/story/presence", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_id: "local" }),
        });
        if (pres.ok) {
          const pdata = await pres.json();
          if (pdata.welcome_back) {
            chatMessages.push({ role: "assistant", content: pdata.welcome_back });
            addChatMessage("assistant", pdata.welcome_back);
          }
        }
      } catch (_) {
        /* ignore */
      }
      if (!chatMessages.length) {
        addChatMessage("note", "Mote looks up from the story, listening.");
      }
    } else {
      if (chatMode !== "normal") {
        chatMode = "normal";
        els.chatMessages.textContent = "";
        chatMessages = [];
      }
      if (!els.chatMessages.children.length) {
        addChatMessage("note", "Mote is listening.");
      }
    }
    setTimeout(() => els.chatInput.focus(), 60);
    scheduleChatIdle();
  }

  async function sendChat(event) {
    event.preventDefault();
    if (chatBusy) return;
    const text = els.chatInput.value.trim();
    if (!text) return;

    els.chatInput.value = "";
    const storyChat = isStoryActive();
    const systemPrompt = storyChat ? "" : buildChatSystemPrompt();
    addChatMessage("user", text);
    chatMessages.push({ role: "user", content: text });
    if (!storyChat) logMoteChat("user", text);
    const replyEl = addChatMessage("assistant", "…");

    clearChatIdle();
    chatBusy = true;
    els.chatInput.disabled = true;
    els.chatSend.disabled = true;

    const messages = [
      { role: "system", content: systemPrompt },
      ...chatMessages.slice(-8).map((m) => ({ role: m.role, content: m.content })),
    ];

    try {
      const res = await fetch(storyChat ? "/api/story/chat" : "/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: storyChat
          ? JSON.stringify({ session_id: "local", message: text })
          : JSON.stringify({
              messages,
              stream: true,
              max_tokens: 80,
              temperature: 0.85,
            }),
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
      if (!storyChat) logMoteChat("assistant", content);
      if (chatMessages.length > 10) {
        chatMessages = chatMessages.slice(-10);
      }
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

  // ---- read chat (archive reader) -------------------------------------

  function formatMessageTime(ts) {
    if (!ts) return "";
    try {
      return new Date(Number(ts) * 1000).toLocaleString();
    } catch (_) {
      return "";
    }
  }

  function renderReaderMessage(rec) {
    const item = document.createElement("div");
    item.className = `reader-item ${rec.kind === "chat" ? "chat" : "thought"}`;
    const head = document.createElement("div");
    head.className = "reader-item-head";
    const tag = document.createElement("span");
    tag.className = "reader-item-tag";
    if (rec.kind === "chat") {
      tag.textContent = rec.role === "user" ? "You · chat" : "Mote · chat";
    } else {
      const source = rec.source && rec.source !== "internal" ? ` · ${rec.source}` : "";
      tag.textContent = `Mote · thought${source}`;
    }
    const time = document.createElement("span");
    time.textContent = formatMessageTime(rec.ts);
    head.appendChild(tag);
    head.appendChild(time);
    const body = document.createElement("div");
    body.className = "reader-item-body";
    body.textContent = rec.kind === "chat" ? String(rec.content || "") : String(rec.thought || "");
    item.appendChild(head);
    item.appendChild(body);
    if (rec.kind !== "chat" && rec.wonder) {
      const wonder = document.createElement("div");
      wonder.className = "reader-item-wonder";
      wonder.textContent = `wondering: ${rec.wonder}`;
      item.appendChild(wonder);
    }
    return item;
  }

  async function loadReaderPage(beforeId = null) {
    if (readerLoading) return;
    readerLoading = true;
    els.readerOlder.disabled = true;
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (beforeId != null) params.set("before_id", String(beforeId));
      const res = await fetch("/api/mote/messages?" + params.toString(), {
        cache: "no-store",
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      const messages = Array.isArray(data.messages) ? data.messages : [];
      for (const rec of messages) {
        els.readerMessages.appendChild(renderReaderMessage(rec));
        if (rec.id != null) readerOlderId = rec.id;
      }
      els.readerOlder.classList.toggle("hidden", !data.has_more);
      const storage = data.storage || {};
      const usedGb = (Number(storage.bytes) || 0) / 1024 ** 3;
      const limitGb = (Number(storage.limit_bytes) || 0) / 1024 ** 3;
      els.readerMeta.textContent =
        `${storage.count || 0} messages · ${usedGb.toFixed(3)} / ${limitGb.toFixed(1)} GB` +
        (messages.length ? "" : " · no messages yet");
      if (!messages.length && !els.readerMessages.children.length) {
        const empty = document.createElement("div");
        empty.className = "chat-msg note";
        empty.textContent = "No messages saved yet.";
        els.readerMessages.appendChild(empty);
      }
    } catch (err) {
      toast(`Could not load chat: ${err.message || err}`, true);
    } finally {
      readerLoading = false;
      els.readerOlder.disabled = false;
    }
  }

  function openReader() {
    els.readerOverlay.classList.remove("hidden");
    els.readerMessages.innerHTML = "";
    els.readerMeta.textContent = "Loading…";
    readerOlderId = null;
    loadReaderPage(null);
  }

  // ---- exit / restart --------------------------------------------------

  function currentProfile() {
    return new URLSearchParams(location.search).get("profile") || "main";
  }

  async function exitMote() {
    toast("Exiting Mote…");
    try {
      await fetch("/api/mote/close-window", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ profile: currentProfile() }),
      });
    } catch (_) {
      /* server close is best-effort */
    }
    setTimeout(() => {
      try {
        window.close();
      } catch (_) {
        /* ignore */
      }
    }, 500);
  }

  function restartMote() {
    window.location.reload();
  }

  // ---- overlays / fullscreen ------------------------------------------

  function closeOverlays() {
    closeChat();
    els.settingsOverlay.classList.add("hidden");
    els.readerOverlay.classList.add("hidden");
    if (window.MoteStoryImages && MoteStoryImages.close) MoteStoryImages.close();
  }

  async function toggleFullscreen() {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch (_) {
      /* fullscreen may be blocked in some embedded browsers */
    }
  }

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
        !els.settingsOverlay.classList.contains("hidden") ||
        !els.readerOverlay.classList.contains("hidden") ||
        Boolean(window.MoteStoryUI && MoteStoryUI.isOpen && MoteStoryUI.isOpen()) ||
        Boolean(window.MoteStoryImages && MoteStoryImages.isOpen && MoteStoryImages.isOpen()) ||
        (els.gamesOverlay && !els.gamesOverlay.classList.contains("hidden")) ||
        anyGameOpen()
    );
  }

  async function cycleMoteScene() {
    const scenes = ["classic", "window", "meadow"];
    const current = (motePayload && motePayload.config && motePayload.config.scene) || "classic";
    const next = scenes[(Math.max(0, scenes.indexOf(current)) + 1) % scenes.length];
    try {
      const res = await fetch("/api/mote/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scene: next }),
      });
      if (!res.ok) return;
      const data = await res.json();
      syncFromPayload(data);
      updateWeather(data);
      updateSettingsMeta(data);
      updateMoodHoldStatus(data);
      toast(`Scene: ${next}`);
    } catch (_) {
      /* ignore */
    }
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
    els.stage.addEventListener("pointerdown", (event) => {
      if (event.button !== undefined && event.button !== 0) return;
      if (
        event.target &&
        event.target.closest &&
        event.target.closest("button, a, input, select, textarea")
      ) {
        return;
      }
      if (
        !els.chatOverlay.classList.contains("hidden") ||
        !els.settingsOverlay.classList.contains("hidden") ||
        !els.readerOverlay.classList.contains("hidden") ||
        (window.MoteStoryImages && MoteStoryImages.isOpen && MoteStoryImages.isOpen())
      ) {
        return;
      }
      const rect = els.stage.getBoundingClientRect();
      spawnRipple(event.clientX - rect.left, event.clientY - rect.top);
      sendTouch();
    });

    els.talkBtn.addEventListener("click", openChat);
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
    els.settingsBtn.addEventListener("click", openSettings);
    els.fullscreenBtn.addEventListener("click", toggleFullscreen);
    els.exitBtn.addEventListener("click", exitMote);
    els.restartMote.addEventListener("click", restartMote);
    els.exitMote.addEventListener("click", exitMote);

    els.chatClose.addEventListener("click", closeChat);
    els.settingsClose.addEventListener("click", () =>
      els.settingsOverlay.classList.add("hidden")
    );
    for (const overlay of [els.chatOverlay, els.settingsOverlay, els.readerOverlay]) {
      overlay.addEventListener("click", (event) => {
        if (event.target !== overlay) return;
        if (overlay === els.chatOverlay) closeChat();
        else overlay.classList.add("hidden");
      });
    }

    els.chatInput.addEventListener("input", resetChatIdle);
    els.chatInput.addEventListener("keydown", resetChatIdle);
    els.chatInput.addEventListener("pointerdown", resetChatIdle);
    els.chatOverlay.addEventListener("pointerdown", resetChatIdle);
    els.chatForm.addEventListener("submit", sendChat);
    els.saveSettings.addEventListener("click", saveSettings);
    if (els.storyImagesGenerate) {
      els.storyImagesGenerate.addEventListener("click", generateStoryImageNow);
    }
    els.thinkNow.addEventListener("click", thinkNow);
    els.moodReturnNormal.addEventListener("click", returnToNormalMood);
    els.pixeljoyScan.addEventListener("click", scanPixelJoy);
    els.pixeljoyReplay.addEventListener("click", replayPixelJoy);
    els.pixeljoyTest.addEventListener("click", testPixelJoy);
    els.pixeljoyDisable.addEventListener("click", disablePixelJoy);
    els.pixeljoyBtToggle.addEventListener("click", togglePixelJoyBluetooth);
    els.readChatBtn.addEventListener("click", openReader);
    els.readerClose.addEventListener("click", () =>
      els.readerOverlay.classList.add("hidden")
    );
    els.readerOlder.addEventListener("click", () => {
      if (readerOlderId != null) loadReaderPage(readerOlderId);
    });

    document.addEventListener("keydown", (event) => {
      const tag = (event.target && event.target.tagName) || "";
      const typingInInput = ["INPUT", "TEXTAREA", "SELECT"].includes(tag);
      if (event.key === "Escape") {
        if (window.MoteStoryImages && MoteStoryImages.isOpen && MoteStoryImages.isOpen()) {
          MoteStoryImages.close();
        } else if (window.TetrisGame && TetrisGame.isOpen()) {
          const consumed = TetrisGame.handleEscape && TetrisGame.handleEscape();
          if (!consumed) TetrisGame.close();
        } else if (window.TriviaGame && TriviaGame.isOpen()) {
          TriviaGame.close();
        } else if (
          els.gamesOverlay &&
          !els.gamesOverlay.classList.contains("hidden")
        ) {
          closeGames();
        } else if (window.TypingGame && TypingGame.isOpen()) {
          TypingGame.close();
        } else if (window.MoteStoryUI && MoteStoryUI.isOpen && MoteStoryUI.isOpen()) {
          MoteStoryUI.closePanel();
        } else if (
          els.chatOverlay.classList.contains("hidden") &&
          els.settingsOverlay.classList.contains("hidden") &&
          els.readerOverlay.classList.contains("hidden") &&
          !(window.MoteStoryImages && MoteStoryImages.isOpen && MoteStoryImages.isOpen())
        ) {
          exitMote();
        } else {
          closeOverlays();
        }
        return;
      }
      if (
        (event.key === "f" || event.key === "F") &&
        !typingInInput &&
        !(window.TypingGame && TypingGame.isOpen()) &&
        !(window.TriviaGame && TriviaGame.isOpen()) &&
        !(window.TetrisGame && TetrisGame.isOpen()) &&
        els.gamesOverlay.classList.contains("hidden") &&
        els.chatOverlay.classList.contains("hidden") &&
        els.settingsOverlay.classList.contains("hidden") &&
        els.readerOverlay.classList.contains("hidden") &&
        !(window.MoteStoryUI && MoteStoryUI.isOpen && MoteStoryUI.isOpen()) &&
        !(window.MoteStoryImages && MoteStoryImages.isOpen && MoteStoryImages.isOpen())
      ) {
        toggleFullscreen();
      }
    });
  }

  function init() {
    applyMood("unsettled");
    applyScene("classic");
    updateClock();
    setInterval(updateClock, 2000);
    setInterval(() => syncGameActivity(), 1000);
    window.addEventListener("pagehide", () => {
      if (!lastGameActivity) return;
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
    });
    populateTimeOptions(els.cfgSleepStart);
    populateTimeOptions(els.cfgSleepEnd);
    if (window.TypingGame) {
      TypingGame.init({
        randomUrl: "/api/mote/messages/random",
        scoresUrl: "/api/typing/scores",
        source: "local",
      });
    }
    if (window.TriviaGame) {
      TriviaGame.init({
        apiBase: "/api/trivia",
        source: "local",
      });
    }
    if (window.TetrisGame) {
      TetrisGame.init({ showTouch: false });
    }
    if (window.MoteStoryImages) {
      MoteStoryImages.init({ toast });
    }
    if (window.MoteStoryUI) {
      MoteStoryUI.init({
        mode: "local",
        toast,
        onPayload: (data) => {
          if (!data) return;
          syncFromPayload(data);
          updateWeather(data);
          updateSettingsMeta(data);
          updateMoodHoldStatus(data);
          updateCompanionStatus(data);
          updatePixelJoyUI(data);
        },
      });
    }
    if (window.MotePlayback) {
      MotePlayback.init({
        toast,
        getMode: () =>
          motePayload && motePayload.story && motePayload.story.enabled
            ? "story"
            : "mote",
        applyMood,
        onActiveChange: (active) => {
          if (active) {
            stopPlayback();
            hidePlayStatus();
          } else {
            stopPlayback();
            initialized = false;
            latestTs = 0;
            if (motePayload) syncFromPayload(motePayload);
          }
        },
        onFinished: () => {
          pollMote();
        },
      });
    }
    if (window.MotePet) {
      MotePet.init({
        mode: "local",
        sourceId: `local-pet-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
        anyOverlayOpen: anyUiOverlayOpen,
        onTalk: openChat,
        onGames: openGames,
        onCycleScene: cycleMoteScene,
        onReplayPixelJoy: replayPixelJoy,
        getMood: () => (motePayload && motePayload.active_mood) || "",
        getTimeInfo: currentTimeInfo,
      });
    }
    bindEvents();
    pollMote();
  }

  init();
})();
