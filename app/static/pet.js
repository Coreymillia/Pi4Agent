(() => {
  "use strict";

  const MOUTH_PATHS = {
    neutral: "M4 12 Q11 2 18 12 T32 12 T46 12 T60 12 T74 12 T88 12",
    happy: "M8 8 Q50 28 92 8",
    curious: "M40 8 Q50 0 60 8 Q60 20 50 20 Q40 20 40 8",
    sleepy: "M36 14 Q50 18 64 14",
    surprised: "M42 5 Q50 0 58 5 Q58 19 50 19 Q42 19 42 5",
    cranky: "M8 18 Q50 3 92 18",
    sad: "M10 18 Q50 5 90 18",
  };
  const EXPRESSIONS = Object.keys(MOUTH_PATHS);
  const ACTION_CLASSES = [
    "pet-action-boop",
    "pet-action-hop",
    "pet-action-zoomies",
    "pet-action-sit",
    "pet-action-look",
  ];

  const cfg = {
    mode: "local",
    sourceId: "pet-local",
    anyOverlayOpen: () => false,
    onTalk: null,
    onGames: null,
    onCycleScene: null,
    onReplayPixelJoy: null,
    getMood: () => "",
    getTimeInfo: () => null,
  };

  let els = null;
  let seq = null;
  let expressionUntil = 0;
  let expressionTimer = null;
  let emoteTimer = null;
  let actionTimers = new Map();
  let pollTimer = null;
  let heartbeatTimer = null;
  let lastMoveDir = 0;
  let lastMoveSentAt = 0;
  let inputs = { keyboard: 0, gamepad: 0, touch: 0 };
  let gpPrev = {};
  let gpTimer = null;
  let polling = false;
  let lastAutoWalk = true;
  let bHoldCount = 0;
  let bTriggered = false;

  function collect() {
    const $ = (id) => document.getElementById(id);
    els = {
      stage: $("stage"),
      mote: $("mote"),
      wrap: document.querySelector(".mote-wrap"),
      mouthPath: document.querySelector("#mote .mouth path"),
      emote: $("pet-emote"),
      controls: $("pet-controls"),
    };
  }

  // ---- expressions / actions -----------------------------------------

  function applyExpression(name) {
    if (!els || !els.mote) return;
    const value = MOUTH_PATHS[name] ? name : "neutral";
    for (const expr of EXPRESSIONS) els.mote.classList.remove(`expr-${expr}`);
    els.mote.classList.add(`expr-${value}`);
    if (els.mouthPath) els.mouthPath.setAttribute("d", MOUTH_PATHS[value]);
  }

  function baseExpression() {
    if (els && els.stage && els.stage.classList.contains("sleeping")) return "sleepy";
    const time = cfg.getTimeInfo ? cfg.getTimeInfo() : null;
    if (time && time.label === "Night") return "sleepy";
    const mood = String((cfg.getMood && cfg.getMood()) || "").toLowerCase();
    if (/(crank|grump|irritat|annoy|angry)/.test(mood)) return "cranky";
    if (/(sad|melanchol|lonely|wistful|nostalgic)/.test(mood)) return "sad";
    if (/(happy|joy|content|amused|playful|excited)/.test(mood)) return "happy";
    if (/(surpris|shock)/.test(mood)) return "surprised";
    if (/(curious|inquisit|thoughtful|dreamy)/.test(mood)) return "curious";
    return "neutral";
  }

  function flashExpression(name, ms) {
    expressionUntil = Date.now() + ms;
    applyExpression(name);
    if (expressionTimer) clearTimeout(expressionTimer);
    expressionTimer = setTimeout(() => {
      expressionTimer = null;
      refreshExpression();
    }, ms + 30);
  }

  function refreshExpression() {
    if (Date.now() >= expressionUntil) {
      applyExpression(baseExpression());
    }
  }

  const HEART_SVG =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#ff5c85" d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>';

  function showEmote(symbol, kind) {
    if (!els || !els.emote) return;
    if (emoteTimer) clearTimeout(emoteTimer);
    els.emote.className = `pet-emote ${kind || ""}`;
    if (kind === "heart") els.emote.innerHTML = HEART_SVG;
    else els.emote.textContent = symbol;
    els.emote.classList.remove("hidden");
    // restart the float animation
    void els.emote.offsetWidth;
    els.emote.classList.add("show");
    emoteTimer = setTimeout(() => {
      emoteTimer = null;
      els.emote.classList.remove("show");
      els.emote.classList.add("hidden");
    }, 1350);
  }

  function clearActionClasses() {
    if (!els) return;
    for (const cls of ACTION_CLASSES) els.stage.classList.remove(cls);
    for (const timer of actionTimers.values()) clearTimeout(timer);
    actionTimers.clear();
  }

  function setActionClass(cls, ms) {
    if (!els) return;
    els.stage.classList.add(cls);
    const timer = setTimeout(() => {
      actionTimers.delete(cls);
      if (els) els.stage.classList.remove(cls);
    }, ms);
    actionTimers.set(cls, timer);
  }

  function playAction(action) {
    if (!els) return;
    if (action === "toggle_auto_walk") {
      clearActionClasses();
      flashExpression(lastAutoWalk ? "happy" : "sleepy", 1400);
      showEmote(lastAutoWalk ? "ON" : "OFF", "walk");
    } else if (action === "boop") {
      clearActionClasses();
      setActionClass("pet-action-boop", 600);
      flashExpression("happy", 2500);
      showEmote("♥", "heart");
    } else if (action === "hop") {
      clearActionClasses();
      setActionClass("pet-action-hop", 700);
      flashExpression("happy", 1000);
    } else if (action === "zoomies") {
      clearActionClasses();
      setActionClass("pet-action-zoomies", 1800);
      flashExpression("surprised", 1800);
      showEmote("»", "spark");
    } else if (action === "sit") {
      clearActionClasses();
      setActionClass("pet-action-sit", 7000);
      flashExpression("sleepy", 7000);
      showEmote("z", "sleep");
    } else if (action === "look") {
      clearActionClasses();
      setActionClass("pet-action-look", 3500);
      flashExpression("curious", 3500);
      showEmote("?", "curious");
    }
  }

  function updateMovement(data) {
    if (!els || !els.stage) return;
    const moving = Boolean(data && data.moving);
    const direction = Number((data && data.direction) || 0);
    els.stage.classList.toggle("pet-moving-left", moving && direction < 0);
    els.stage.classList.toggle("pet-moving-right", moving && direction > 0);
    els.stage.classList.toggle("pet-walking", moving);
  }

  function applyPetState(data, animateAction = true) {
    if (!data) return;
    const previousSeq = seq;
    if (data.auto_walk !== undefined) lastAutoWalk = Boolean(data.auto_walk);
    updateMovement(data);
    if (typeof data.seq === "number") {
      const isFirst = seq === null;
      seq = data.seq;
      if (!isFirst && animateAction && data.seq !== previousSeq && data.last_action) {
        playAction(data.last_action);
      }
    }
    refreshExpression();
  }

  // ---- network --------------------------------------------------------

  async function pollState() {
    if (polling) return;
    polling = true;
    try {
      const res = await fetch("/api/pet/state", { cache: "no-store" });
      if (res.ok) applyPetState(await res.json());
    } catch (_) {
      /* ignore */
    } finally {
      polling = false;
    }
  }

  async function sendAction(action) {
    if (cfg.anyOverlayOpen && cfg.anyOverlayOpen()) return;
    try {
      const res = await fetch("/api/pet/action", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source_id: cfg.sourceId, action }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const previousSeq = seq;
      seq = typeof data.seq === "number" ? data.seq : seq;
      updateMovement(data);
      if (data.seq !== previousSeq) playAction(data.last_action || action);
    } catch (_) {
      // Keep the interaction responsive even if the network blips.
      playAction(action);
    }
  }

  async function pushMove(direction, force = false) {
    const now = Date.now();
    if (!force && direction === lastMoveDir && (direction === 0 || now - lastMoveSentAt < 800)) {
      return;
    }
    lastMoveDir = direction;
    lastMoveSentAt = now;
    try {
      const res = await fetch("/api/pet/move", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source_id: cfg.sourceId, direction }),
      });
      if (res.ok) {
        const data = await res.json();
        if (seq === null && typeof data.seq === "number") seq = data.seq;
        updateMovement(data);
      }
    } catch (_) {
      /* ignore */
    }
  }

  function recomputeMove(force = false) {
    const dir = Math.max(-1, Math.min(1, (inputs.keyboard || 0) + (inputs.gamepad || 0) + (inputs.touch || 0)));
    pushMove(dir, force);
  }

  function setInput(kind, value) {
    if (inputs[kind] === value) return;
    inputs[kind] = value;
    recomputeMove();
  }

  function releaseAllInputs() {
    let changed = false;
    for (const key of Object.keys(inputs)) {
      if (inputs[key] !== 0) {
        inputs[key] = 0;
        changed = true;
      }
    }
    if (changed) recomputeMove();
  }

  // ---- guest controls / click ----------------------------------------

  function bindControls() {
    if (!els || !els.controls) return;
    for (const button of els.controls.querySelectorAll("button")) {
      if (button.dataset.petMove != null) {
        const dir = Number(button.dataset.petMove) || 0;
        const down = (event) => {
          event.preventDefault();
          if (event.currentTarget.setPointerCapture) {
            try { event.currentTarget.setPointerCapture(event.pointerId); } catch (_) {}
          }
          setInput("touch", dir);
        };
        const up = (event) => {
          if (event) event.preventDefault();
          setInput("touch", 0);
        };
        button.addEventListener("pointerdown", down);
        button.addEventListener("pointerup", up);
        button.addEventListener("pointercancel", up);
        button.addEventListener("lostpointercapture", up);
      } else if (button.dataset.petAction) {
        button.addEventListener("click", (event) => {
          event.preventDefault();
          sendAction(button.dataset.petAction);
        });
      }
    }
  }

  function bindMoteClick() {
    if (!els || !els.wrap) return;
    els.wrap.addEventListener("pointerdown", (event) => {
      if (cfg.anyOverlayOpen && cfg.anyOverlayOpen()) return;
      event.preventDefault();
      sendAction("boop");
    });
  }

  // ---- keyboard (local Mote) -----------------------------------------

  function onKeyDown(event) {
    if (cfg.mode !== "local") return;
    if (cfg.anyOverlayOpen && cfg.anyOverlayOpen()) return;
    const tag = (event.target && event.target.tagName) || "";
    if (["INPUT", "TEXTAREA", "SELECT"].includes(tag)) return;
    if (event.key === "Escape" || event.key === "f" || event.key === "F") return;
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      setInput("keyboard", -1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      setInput("keyboard", 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (!event.repeat) sendAction("hop");
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!event.repeat) sendAction("sit");
    } else if (event.key === " ") {
      event.preventDefault();
      if (!event.repeat) sendAction("boop");
    } else if (event.key === "r" || event.key === "R") {
      event.preventDefault();
      if (!event.repeat && cfg.onReplayPixelJoy) cfg.onReplayPixelJoy();
    }
  }

  function onKeyUp(event) {
    if (cfg.mode !== "local") return;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      setInput("keyboard", 0);
    }
  }

  // ---- gamepad --------------------------------------------------------

  function pollGamepad() {
    if (!els) return;
    if (cfg.anyOverlayOpen && cfg.anyOverlayOpen()) {
      if (inputs.gamepad !== 0) setInput("gamepad", 0);
      gpPrev = {};
      return;
    }
    let pads = [];
    try {
      pads = navigator.getGamepads ? Array.from(navigator.getGamepads()) : [];
    } catch (_) {
      pads = [];
    }
    let gp = null;
    for (const pad of pads) {
      if (pad && pad.connected) {
        gp = pad;
        break;
      }
    }
    if (!gp) {
      if (inputs.gamepad !== 0) setInput("gamepad", 0);
      gpPrev = {};
      return;
    }
    const pressed = (index) => {
      const button = gp.buttons && gp.buttons[index];
      return Boolean(button && (button.pressed || button.value > 0.5));
    };
    const axis = (index) => Number((gp.axes && gp.axes[index]) || 0);

    const left = pressed(14) || axis(0) < -0.45;
    const right = pressed(15) || axis(0) > 0.45;
    let dir = 0;
    if (left && !right) dir = -1;
    else if (right && !left) dir = 1;
    if (dir !== inputs.gamepad) setInput("gamepad", dir);

    const now = {
      up: pressed(12) || axis(1) < -0.65,
      down: pressed(13) || axis(1) > 0.65,
      a: pressed(0),
      b: pressed(1),
      x: pressed(2),
      y: pressed(3),
      lb: pressed(4),
      rb: pressed(5),
      start: pressed(9),
      back: pressed(8),
    };
    if (now.up && !gpPrev.up) sendAction("hop");
    if (now.down && !gpPrev.down) sendAction("sit");
    if (now.a && !gpPrev.a) sendAction("boop");
    if (now.x && !gpPrev.x) sendAction("zoomies");
    if (now.y && !gpPrev.y) sendAction("look");
    if (now.lb && !gpPrev.lb) sendAction("toggle_auto_walk");
    if (now.rb && !gpPrev.rb && cfg.onReplayPixelJoy) cfg.onReplayPixelJoy();
    if (now.start && !gpPrev.start && cfg.onGames) cfg.onGames();
    if (now.back && !gpPrev.back && cfg.onCycleScene) cfg.onCycleScene();
    if (!now.b) {
      bHoldCount = 0;
      bTriggered = false;
    } else {
      bHoldCount += 1;
      // Require ~180ms of solid press so controller spikes don't open Talk.
      if (!bTriggered && bHoldCount >= 3) {
        bTriggered = true;
        if (cfg.onTalk) cfg.onTalk();
      }
    }
    gpPrev = now;
  }

  // ---- lifecycle ------------------------------------------------------

  function init(options = {}) {
    Object.assign(cfg, options);
    collect();
    applyExpression(baseExpression());
    bindControls();
    bindMoteClick();
    if (cfg.mode === "local") {
      document.addEventListener("keydown", onKeyDown);
      document.addEventListener("keyup", onKeyUp);
    }
    window.addEventListener("blur", releaseAllInputs);
    window.addEventListener("pagehide", () => {
      releaseAllInputs();
      try {
        navigator.sendBeacon(
          "/api/pet/move",
          new Blob(
            [JSON.stringify({ source_id: cfg.sourceId, direction: 0 })],
            { type: "application/json" }
          )
        );
      } catch (_) {
        /* ignore */
      }
    });
    pollTimer = setInterval(pollState, 350);
    gpTimer = setInterval(pollGamepad, 60);
    heartbeatTimer = setInterval(() => {
      if (cfg.anyOverlayOpen && cfg.anyOverlayOpen()) {
        releaseAllInputs();
        return;
      }
      if (lastMoveDir !== 0) recomputeMove(true);
      refreshExpression();
    }, 800);
    pollState();
  }

  window.MotePet = { init, sendAction };
})();
