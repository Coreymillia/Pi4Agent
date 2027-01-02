(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  let els = null;
  let lastIds = { local: null, cloud: null, shared: null };
  let popTimers = { local: null, cloud: null, shared: null };

  function collect() {
    els = {
      stage: $("stage"),
      scene: $("scene"),
      localPresence: document.querySelector(".presence-local"),
      cloudPresence: $("companion-cloud"),
      localBubble: document.querySelector(".presence-local .thought-area"),
      cloudBubble: document.querySelector(".presence-cloud .thought-area"),
      localText: $("thought"),
      cloudText: $("companion-cloud-text"),
      shared: $("companion-shared"),
      sharedName: $("companion-shared-name"),
      sharedText: $("companion-shared-text"),
    };
  }

  function setBubble(key, textEl, bubbleEl, text, id) {
    if (!textEl) return;
    const display = String(text || "").trim() || "…";
    if (textEl.textContent !== display) textEl.textContent = display;
    if (id != null && lastIds[key] !== id) {
      lastIds[key] = id;
      if (bubbleEl) {
        bubbleEl.classList.remove("pop");
        // restart animation
        void bubbleEl.offsetWidth;
        bubbleEl.classList.add("pop");
        if (popTimers[key]) clearTimeout(popTimers[key]);
        popTimers[key] = setTimeout(() => {
          if (bubbleEl) bubbleEl.classList.remove("pop");
          popTimers[key] = null;
        }, 520);
      }
    }
  }

  function render(payload) {
    if (!els) collect();
    if (!els || !els.stage) return false;
    const companion = (payload && payload.companion) || null;
    const enabled = Boolean(companion && companion.enabled);
    const mode = companion && companion.mode === "cloud" ? "cloud" : "pair";
    const bubbleMode =
      companion && companion.bubble_mode === "double" ? "double" : "single";

    els.stage.classList.toggle("companion-active", enabled);
    els.stage.classList.toggle(
      "companion-mode-cloud",
      enabled && mode === "cloud"
    );
    els.stage.classList.toggle(
      "companion-bubble-single",
      enabled && bubbleMode === "single"
    );
    els.stage.classList.toggle(
      "companion-bubble-double",
      enabled && bubbleMode === "double"
    );
    if (!enabled) return false;

    const messages = Array.isArray(companion.messages) ? companion.messages : [];
    let local = null;
    let cloud = null;
    let latest = null;
    for (const item of messages) {
      if (!item || !item.text) continue;
      latest = item;
      if (item.speaker === "local") local = item;
      else if (item.speaker === "cloud") cloud = item;
    }

    if (els.localText) els.localText.classList.remove("placeholder");
    if (mode !== "cloud") {
      setBubble(
        "local",
        els.localText,
        els.localBubble,
        local && local.text,
        local ? local.id : null
      );
    }
    setBubble(
      "cloud",
      els.cloudText,
      els.cloudBubble,
      cloud && cloud.text,
      cloud ? cloud.id : null
    );

    const thinkingSpeaker = companion.thinking_speaker || "";
    const active =
      thinkingSpeaker ||
      companion.active_speaker ||
      (latest ? latest.speaker : "");
    const sharedSpeaker = latest
      ? latest.speaker
      : thinkingSpeaker || companion.next_speaker || (mode === "cloud" ? "cloud" : "local");
    if (bubbleMode === "single" && els.shared && els.sharedText && els.sharedName) {
      const label = sharedSpeaker === "cloud" ? "Groq" : "Mote";
      if (els.sharedName.textContent !== label) {
        els.sharedName.textContent = label;
      }
      els.shared.classList.toggle("speaker-cloud", sharedSpeaker === "cloud");
      els.shared.classList.toggle("speaker-local", sharedSpeaker !== "cloud");
      els.shared.classList.toggle(
        "thinking",
        !latest && Boolean(thinkingSpeaker)
      );
      setBubble(
        "shared",
        els.sharedText,
        els.shared,
        latest ? latest.text : "…",
        latest ? latest.id : null
      );
    }

    if (els.localPresence) {
      els.localPresence.classList.toggle(
        "speaking",
        mode !== "cloud" && active === "local"
      );
      els.localPresence.classList.toggle("thinking", thinkingSpeaker === "local");
    }
    if (els.cloudPresence) {
      els.cloudPresence.classList.toggle(
        "speaking",
        mode === "cloud" || active === "cloud"
      );
      els.cloudPresence.classList.toggle("thinking", thinkingSpeaker === "cloud");
    }
    return true;
  }

  window.MoteCompanion = { render };
})();
