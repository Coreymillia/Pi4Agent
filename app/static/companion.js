(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  let els = null;
  let lastIds = { local: null, cloud: null };
  let popTimers = { local: null, cloud: null };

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
    els.stage.classList.toggle("companion-active", enabled);
    els.stage.classList.toggle(
      "companion-mode-cloud",
      enabled && companion && companion.mode === "cloud"
    );
    if (!enabled) return false;

    const mode = companion.mode === "cloud" ? "cloud" : "pair";
    const messages = Array.isArray(companion.messages) ? companion.messages : [];
    let local = null;
    let cloud = null;
    for (const item of messages) {
      if (!item || !item.text) continue;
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

    const active =
      companion.thinking_speaker ||
      companion.active_speaker ||
      (messages.length ? messages[messages.length - 1].speaker : "");
    if (els.localPresence) {
      els.localPresence.classList.toggle("speaking", mode !== "cloud" && active === "local");
      els.localPresence.classList.toggle("thinking", companion.thinking_speaker === "local");
    }
    if (els.cloudPresence) {
      els.cloudPresence.classList.toggle(
        "speaking",
        mode === "cloud" || active === "cloud"
      );
      els.cloudPresence.classList.toggle("thinking", companion.thinking_speaker === "cloud");
    }
    return true;
  }

  window.MoteCompanion = { render };
})();
