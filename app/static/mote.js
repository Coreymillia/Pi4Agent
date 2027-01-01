(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const els = {
    stage: $("stage"),
    thought: $("thought"),
    wonderLine: $("wonder-line"),
    talkBtn: $("talk-btn"),
    settingsBtn: $("settings-btn"),
    fullscreenBtn: $("fullscreen-btn"),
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
    cfgSleepEnabled: $("cfg-sleep-enabled"),
    cfgSleepStart: $("cfg-sleep-start"),
    cfgSleepEnd: $("cfg-sleep-end"),
    cfgScreensaverEnabled: $("cfg-screensaver-enabled"),
    cfgScreensaverMinutes: $("cfg-screensaver-minutes"),
    settingsMeta: $("settings-meta"),
    saveSettings: $("save-settings"),
    thinkNow: $("think-now"),
  };

  const MOOD_PALETTE = {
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
  let currentIndex = 0;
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

  function playEntry(entry) {
    if (!entry) return;
    stopPlayback();
    const token = typeToken;
    const fallbackMood = motePayload && motePayload.state ? motePayload.state.mood : "";
    applyMood(entry.mood || fallbackMood || "unsettled");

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
        if (!history.length) return;
        currentIndex = (currentIndex + 1) % history.length;
        playEntry(history[currentIndex]);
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

  function showPlaceholder(text) {
    if (els.thought.classList.contains("placeholder") && els.thought.textContent === text) {
      return;
    }
    stopPlayback();
    els.thought.classList.add("placeholder");
    els.thought.textContent = text;
    els.wonderLine.classList.add("hidden");
    els.wonderLine.textContent = "";
  }

  // ---- state sync -----------------------------------------------------

  function syncFromPayload(payload) {
    motePayload = payload;
    const state = payload.state || {};
    history = Array.isArray(state.history) ? state.history : [];
    const sleeping = Boolean(payload.sleeping);

    if (sleepingState === null || sleeping !== sleepingState) {
      sleepingState = sleeping;
      els.stage.classList.toggle("sleeping", sleeping);
      els.sleepLayerToggle(sleeping);
      if (sleeping) {
        stopPlayback();
        els.thought.textContent = "";
        els.thought.classList.remove("placeholder");
        els.wonderLine.classList.add("hidden");
      } else {
        latestTs = 0;
        currentIndex = 0;
      }
    }

    if (sleeping) return;

    const latest = history[0];
    if (latest && Number(latest.ts) > latestTs) {
      latestTs = Number(latest.ts);
      currentIndex = 0;
      playEntry(latest);
    } else if (!latest) {
      showPlaceholder(state.generating ? "…" : payload.ready ? "…" : "waking…");
    } else if (!typeTimer && !holdTimer && !typing) {
      playEntry(history[currentIndex] || latest);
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
      updateSettingsMeta(payload);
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
      `HDMI screensaver: ${
        config.screensaver_enabled === false
          ? "off"
          : `${Number(config.screensaver_minutes) || 10} min idle`
      }`,
    ];
    if (state.last_error) lines.push(`Last error: ${state.last_error}`);
    els.settingsMeta.textContent = lines.join("\n");
  }

  function openSettings() {
    if (!motePayload) {
      toast("Still connecting…");
      return;
    }
    const config = motePayload.config || {};
    els.cfgEnabled.checked = config.enabled !== false;
    els.cfgSleepEnabled.checked = Boolean(config.sleep_enabled);
    els.cfgSleepStart.value = config.sleep_start || "01:00";
    els.cfgSleepEnd.value = config.sleep_end || "10:00";
    els.cfgScreensaverEnabled.checked = config.screensaver_enabled !== false;
    els.cfgScreensaverMinutes.value = String(Number(config.screensaver_minutes) || 10);
    const interval = Number(config.interval_seconds) || 90;
    ensureIntervalOption(interval);
    els.cfgInterval.value = String(interval);
    els.settingsOverlay.classList.remove("hidden");
    updateSettingsMeta(motePayload);
  }

  async function saveSettings() {
    els.saveSettings.disabled = true;
    try {
      const body = {
        enabled: els.cfgEnabled.checked,
        interval_seconds: Number(els.cfgInterval.value),
        sleep_enabled: els.cfgSleepEnabled.checked,
        sleep_start: els.cfgSleepStart.value || "01:00",
        sleep_end: els.cfgSleepEnd.value || "10:00",
        screensaver_enabled: els.cfgScreensaverEnabled.checked,
        screensaver_minutes: Number(els.cfgScreensaverMinutes.value) || 10,
      };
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
      updateSettingsMeta(data);
      toast("Settings saved");
    } catch (err) {
      toast(`Could not save: ${err.message || err}`, true);
    } finally {
      els.saveSettings.disabled = false;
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

  function openChat() {
    els.chatOverlay.classList.remove("hidden");
    if (!els.chatMessages.children.length) {
      addChatMessage("note", "Mote is listening.");
    }
    setTimeout(() => els.chatInput.focus(), 60);
  }

  async function sendChat(event) {
    event.preventDefault();
    if (chatBusy) return;
    const text = els.chatInput.value.trim();
    if (!text) return;

    els.chatInput.value = "";
    const systemPrompt = buildChatSystemPrompt();
    addChatMessage("user", text);
    chatMessages.push({ role: "user", content: text });
    const replyEl = addChatMessage("assistant", "…");

    chatBusy = true;
    els.chatInput.disabled = true;
    els.chatSend.disabled = true;

    const messages = [
      { role: "system", content: systemPrompt },
      ...chatMessages.slice(-8).map((m) => ({ role: m.role, content: m.content })),
    ];

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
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
    }
  }

  // ---- overlays / fullscreen ------------------------------------------

  function closeOverlays() {
    els.chatOverlay.classList.add("hidden");
    els.settingsOverlay.classList.add("hidden");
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
        !els.settingsOverlay.classList.contains("hidden")
      ) {
        return;
      }
      const rect = els.stage.getBoundingClientRect();
      spawnRipple(event.clientX - rect.left, event.clientY - rect.top);
      sendTouch();
    });

    els.talkBtn.addEventListener("click", openChat);
    els.settingsBtn.addEventListener("click", openSettings);
    els.fullscreenBtn.addEventListener("click", toggleFullscreen);

    els.chatClose.addEventListener("click", () => els.chatOverlay.classList.add("hidden"));
    els.settingsClose.addEventListener("click", () =>
      els.settingsOverlay.classList.add("hidden")
    );
    for (const overlay of [els.chatOverlay, els.settingsOverlay]) {
      overlay.addEventListener("click", (event) => {
        if (event.target === overlay) overlay.classList.add("hidden");
      });
    }

    els.chatForm.addEventListener("submit", sendChat);
    els.saveSettings.addEventListener("click", saveSettings);
    els.thinkNow.addEventListener("click", thinkNow);

    document.addEventListener("keydown", (event) => {
      const tag = (event.target && event.target.tagName) || "";
      const typingInInput = ["INPUT", "TEXTAREA", "SELECT"].includes(tag);
      if (event.key === "Escape") {
        closeOverlays();
        return;
      }
      if (
        (event.key === "f" || event.key === "F") &&
        !typingInInput &&
        els.chatOverlay.classList.contains("hidden") &&
        els.settingsOverlay.classList.contains("hidden")
      ) {
        toggleFullscreen();
      }
    });
  }

  function init() {
    applyMood("unsettled");
    bindEvents();
    pollMote();
  }

  init();
})();
