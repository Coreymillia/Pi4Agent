(() => {
  "use strict";

  const COLS = 10;
  const ROWS = 20;
  const HELD_ACTIONS = new Set(["left", "right", "soft_drop"]);
  const DEFAULT_HANDLING = { dasMs: 100, arrMs: 33 };
  const HANDLING_STORAGE_KEY = "pi4agent_tetris_handling_v1";

  const BASE_PIECES = [
    [[0, 0], [1, 0], [2, 0], [3, 0]],
    [[1, 0], [2, 0], [1, 1], [2, 1]],
    [[1, 0], [0, 1], [1, 1], [2, 1]],
    [[0, 0], [0, 1], [1, 1], [2, 1]],
    [[2, 0], [0, 1], [1, 1], [2, 1]],
    [[1, 0], [2, 0], [0, 1], [1, 1]],
    [[0, 0], [1, 0], [1, 1], [2, 1]],
  ];
  const PIECE_COLORS = [
    [0, 220, 225],
    [245, 220, 60],
    [175, 85, 240],
    [250, 150, 50],
    [70, 125, 250],
    [90, 220, 100],
    [240, 75, 75],
    [128, 138, 154],
  ];
  const GARBAGE_TYPE = 7;

  function attackRowsFor(cleared, tSpin) {
    if (!cleared) return 0;
    return cleared + (tSpin ? 1 : 0);
  }
  const BG_TOP = [8, 12, 24];
  const BG_BOTTOM = [16, 10, 28];
  const PANEL_FILL = "#10162a";
  const PANEL_BORDER = "#5064aa";
  const BOARD_FILL = "#080a16";
  const GRID_COLOR = "#1c223a";
  const TEXT_COLOR = "#e6ebfa";
  const TITLE_COLOR = "#6ebeff";
  const GOLD_COLOR = "#ffd269";
  const DIM_TEXT = "#8c9bc3";
  const FONT = 'ui-monospace, "DejaVu Sans Mono", Menlo, Consolas, monospace';

  const ACTION_ORDER = [
    "left", "right", "soft_drop", "hard_drop",
    "rotate_cw", "rotate_ccw", "hold", "start",
  ];
  const ACTION_LABELS = {
    left: "Move Left",
    right: "Move Right",
    soft_drop: "Soft Drop",
    hard_drop: "Hard Drop",
    rotate_cw: "Rotate CW",
    rotate_ccw: "Rotate CCW",
    hold: "Hold",
    start: "Start / Play Again",
  };
  const DEFAULT_BINDINGS = {
    left: ["key:ArrowLeft", "pad:button:14", "pad:axis:0:-1"],
    right: ["key:ArrowRight", "pad:button:15", "pad:axis:0:1"],
    soft_drop: ["key:ArrowDown", "pad:button:13", "pad:axis:1:1"],
    hard_drop: [
      "key:ArrowUp", "key:Space", "pad:button:12", "pad:axis:1:-1",
      "pad:button:1", "pad:button:5",
    ],
    rotate_cw: ["key:KeyX", "pad:button:0"],
    rotate_ccw: ["key:KeyZ", "pad:button:2"],
    hold: ["key:KeyC", "pad:button:3", "pad:button:4"],
    start: ["key:Enter", "pad:button:9"],
  };
  const BINDING_STORAGE_KEY = "pi4agent_tetris_bindings_v2";

  function cloneBindings(source) {
    const out = {};
    for (const action of ACTION_ORDER) {
      out[action] = Array.isArray(source && source[action])
        ? source[action].slice()
        : [];
    }
    return out;
  }

  function loadBindings() {
    const out = cloneBindings(DEFAULT_BINDINGS);
    try {
      if (typeof localStorage === "undefined") return out;
      const raw = JSON.parse(localStorage.getItem(BINDING_STORAGE_KEY) || "null");
      if (!raw || typeof raw !== "object") return out;
      for (const action of ACTION_ORDER) {
        if (!Array.isArray(raw[action])) continue;
        out[action] = raw[action]
          .filter(
            (b) =>
              typeof b === "string" &&
              (b.startsWith("key:") || b.startsWith("pad:"))
          )
          .slice(0, 16);
      }
    } catch (_) {
      /* ignore corrupt storage */
    }
    return out;
  }

  function saveBindings() {
    try {
      if (typeof localStorage === "undefined") return;
      localStorage.setItem(BINDING_STORAGE_KEY, JSON.stringify(bindings));
    } catch (_) {
      /* ignore storage failures */
    }
  }

  function clampInt(value, lo, hi, fallback) {
    const n = Number(value);
    if (!Number.isFinite(n)) return fallback;
    return Math.max(lo, Math.min(hi, Math.round(n)));
  }

  function loadHandling() {
    const out = { ...DEFAULT_HANDLING };
    try {
      if (typeof localStorage === "undefined") return out;
      const raw = JSON.parse(localStorage.getItem(HANDLING_STORAGE_KEY) || "null");
      if (!raw || typeof raw !== "object") return out;
      out.dasMs = clampInt(raw.dasMs, 20, 500, DEFAULT_HANDLING.dasMs);
      out.arrMs = clampInt(raw.arrMs, 10, 250, DEFAULT_HANDLING.arrMs);
    } catch (_) {
      /* ignore corrupt storage */
    }
    return out;
  }

  function saveHandling() {
    try {
      if (typeof localStorage === "undefined") return;
      localStorage.setItem(HANDLING_STORAGE_KEY, JSON.stringify(handling));
    } catch (_) {
      /* ignore storage failures */
    }
  }

  let bindings = loadBindings();
  let handling = loadHandling();
  let axisActive = {};

  const cfg = { showTouch: false };
  let els = null;
  let ctx = null;
  let layout = null;
  let canvasMetrics = null;
  let running = false;
  let raf = 0;
  let lastTime = 0;
  let keyboardHeld = new Set();
  let pressedKeys = new Set();
  let touchHeld = new Set();
  let gamepadHeld = new Set();
  let holdTimers = new Map();
  let gpActionStates = {};
  let mapOpen = false;
  let captureAction = null;
  let capturePadSnapshot = null;
  let lastGamepadName = null;
  let lastHeaderStatus = "";

  const game = {
    mode: "playing",
    variant: "normal",
    human: null,
    cpu: null,
    humanWon: false,
  };

  // ---- helpers --------------------------------------------------------

  function rotateCell(cell, rotation) {
    let x = cell[0];
    let y = cell[1];
    for (let i = 0; i < (rotation & 3); i += 1) {
      const nx = 3 - y;
      y = x;
      x = nx;
    }
    return [x, y];
  }

  function pieceCell(type, rotation, index) {
    return rotateCell(BASE_PIECES[type][index], rotation);
  }

  function fallIntervalFor(level) {
    return Math.max(0.12, 0.72 * Math.pow(0.90, Math.max(0, level - 1)));
  }

  function rgb(color, alpha) {
    const c = color || [160, 170, 190];
    if (alpha != null) return `rgba(${c[0]}, ${c[1]}, ${c[2]}, ${alpha})`;
    return `rgb(${c[0]}, ${c[1]}, ${c[2]})`;
  }

  function shade(color, factor) {
    return color.map((v) => Math.max(0, Math.min(255, Math.round(v * factor))));
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  const BLOCK_STYLE = PIECE_COLORS.map((c) => ({
    main: rgb(c),
    light: rgb(shade(c, 1.3)),
    dark: rgb(shade(c, 0.55)),
    dim: rgb(shade(c, 0.55)),
    ghostFill: rgb(c, 0.22),
    ghostStroke: rgb(c, 0.75),
  }));

  const PAD_BUTTON_NAMES = {
    0: "A", 1: "B", 2: "X", 3: "Y", 4: "LB", 5: "RB", 6: "LT", 7: "RT",
    8: "Back", 9: "Start", 10: "LS", 11: "RS", 12: "D↑", 13: "D↓",
    14: "D←", 15: "D→", 16: "Guide",
  };

  function keyLabel(code) {
    const labeled = {
      ArrowUp: "↑", ArrowDown: "↓", ArrowLeft: "←", ArrowRight: "→",
      Space: "Space", Enter: "Enter", Escape: "Esc", Backspace: "Bksp",
      Tab: "Tab", ShiftLeft: "LShift", ShiftRight: "RShift",
      ControlLeft: "LCtrl", ControlRight: "RCtrl", AltLeft: "LAlt", AltRight: "RAlt",
    };
    if (labeled[code]) return labeled[code];
    if (code.startsWith("Key")) return code.slice(3);
    if (code.startsWith("Digit")) return code.slice(5);
    if (code.startsWith("Numpad")) return "Num" + code.slice(6);
    return code;
  }

  function bindingLabel(binding) {
    if (binding.startsWith("key:")) return keyLabel(binding.slice(4));
    if (binding.startsWith("pad:button:")) {
      const idx = Number(binding.slice("pad:button:".length));
      return "Pad " + (PAD_BUTTON_NAMES[idx] || `B${idx}`);
    }
    if (binding.startsWith("pad:axis:")) {
      const parts = binding.split(":");
      const idx = Number(parts[2]);
      const sign = Number(parts[3]);
      if (idx === 0) return "Pad LS" + (sign > 0 ? "→" : "←");
      if (idx === 1) return "Pad LS" + (sign > 0 ? "↓" : "↑");
      if (idx === 2) return "Pad RS" + (sign > 0 ? "→" : "←");
      if (idx === 3) return "Pad RS" + (sign > 0 ? "↓" : "↑");
      if (idx === 4) return "Pad LT";
      if (idx === 5) return "Pad RT";
      return `Pad Axis${idx}${sign > 0 ? "+" : "-"}`;
    }
    return binding;
  }

  // ---- player logic (ported from SystemScreensavers/savers/tetris_vs_cpu.py) ----

  class Player {
    constructor(cpu, level = 1, attackMode = false) {
      this.cpu = Boolean(cpu);
      this.attacksEnabled = Boolean(attackMode);
      this.pendingAttack = 0;
      this.board = Array.from({ length: ROWS }, () => Array(COLS).fill(null));
      this.current = null;
      this.nextType = -1;
      this.holdType = -1;
      this.holdUsed = false;
      this.bag = [];
      this.bagIndex = 7;
      this.startLevel = clamp(level, 1, 15);
      this.level = this.startLevel;
      this.lines = 0;
      this.gameOver = false;
      this.lastActionRotation = false;
      this.fallAccum = 0;
      this.lockTimer = 0;
      this.aiAccum = 0;
      this.targetX = 3;
      this.targetRot = 0;
      this.tspinFlash = 0;
      this.spawnNext();
    }

    fits(type, rotation, x, y) {
      if (type < 0 || type >= 7) return false;
      for (let i = 0; i < 4; i += 1) {
        const cell = pieceCell(type, rotation, i);
        const bx = x + cell[0];
        const by = y + cell[1];
        if (bx < 0 || bx >= COLS || by >= ROWS) return false;
        if (by >= 0 && this.board[by][bx] !== null) return false;
      }
      return true;
    }

    takeBag() {
      if (this.bagIndex >= 7) {
        this.bag = [0, 1, 2, 3, 4, 5, 6];
        for (let i = this.bag.length - 1; i > 0; i -= 1) {
          const j = Math.floor(Math.random() * (i + 1));
          [this.bag[i], this.bag[j]] = [this.bag[j], this.bag[i]];
        }
        this.bagIndex = 0;
      }
      const value = this.bag[this.bagIndex];
      this.bagIndex += 1;
      return value;
    }

    spawnNext() {
      if (this.nextType < 0) this.nextType = this.takeBag();
      this.current = { type: this.nextType, x: 3, y: 0, rotation: 0 };
      this.nextType = this.takeBag();
      this.holdUsed = false;
      this.fallAccum = 0;
      this.lockTimer = 0;
      this.aiAccum = 0;
      this.lastActionRotation = false;
      if (!this.fits(this.current.type, 0, 3, 0)) {
        this.gameOver = true;
        this.current = null;
        return;
      }
      if (this.cpu) this.chooseTarget();
    }

    ghostY() {
      if (this.current === null) return 0;
      const p = this.current;
      let y = p.y;
      while (this.fits(p.type, p.rotation, p.x, y + 1)) y += 1;
      return y;
    }

    landingY(type, rotation, x) {
      let y = 0;
      while (this.fits(type, rotation, x, y + 1)) y += 1;
      return y;
    }

    evaluatePlacement(type, rotation, x, y) {
      const board = this.board.map((row) => row.slice());
      for (let i = 0; i < 4; i += 1) {
        const cell = pieceCell(type, rotation, i);
        const bx = x + cell[0];
        const by = y + cell[1];
        if (bx >= 0 && bx < COLS && by >= 0 && by < ROWS) board[by][bx] = type;
      }
      const heights = Array(COLS).fill(0);
      let holes = 0;
      for (let c = 0; c < COLS; c += 1) {
        let found = false;
        let height = 0;
        for (let r = 0; r < ROWS; r += 1) {
          if (board[r][c] !== null) {
            if (!found) {
              height = ROWS - r;
              found = true;
            }
          } else if (found) {
            holes += 1;
          }
        }
        heights[c] = height;
      }
      const aggregate = heights.reduce((a, b) => a + b, 0);
      let bumpiness = 0;
      for (let i = 1; i < COLS; i += 1) bumpiness += Math.abs(heights[i] - heights[i - 1]);
      const maxHeight = Math.max(0, ...heights);
      let completed = 0;
      for (let r = 0; r < ROWS; r += 1) {
        if (board[r].every((cell) => cell !== null)) completed += 1;
      }
      return completed * 760 - aggregate * 5 - holes * 34 - bumpiness * 8 - maxHeight * 4;
    }

    chooseTarget() {
      if (this.current === null) return;
      const type = this.current.type;
      let bestScore = -1e9;
      let bestX = this.current.x;
      let bestRot = this.current.rotation;
      for (let rot = 0; rot < 4; rot += 1) {
        for (let x = -3; x < COLS; x += 1) {
          if (!this.fits(type, rot, x, 0)) continue;
          let hasVisible = false;
          for (let i = 0; i < 4; i += 1) {
            const bx = x + pieceCell(type, rot, i)[0];
            if (bx >= 0 && bx < COLS) hasVisible = true;
          }
          if (!hasVisible) continue;
          const y = this.landingY(type, rot, x);
          const score = this.evaluatePlacement(type, rot, x, y);
          if (score > bestScore) {
            bestScore = score;
            bestX = x;
            bestRot = rot;
          }
        }
      }
      this.targetX = bestX;
      this.targetRot = bestRot;
    }

    move(dx, dy, clearRotation = false) {
      const p = this.current;
      if (p === null || !this.fits(p.type, p.rotation, p.x + dx, p.y + dy)) return false;
      p.x += dx;
      p.y += dy;
      if (dx !== 0 || clearRotation) this.lastActionRotation = false;
      if (this.lockTimer > 0) this.lockTimer = 0;
      return true;
    }

    rotate(direction) {
      const p = this.current;
      if (p === null) return false;
      if (p.type === 1) {
        this.lastActionRotation = false;
        return true;
      }
      const kicks = [
        [0, 0], [-1, 0], [1, 0], [0, -1], [-1, -1],
        [1, -1], [-2, 0], [2, 0], [0, -2], [-2, -1], [2, -1],
      ];
      const newRot = (p.rotation + (direction > 0 ? 1 : 3)) & 3;
      for (const [kx, ky] of kicks) {
        if (this.fits(p.type, newRot, p.x + kx, p.y + ky)) {
          p.x += kx;
          p.y += ky;
          p.rotation = newRot;
          this.lastActionRotation = true;
          if (this.lockTimer > 0) this.lockTimer = 0;
          return true;
        }
      }
      return false;
    }

    isTSpin() {
      const p = this.current;
      if (p === null || p.type !== 2 || !this.lastActionRotation) return false;
      const cells = [];
      for (let i = 0; i < 4; i += 1) cells.push(pieceCell(p.type, p.rotation, i));
      let center = null;
      for (let i = 0; i < cells.length; i += 1) {
        let neighbors = 0;
        for (let j = 0; j < cells.length; j += 1) {
          if (i === j) continue;
          if (Math.abs(cells[i][0] - cells[j][0]) + Math.abs(cells[i][1] - cells[j][1]) === 1) {
            neighbors += 1;
          }
        }
        if (neighbors === 3) {
          center = cells[i];
          break;
        }
      }
      if (center === null) return false;
      const cx = p.x + center[0];
      const cy = p.y + center[1];
      let corners = 0;
      for (const [dx, dy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
        const bx = cx + dx;
        const by = cy + dy;
        if (bx < 0 || bx >= COLS || by >= ROWS) corners += 1;
        else if (by >= 0 && this.board[by][bx] !== null) corners += 1;
      }
      return corners >= 3;
    }

    lock() {
      const p = this.current;
      if (p === null) return;
      const tSpin = this.isTSpin();
      for (let i = 0; i < 4; i += 1) {
        const cell = pieceCell(p.type, p.rotation, i);
        const bx = p.x + cell[0];
        const by = p.y + cell[1];
        if (bx >= 0 && bx < COLS && by >= 0 && by < ROWS) this.board[by][bx] = p.type;
      }
      const remaining = this.board.filter((row) => !row.every((cell) => cell !== null));
      const cleared = ROWS - remaining.length;
      if (cleared) {
        this.board = Array.from({ length: cleared }, () => Array(COLS).fill(null)).concat(remaining);
      }
      if (tSpin) this.tspinFlash = 1.4;
      if (this.attacksEnabled && cleared > 0) {
        this.pendingAttack += attackRowsFor(cleared, tSpin);
      }
      this.lines += cleared;
      this.level = Math.min(15, this.startLevel + Math.floor(this.lines / 10));
      this.current = null;
      this.lastActionRotation = false;
      this.spawnNext();
    }

    applyGarbage(rows) {
      const count = Math.max(0, Math.floor(Number(rows) || 0));
      if (!count || this.gameOver) return;
      const topRows = this.board.slice(0, count);
      const topOut = topRows.some((row) => row.some((cell) => cell !== null));
      const remaining = this.board.slice(count);
      const garbage = [];
      for (let i = 0; i < count; i += 1) {
        const row = Array(COLS).fill(GARBAGE_TYPE);
        row[Math.floor(Math.random() * COLS)] = null;
        garbage.push(row);
      }
      this.board = remaining.concat(garbage);
      if (topOut) {
        this.gameOver = true;
        this.current = null;
        return;
      }
      const p = this.current;
      if (p) {
        while (p.y > 0 && !this.fits(p.type, p.rotation, p.x, p.y)) p.y -= 1;
        if (!this.fits(p.type, p.rotation, p.x, p.y)) {
          this.gameOver = true;
          this.current = null;
          return;
        }
        if (this.lockTimer > 0) this.lockTimer = 0;
        if (this.cpu) this.chooseTarget();
      }
    }

    hold() {
      if (this.gameOver || this.current === null || this.holdUsed) return false;
      if (this.holdType < 0) {
        this.holdType = this.current.type;
        this.spawnNext();
        this.holdUsed = true;
        return true;
      }
      const swapType = this.holdType;
      this.holdType = this.current.type;
      this.current = { type: swapType, x: 3, y: 0, rotation: 0 };
      this.holdUsed = true;
      this.fallAccum = 0;
      this.lockTimer = 0;
      this.lastActionRotation = false;
      if (!this.fits(swapType, 0, 3, 0)) {
        this.gameOver = true;
        this.current = null;
      } else if (this.cpu) {
        this.chooseTarget();
      }
      return true;
    }

    hardDrop() {
      const p = this.current;
      if (p === null) return;
      while (this.fits(p.type, p.rotation, p.x, p.y + 1)) p.y += 1;
      this.fallAccum = 0;
      this.lockTimer = 0;
      this.lock();
    }

    softDrop() {
      if (this.move(0, 1, false)) {
        this.fallAccum = 0;
        return true;
      }
      return false;
    }

    update(dt) {
      if (this.gameOver || this.current === null) return;
      if (this.tspinFlash > 0) this.tspinFlash = Math.max(0, this.tspinFlash - dt);

      if (this.cpu) {
        this.aiAccum += dt;
        let guard = 0;
        while (this.aiAccum >= 0.045 && this.current !== null && !this.gameOver && guard < 20) {
          guard += 1;
          this.aiAccum -= 0.045;
          const p = this.current;
          if (p.rotation !== this.targetRot) {
            const diff = (this.targetRot - p.rotation + 4) & 3;
            if (!this.rotate(diff === 3 ? -1 : 1)) break;
          } else if (p.x < this.targetX) {
            if (!this.move(1, 0, true)) break;
          } else if (p.x > this.targetX) {
            if (!this.move(-1, 0, true)) break;
          } else {
            this.aiAccum = 0;
            break;
          }
        }
        if (this.aiAccum > 0.5) this.aiAccum = 0;
      }

      const p = this.current;
      if (p === null) return;
      const interval = fallIntervalFor(this.level);
      const gravityInterval = this.cpu ? Math.max(0.07, interval * 0.24) : interval;
      if (this.fits(p.type, p.rotation, p.x, p.y + 1)) {
        this.lockTimer = 0;
        this.fallAccum += dt;
        if (this.fallAccum >= gravityInterval) {
          this.fallAccum %= gravityInterval;
          p.y += 1;
        }
      } else {
        this.fallAccum = 0;
        this.lockTimer += dt;
        if (this.lockTimer >= (this.cpu ? 0.12 : 0.40)) this.lock();
      }
    }
  }

  // ---- DOM ------------------------------------------------------------

  function buildDOM() {
    if (els) return;
    const existing = document.getElementById("tetris-overlay");
    if (existing) {
      els = collect(existing);
      return;
    }
    const overlay = document.createElement("div");
    overlay.id = "tetris-overlay";
    overlay.className = "overlay hidden";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Tetris vs CPU");
    overlay.innerHTML = `
      <div class="panel tetris-panel">
        <div class="panel-head">
          <span class="tetris-title">TETRIS VS CPU</span>
          <div class="tetris-modes" role="group" aria-label="Game mode">
            <button id="tetris-mode-normal" class="tetris-mode-btn active" type="button">Normal</button>
            <button id="tetris-mode-attack" class="tetris-mode-btn" type="button">Attack</button>
          </div>
          <span id="tetris-status" class="tetris-status">PLAYING</span>
          <span id="tetris-gamepad" class="tetris-gamepad" title="No gamepad detected"></span>
          <div class="tetris-head-actions">
            <button id="tetris-map-btn" class="tetris-map-btn" type="button" title="Control mapping">MAP</button>
            <button id="tetris-play" class="tetris-play-btn" type="button">Restart</button>
            <button id="tetris-close" class="close-btn" type="button" aria-label="Close">×</button>
          </div>
        </div>
        <div id="tetris-map" class="tetris-map">
          <div class="tetris-map-head">
            <span class="tetris-map-title">Control Map</span>
            <span class="tetris-map-hint">Dual / Alt bindings supported. Click + Add, then press a key or controller button/axis.</span>
            <div class="tetris-map-actions">
              <button id="tetris-map-reset" class="tetris-map-btn" type="button">Reset defaults</button>
              <button id="tetris-map-close" class="tetris-map-btn" type="button">Done</button>
            </div>
            <div id="tetris-map-capture" class="tetris-map-capture hidden"></div>
            <div class="tetris-handling">
              <label>Hold delay (DAS)
                <select id="tetris-das">
                  <option value="60">60 ms</option>
                  <option value="80">80 ms</option>
                  <option value="100">100 ms</option>
                  <option value="120">120 ms</option>
                  <option value="160">160 ms</option>
                  <option value="200">200 ms</option>
                </select>
              </label>
              <label>Repeat rate (ARR)
                <select id="tetris-arr">
                  <option value="16">16 ms (very fast)</option>
                  <option value="25">25 ms (fast)</option>
                  <option value="33">33 ms (default)</option>
                  <option value="50">50 ms (controlled)</option>
                  <option value="66">66 ms (slow)</option>
                </select>
              </label>
              <span class="tetris-handling-note">Higher ARR = fewer release overshoots.</span>
            </div>
          </div>
          <div id="tetris-map-list" class="tetris-map-list"></div>
        </div>
        <div class="tetris-stage">
          <canvas id="tetris-canvas" class="tetris-canvas" aria-label="Tetris game board"></canvas>
        </div>
        <div class="tetris-hint">
          Controls are customizable — tap MAP in the header (Dual / Alt bindings supported). Attack mode: line clears send garbage rows.
        </div>
        <div id="tetris-touch" class="tetris-touch" aria-label="Touch controls">
          <button type="button" data-action="left" aria-label="Move left">◀</button>
          <button type="button" data-action="right" aria-label="Move right">▶</button>
          <button type="button" data-action="soft_drop" aria-label="Soft drop">▼</button>
          <button type="button" data-action="rotate_ccw" aria-label="Rotate counter-clockwise">↺</button>
          <button type="button" data-action="rotate_cw" aria-label="Rotate clockwise">↻</button>
          <button type="button" data-action="hard_drop" aria-label="Hard drop">⤓</button>
          <button type="button" data-action="hold" class="wide" aria-label="Hold piece">HOLD</button>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    els = collect(overlay);
  }

  function collect(overlay) {
    const result = {
      overlay,
      panel: overlay.querySelector(".tetris-panel"),
      status: document.getElementById("tetris-status"),
      gamepad: document.getElementById("tetris-gamepad"),
      modeNormal: document.getElementById("tetris-mode-normal"),
      modeAttack: document.getElementById("tetris-mode-attack"),
      mapBtn: document.getElementById("tetris-map-btn"),
      mapPanel: document.getElementById("tetris-map"),
      mapList: document.getElementById("tetris-map-list"),
      mapReset: document.getElementById("tetris-map-reset"),
      mapClose: document.getElementById("tetris-map-close"),
      mapCapture: document.getElementById("tetris-map-capture"),
      handlingDas: document.getElementById("tetris-das"),
      handlingArr: document.getElementById("tetris-arr"),
      playBtn: document.getElementById("tetris-play"),
      closeBtn: document.getElementById("tetris-close"),
      canvas: document.getElementById("tetris-canvas"),
      touch: document.getElementById("tetris-touch"),
    };
    ctx = result.canvas.getContext("2d");
    if (!result.closeBtn.dataset.bound) {
      result.closeBtn.dataset.bound = "1";
      result.closeBtn.addEventListener("click", close);
      result.playBtn.addEventListener("click", () => startGame());
      result.modeNormal.addEventListener("click", () => setVariant("normal"));
      result.modeAttack.addEventListener("click", () => setVariant("attack"));
      result.mapBtn.addEventListener("click", toggleMap);
      result.mapClose.addEventListener("click", closeMap);
      result.mapReset.addEventListener("click", resetBindings);
      result.handlingDas.addEventListener("change", () => {
        handling.dasMs = clampInt(result.handlingDas.value, 20, 500, DEFAULT_HANDLING.dasMs);
        saveHandling();
        updateHandlingUI();
      });
      result.handlingArr.addEventListener("change", () => {
        handling.arrMs = clampInt(result.handlingArr.value, 10, 250, DEFAULT_HANDLING.arrMs);
        saveHandling();
        updateHandlingUI();
      });
      overlay.addEventListener("click", (event) => {
        if (event.target === overlay) close();
      });
      result.canvas.addEventListener("pointerdown", (event) => {
        event.preventDefault();
        if (game.mode === "gameover") startGame();
      });
      for (const button of result.touch.querySelectorAll("button")) {
        const action = button.dataset.action;
        const down = (event) => {
          event.preventDefault();
          if (action === "start") {
            startGame();
          } else if (HELD_ACTIONS.has(action)) {
            touchHeld.add(action);
          } else {
            performAction(action);
          }
        };
        const up = (event) => {
          event.preventDefault();
          touchHeld.delete(action);
        };
        button.addEventListener("pointerdown", down);
        button.addEventListener("pointerup", up);
        button.addEventListener("pointercancel", up);
        button.addEventListener("pointerleave", up);
      }
      document.addEventListener("keydown", onKeyDown);
      document.addEventListener("keyup", onKeyUp);
      window.addEventListener("blur", clearHeld);
      window.addEventListener("pagehide", clearHeld);
      window.addEventListener("resize", () => {
        canvasMetrics = null;
      });
    }
    return result;
  }

  // ---- game control ---------------------------------------------------

  function clearHeld() {
    keyboardHeld = new Set();
    pressedKeys = new Set();
    touchHeld = new Set();
    gamepadHeld = new Set();
    holdTimers = new Map();
    gpActionStates = {};
    axisActive = {};
    capturePadSnapshot = null;
  }

  function ensureOption(select, value, label) {
    if (!select) return;
    const str = String(value);
    if (!Array.from(select.options).some((opt) => opt.value === str)) {
      const opt = document.createElement("option");
      opt.value = str;
      opt.textContent = label;
      select.appendChild(opt);
    }
    select.value = str;
  }

  function updateHandlingUI() {
    if (!els) return;
    if (els.handlingDas) {
      ensureOption(els.handlingDas, handling.dasMs, `${handling.dasMs} ms`);
    }
    if (els.handlingArr) {
      ensureOption(els.handlingArr, handling.arrMs, `${handling.arrMs} ms`);
    }
  }

  function openMap() {
    if (!els) return;
    mapOpen = true;
    captureAction = null;
    capturePadSnapshot = null;
    clearHeld();
    els.panel.classList.add("mapping");
    els.mapBtn.classList.add("active");
    updateHandlingUI();
    renderMap();
    updateCaptureUI();
  }

  function closeMap() {
    if (!els || !mapOpen) return;
    captureAction = null;
    capturePadSnapshot = null;
    mapOpen = false;
    els.panel.classList.remove("mapping");
    els.mapBtn.classList.remove("active");
    updateCaptureUI();
    clearHeld();
    updateHeader();
  }

  function toggleMap() {
    if (mapOpen) closeMap();
    else openMap();
  }

  function cancelCapture() {
    captureAction = null;
    capturePadSnapshot = null;
    pressedKeys.clear();
    if (mapOpen) renderMap();
    updateCaptureUI();
  }

  function startCapture(action) {
    captureAction = action;
    capturePadSnapshot = null;
    clearHeld();
    if (mapOpen) renderMap();
    updateCaptureUI();
  }

  function updateCaptureUI() {
    if (!els || !els.mapCapture) return;
    if (!captureAction) {
      els.mapCapture.classList.add("hidden");
      els.mapCapture.textContent = "";
      return;
    }
    const label = ACTION_LABELS[captureAction] || captureAction;
    els.mapCapture.textContent = `Listening for ${label}… press a key or controller button/axis (Esc cancels)`;
    els.mapCapture.classList.remove("hidden");
  }

  function assignBinding(action, binding) {
    if (!binding) return;
    if (!bindings[action]) bindings[action] = [];
    for (const other of ACTION_ORDER) {
      if (other !== action) {
        bindings[other] = (bindings[other] || []).filter((b) => b !== binding);
      }
    }
    if (!bindings[action].includes(binding)) {
      bindings[action].push(binding);
    }
    captureAction = null;
    capturePadSnapshot = null;
    clearHeld();
    saveBindings();
    if (mapOpen) renderMap();
    updateCaptureUI();
  }

  function removeBinding(action, index) {
    if (!bindings[action]) return;
    bindings[action].splice(index, 1);
    clearHeld();
    saveBindings();
    if (mapOpen) renderMap();
    updateCaptureUI();
  }

  function resetBindings() {
    bindings = cloneBindings(DEFAULT_BINDINGS);
    handling = { ...DEFAULT_HANDLING };
    captureAction = null;
    capturePadSnapshot = null;
    clearHeld();
    saveBindings();
    saveHandling();
    updateHandlingUI();
    if (mapOpen) renderMap();
    updateCaptureUI();
  }

  function renderMap() {
    if (!els || !els.mapList) return;
    els.mapList.textContent = "";
    for (const action of ACTION_ORDER) {
      const row = document.createElement("div");
      row.className = "tetris-map-row" + (captureAction === action ? " capturing" : "");
      const label = document.createElement("div");
      label.className = "tetris-map-action";
      label.textContent = ACTION_LABELS[action] || action;
      row.appendChild(label);
      const list = document.createElement("div");
      list.className = "tetris-map-bindings";
      const entries = bindings[action] || [];
      entries.forEach((binding, index) => {
        const chip = document.createElement("span");
        chip.className = "tetris-binding-chip";
        const text = document.createElement("span");
        text.textContent = bindingLabel(binding);
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = "×";
        remove.title = `Remove ${bindingLabel(binding)}`;
        remove.setAttribute("aria-label", `Remove ${bindingLabel(binding)}`);
        remove.addEventListener("click", () => removeBinding(action, index));
        chip.appendChild(text);
        chip.appendChild(remove);
        list.appendChild(chip);
      });
      const add = document.createElement("button");
      add.type = "button";
      add.className = "tetris-add-binding";
      add.textContent = "+ Add";
      add.addEventListener("click", () => startCapture(action));
      list.appendChild(add);
      row.appendChild(list);
      els.mapList.appendChild(row);
    }
  }

  function handleMapKeyDown(event) {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (captureAction) cancelCapture();
      else closeMap();
      return;
    }
    if (!captureAction) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    if (event.repeat) {
      event.preventDefault();
      return;
    }
    const code = event.code || event.key;
    if (!code) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    assignBinding(captureAction, `key:${code}`);
  }

  function updateHeader() {
    if (!els) return;
    let statusText = "PLAYING";
    if (game.mode === "gameover") {
      statusText = game.humanWon ? "YOU WIN" : "GAME OVER";
      els.playBtn.textContent = "Play again";
    } else {
      if (game.human && game.human.tspinFlash > 0) statusText = "T-SPIN!";
      els.playBtn.textContent = "Restart";
    }
    if (statusText !== lastHeaderStatus) {
      lastHeaderStatus = statusText;
      els.status.textContent = statusText;
    }
    if (els.modeNormal && els.modeAttack) {
      els.modeNormal.classList.toggle("active", game.variant === "normal");
      els.modeAttack.classList.toggle("active", game.variant === "attack");
    }
    if (els.mapBtn) els.mapBtn.classList.toggle("active", mapOpen);
    if (els.panel) els.panel.classList.toggle("touch", Boolean(cfg.showTouch) && !mapOpen);
  }

  function setVariant(variant) {
    game.variant = variant === "attack" ? "attack" : "normal";
    updateHeader();
    startGame();
  }

  function startGame() {
    game.mode = "playing";
    game.humanWon = false;
    const attack = game.variant === "attack";
    game.human = new Player(false, 1, attack);
    game.cpu = new Player(true, 1, attack);
    clearHeld();
    updateHeader();
  }

  function checkGameOver() {
    if (game.mode !== "playing") return;
    if (game.human.gameOver || game.cpu.gameOver) {
      game.humanWon = game.cpu.gameOver && !game.human.gameOver;
      game.mode = "gameover";
      clearHeld();
      updateHeader();
    }
  }

  function flushAttacks() {
    if (game.mode !== "playing" || game.variant !== "attack") return;
    if (game.human && game.human.pendingAttack > 0) {
      const rows = game.human.pendingAttack;
      game.human.pendingAttack = 0;
      if (game.cpu && !game.cpu.gameOver) game.cpu.applyGarbage(rows);
    }
    if (game.cpu && game.cpu.pendingAttack > 0) {
      const rows = game.cpu.pendingAttack;
      game.cpu.pendingAttack = 0;
      if (game.human && !game.human.gameOver) game.human.applyGarbage(rows);
    }
    checkGameOver();
  }

  function performAction(action) {
    if (game.mode !== "playing" || !game.human || game.human.gameOver) return;
    const human = game.human;
    if (action === "left") human.move(-1, 0, true);
    else if (action === "right") human.move(1, 0, true);
    else if (action === "soft_drop") human.softDrop();
    else if (action === "hard_drop") human.hardDrop();
    else if (action === "rotate_cw") human.rotate(1);
    else if (action === "rotate_ccw") human.rotate(-1);
    else if (action === "hold") human.hold();
    flushAttacks();
    checkGameOver();
  }

  // ---- input ----------------------------------------------------------

  function actionsForCode(code) {
    const out = [];
    for (const action of ACTION_ORDER) {
      if ((bindings[action] || []).includes(`key:${code}`)) out.push(action);
    }
    return out;
  }

  function recomputeKeyboardHeld() {
    keyboardHeld = new Set();
    for (const action of HELD_ACTIONS) {
      if (
        (bindings[action] || []).some(
          (b) => b.startsWith("key:") && pressedKeys.has(b.slice(4))
        )
      ) {
        keyboardHeld.add(action);
      }
    }
  }

  function triggerEdge(action) {
    if (game.mode !== "playing") {
      if (action === "start" || action === "hard_drop") startGame();
      return;
    }
    if (action === "start") return;
    performAction(action);
  }

  function onKeyDown(event) {
    if (!isOpen()) return;
    if (mapOpen) {
      handleMapKeyDown(event);
      return;
    }
    const tag = (event.target && event.target.tagName) || "";
    if (["INPUT", "TEXTAREA", "SELECT"].includes(tag)) return;
    if (event.key === "Escape") return;
    const code = event.code || event.key;
    const actions = actionsForCode(code);
    if (!actions.length) return;
    event.preventDefault();
    if (event.repeat) return;
    pressedKeys.add(code);
    recomputeKeyboardHeld();
    for (const action of actions) {
      if (!HELD_ACTIONS.has(action)) triggerEdge(action);
    }
  }

  function onKeyUp(event) {
    if (!isOpen()) return;
    if (mapOpen) return;
    const code = event.code || event.key;
    if (pressedKeys.delete(code)) recomputeKeyboardHeld();
  }

  function padBindingActive(binding, pressed, axis) {
    if (binding.startsWith("pad:button:")) {
      const idx = Number(binding.slice("pad:button:".length));
      return Number.isFinite(idx) && pressed(idx);
    }
    if (binding.startsWith("pad:axis:")) {
      const parts = binding.split(":");
      const idx = Number(parts[2]);
      const sign = Number(parts[3]);
      const value = axis(idx);
      const was = Boolean(axisActive[binding]);
      const active = sign > 0
        ? (was ? value > 0.25 : value > 0.55)
        : (was ? value < -0.25 : value < -0.55);
      axisActive[binding] = active;
      return active;
    }
    return false;
  }

  function pollGamepad() {
    const result = { held: new Set(), edges: [], name: "", capture: null };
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
      gpActionStates = {};
      axisActive = {};
      capturePadSnapshot = null;
      return result;
    }
    result.name = gp.id || "Gamepad";
    const pressed = (index) => {
      const button = gp.buttons && gp.buttons[index];
      return Boolean(button && (button.pressed || button.value > 0.5));
    };
    const axis = (index) => Number((gp.axes && gp.axes[index]) || 0);

    if (mapOpen) {
      if (captureAction) {
        const count = gp.buttons ? gp.buttons.length : 0;
        const nowButtons = [];
        for (let i = 0; i < Math.max(17, count); i += 1) nowButtons[i] = pressed(i);
        const axisIndices = [0, 1, 2, 3, 4, 5];
        const axisDirs = {};
        for (const i of axisIndices) {
          const value = axis(i);
          axisDirs[i] = value > 0.65 ? "1" : value < -0.65 ? "-1" : "";
        }
        if (!capturePadSnapshot) {
          capturePadSnapshot = { buttons: nowButtons, axes: axisDirs };
        } else {
          for (let i = 0; i < nowButtons.length; i += 1) {
            if (nowButtons[i] && !capturePadSnapshot.buttons[i]) {
              result.capture = `pad:button:${i}`;
              break;
            }
          }
          if (!result.capture) {
            for (const i of axisIndices) {
              const prev = capturePadSnapshot.axes[i] || "";
              const cur = axisDirs[i];
              if (cur && cur !== prev) {
                result.capture = `pad:axis:${i}:${cur}`;
                break;
              }
            }
          }
          capturePadSnapshot = { buttons: nowButtons, axes: axisDirs };
        }
      }
      return result;
    }

    const current = {};
    for (const action of ACTION_ORDER) {
      let active = false;
      for (const b of bindings[action] || []) {
        if (padBindingActive(b, pressed, axis)) active = true;
      }
      current[action] = active;
      if (HELD_ACTIONS.has(action)) {
        if (active) result.held.add(action);
      } else if (active && !gpActionStates[action]) {
        result.edges.push(action);
      }
    }
    gpActionStates = current;
    return result;
  }

  function shortGamepadName(name) {
    let clean = String(name || "Gamepad")
      .replace(/\([^)]*\)/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    clean = clean.replace(/^HORI CO\.?,?\s*LTD\.?\s*/i, "").trim();
    clean = clean.replace(/wireless/gi, "").replace(/\s+/g, " ").trim();
    if (!clean) clean = String(name || "Controller");
    if (/hori/i.test(clean)) {
      const idx = clean.toLowerCase().lastIndexOf("hori");
      const tail = clean.slice(idx);
      if (tail.length > 4) clean = tail;
      clean = clean.replace(/^HORI\s+/i, "").replace(/\s*controller$/i, "").trim();
      if (!clean || /^\s*$/i.test(clean)) clean = "HORI";
      return "HORI" + (clean !== "HORI" ? " " + clean : "");
    }
    return clean.slice(0, 18);
  }

  function updateGamepadLabel(name) {
    if (!els || !els.gamepad) return;
    const text = name ? "PAD " + shortGamepadName(name) : "";
    if (text !== lastGamepadName) {
      lastGamepadName = text;
      els.gamepad.textContent = text;
      els.gamepad.title = name || "No gamepad detected";
    }
  }

  function processHeld(dt) {
    if (game.mode !== "playing" || !game.human) {
      holdTimers = new Map();
      return;
    }
    const desired = new Set([...keyboardHeld, ...touchHeld, ...gamepadHeld]);
    for (const action of HELD_ACTIONS) {
      if (!desired.has(action)) {
        holdTimers.delete(action);
        continue;
      }
      if (!holdTimers.has(action)) {
        performAction(action);
        if (game.mode !== "playing") return;
        holdTimers.set(action, {
          elapsed: 0,
          nextRepeat: Math.max(0.02, handling.dasMs / 1000),
        });
      }
    }
    const arr = Math.max(0.01, handling.arrMs / 1000);
    for (const action of HELD_ACTIONS) {
      const st = holdTimers.get(action);
      if (!st) continue;
      st.elapsed += dt;
      let guard = 0;
      while (game.mode === "playing" && st.elapsed >= st.nextRepeat && guard < 6) {
        guard += 1;
        performAction(action);
        st.nextRepeat += arr;
      }
      if (st.elapsed > st.nextRepeat + 0.5) st.nextRepeat = st.elapsed + arr;
    }
  }

  // ---- drawing --------------------------------------------------------

  function computeLayout(W, H) {
    const compact = W < 560 && H > W * 0.85;
    if (compact) {
      const topH = 48;
      const margin = 4;
      const gap = 6;
      const cell = Math.max(6, Math.min((H - topH - 8) / ROWS, (W - margin * 2 - gap) / 20));
      const boardW = cell * COLS;
      const boardH = cell * ROWS;
      const totalW = boardW * 2 + gap;
      const humanX = Math.max(margin, Math.round((W - totalW) / 2));
      const cpuX = humanX + boardW + gap;
      const boardY = Math.max(topH + 4, Math.round(topH + (H - topH - boardH) / 2));
      return { compact, W, H, cell, boardW, boardH, humanX, cpuX, boardY, topH, gap };
    }
    const gap = Math.max(6, Math.round(W * 0.012));
    const cell = Math.max(
      6,
      Math.min((H - 10) / ROWS, (W * 0.94 - 3 * gap) / 38)
    );
    const boardW = cell * COLS;
    const boardH = cell * ROWS;
    const leftW = Math.round(boardW * 0.92);
    const rightW = Math.round(boardW * 1.0);
    const totalW = leftW + gap + boardW + gap + boardW + gap + rightW;
    const margin = Math.max(4, Math.round((W - totalW) / 2));
    const leftX = margin;
    const humanX = leftX + leftW + gap;
    const cpuX = humanX + boardW + gap;
    const rightX = cpuX + boardW + gap;
    const boardY = Math.max(5, Math.round((H - boardH) / 2));
    const panelY = Math.max(2, boardY - Math.min(8, cell * 0.4));
    const panelH = Math.min(
      boardH + (boardY - panelY) * 2,
      H - panelY - 2
    );
    return {
      compact,
      W,
      H,
      cell,
      boardW,
      boardH,
      gap,
      leftX,
      leftW,
      rightX,
      rightW,
      humanX,
      cpuX,
      boardY,
      panelY,
      panelH,
    };
  }

  function blockStyle(type) {
    return BLOCK_STYLE[type] || BLOCK_STYLE[GARBAGE_TYPE];
  }

  function drawBlock(x, y, size, type, dim = false) {
    const style = blockStyle(type);
    ctx.fillStyle = dim ? style.dim : style.main;
    ctx.fillRect(x, y, size, size);
    if (size >= 4) {
      const bevel = Math.max(1, Math.floor(size / 10));
      ctx.strokeStyle = style.light;
      ctx.lineWidth = bevel;
      ctx.beginPath();
      ctx.moveTo(x + bevel / 2, y + size - bevel / 2);
      ctx.lineTo(x + bevel / 2, y + bevel / 2);
      ctx.lineTo(x + size - bevel / 2, y + bevel / 2);
      ctx.stroke();
      ctx.strokeStyle = style.dark;
      ctx.beginPath();
      ctx.moveTo(x + bevel / 2, y + size - bevel / 2);
      ctx.lineTo(x + size - bevel / 2, y + size - bevel / 2);
      ctx.lineTo(x + size - bevel / 2, y + bevel / 2);
      ctx.stroke();
    }
  }

  function drawGhost(x, y, size, type) {
    const style = blockStyle(type);
    ctx.fillStyle = style.ghostFill;
    ctx.fillRect(x, y, size, size);
    ctx.strokeStyle = style.ghostStroke;
    ctx.lineWidth = Math.max(1, Math.floor(size / 10));
    ctx.strokeRect(x + 0.5, y + 0.5, size - 1, size - 1);
  }

  function drawBoard(player, bx, by, showGhost) {
    const cell = layout.cell;
    const border = Math.max(1, Math.round(cell * 0.12));
    ctx.fillStyle = PANEL_BORDER;
    ctx.fillRect(
      bx - border * 2,
      by - border * 2,
      layout.boardW + border * 4,
      layout.boardH + border * 4
    );
    ctx.fillStyle = BOARD_FILL;
    ctx.fillRect(bx, by, layout.boardW, layout.boardH);
    ctx.strokeStyle = GRID_COLOR;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let c = 1; c < COLS; c += 1) {
      const x = Math.round(bx + c * cell) + 0.5;
      ctx.moveTo(x, by);
      ctx.lineTo(x, by + layout.boardH);
    }
    for (let r = 1; r < ROWS; r += 1) {
      const y = Math.round(by + r * cell) + 0.5;
      ctx.moveTo(bx, y);
      ctx.lineTo(bx + layout.boardW, y);
    }
    ctx.stroke();

    for (let r = 0; r < ROWS; r += 1) {
      for (let c = 0; c < COLS; c += 1) {
        const type = player.board[r][c];
        if (type !== null) {
          drawBlock(bx + c * cell, by + r * cell, cell, type);
        }
      }
    }

    if (showGhost && player.current !== null && !player.gameOver) {
      const p = player.current;
      const gy = player.ghostY();
      for (let i = 0; i < 4; i += 1) {
        const cellPos = pieceCell(p.type, p.rotation, i);
        const cx = p.x + cellPos[0];
        const cy = gy + cellPos[1];
        if (cx >= 0 && cx < COLS && cy >= 0 && cy < ROWS && cy !== p.y + cellPos[1]) {
          drawGhost(bx + cx * cell, by + cy * cell, cell, p.type);
        }
      }
    }

    if (player.current !== null && !player.gameOver) {
      const p = player.current;
      for (let i = 0; i < 4; i += 1) {
        const cellPos = pieceCell(p.type, p.rotation, i);
        const cx = p.x + cellPos[0];
        const cy = p.y + cellPos[1];
        if (cx >= 0 && cx < COLS && cy >= 0 && cy < ROWS) {
          drawBlock(bx + cx * cell, by + cy * cell, cell, p.type);
        }
      }
    }
  }

  function drawPanelRect(x, y, w, h) {
    ctx.fillStyle = PANEL_FILL;
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = PANEL_BORDER;
    ctx.lineWidth = Math.max(1, Math.round(layout.cell * 0.08));
    ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
  }

  function drawText(text, font, color, x, y) {
    ctx.font = font;
    ctx.fillStyle = color;
    ctx.textAlign = "left";
    ctx.textBaseline = "top";
    ctx.fillText(String(text), x, y);
  }

  function drawCentered(text, font, color, cx, cy) {
    ctx.font = font;
    ctx.fillStyle = color;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(text), cx, cy);
  }

  function drawPreview(type, rect, dim = false) {
    if (type === null || type === undefined || type < 0) return;
    const cells = [];
    for (let i = 0; i < 4; i += 1) cells.push(pieceCell(type, 0, i));
    const minX = Math.min(...cells.map((c) => c[0]));
    const maxX = Math.max(...cells.map((c) => c[0]));
    const minY = Math.min(...cells.map((c) => c[1]));
    const maxY = Math.max(...cells.map((c) => c[1]));
    const wCells = maxX - minX + 1;
    const hCells = maxY - minY + 1;
    const pc = Math.max(
      2,
      Math.min((rect.w - 8) / wCells, (rect.h - 8) / hCells, layout.cell)
    );
    const pieceW = wCells * pc;
    const pieceH = hCells * pc;
    const ox = rect.x + (rect.w - pieceW) / 2;
    const oy = rect.y + (rect.h - pieceH) / 2;
    for (const c of cells) {
      drawBlock(ox + (c[0] - minX) * pc, oy + (c[1] - minY) * pc, pc, type, dim);
    }
  }

  function drawCompact() {
    const { W, cell } = layout;
    const topH = layout.topH;
    ctx.fillStyle = PANEL_FILL;
    ctx.fillRect(4, 3, W - 8, topH - 6);
    ctx.strokeStyle = PANEL_BORDER;
    ctx.lineWidth = 1;
    ctx.strokeRect(4.5, 3.5, W - 9, topH - 7);
    const small = `bold ${Math.max(8, Math.min(11, cell * 0.55))}px ${FONT}`;
    const box = Math.max(28, topH - 18);
    let x = 8;
    const y = 6;
    drawText("NEXT", small, TEXT_COLOR, x, y - 0);
    drawPreview(game.human.nextType, { x, y: y + 9, w: box, h: box });
    x += box + 8;
    drawText("HOLD", small, TEXT_COLOR, x, y - 0);
    drawPreview(game.human.holdType, { x, y: y + 9, w: box, h: box }, game.human.holdUsed);
    const infoX = W - 8;
    ctx.textAlign = "right";
    ctx.textBaseline = "top";
    ctx.font = small;
    ctx.fillStyle = TITLE_COLOR;
    ctx.fillText("YOU", infoX, y);
    ctx.fillStyle = TEXT_COLOR;
    ctx.fillText(`${game.human.lines} L${game.human.level}`, infoX, y + 13);
    ctx.fillStyle = DIM_TEXT;
    ctx.fillText(`CPU ${game.cpu.lines} L${game.cpu.level}`, infoX, y + 25);
    ctx.textAlign = "left";
  }

  function drawSidePanels() {
    const { cell } = layout;
    const titleFont = `bold ${Math.max(11, Math.round(cell * 0.95))}px ${FONT}`;
    const smallFont = `bold ${Math.max(8, Math.round(cell * 0.62))}px ${FONT}`;
    const bigFont = `bold ${Math.max(12, Math.round(cell * 1.15))}px ${FONT}`;

    // Left panel: title, NEXT, HOLD, T-SPIN
    const lx = layout.leftX;
    const ly = layout.panelY;
    const lw = layout.leftW;
    const lh = layout.panelH;
    drawPanelRect(lx, ly, lw, lh);
    const cx = lx + lw / 2;
    let cy = ly + Math.max(6, cell * 0.5);
    drawCentered("TETRIS", titleFont, TITLE_COLOR, cx, cy + cell * 0.4);
    cy += cell * 0.9 + Math.max(5, cell * 0.45);
    drawCentered("NEXT", smallFont, TEXT_COLOR, cx, cy + cell * 0.3);
    cy += cell * 0.6 + 2;
    const boxH = Math.max(26, Math.min(cell * 2.7, lh * 0.27));
    const boxW = Math.max(24, lw - 12);
    drawPanelRect(lx + 6, cy, boxW, boxH);
    drawPreview(game.human.nextType, { x: lx + 6, y: cy, w: boxW, h: boxH });
    cy += boxH + Math.max(5, cell * 0.45);
    drawCentered("HOLD", smallFont, TEXT_COLOR, cx, cy + cell * 0.3);
    cy += cell * 0.6 + 2;
    if (cy + boxH <= ly + lh - 2) {
      drawPanelRect(lx + 6, cy, boxW, boxH);
      drawPreview(game.human.holdType, { x: lx + 6, y: cy, w: boxW, h: boxH }, game.human.holdUsed);
      cy += boxH + cell * 0.5;
    }
    if (game.human.tspinFlash > 0 && cy + 12 <= ly + lh) {
      const flash = 0.6 + 0.4 * Math.abs(Math.sin(game.human.tspinFlash * 12));
      drawCentered(
        "T-SPIN",
        smallFont,
        rgb([Math.round(255 * flash), Math.round(225 * flash), Math.round(90 * flash)]),
        cx,
        cy + cell * 0.4
      );
    }

    // Right panel: YOU / CPU lines + level
    const rx = layout.rightX;
    const rw = layout.rightW;
    drawPanelRect(rx, ly, rw, lh);
    const tx = rx + Math.max(6, Math.round(lw * 0.1));
    let ry = ly + Math.max(6, cell * 0.5);
    const section = (label, lines, level) => {
      drawText(label, titleFont, TITLE_COLOR, tx, ry);
      ry += Math.max(13, cell * 0.95) + 3;
      drawText("LINES", smallFont, TEXT_COLOR, tx, ry);
      ry += Math.max(10, cell * 0.62) + 1;
      drawText(lines, bigFont, TEXT_COLOR, tx, ry);
      ry += Math.max(14, cell * 1.15) + 3;
      drawText("LEVEL", smallFont, TEXT_COLOR, tx, ry);
      ry += Math.max(10, cell * 0.62) + 1;
      drawText(level, bigFont, TEXT_COLOR, tx, ry);
      ry += Math.max(14, cell * 1.15) + Math.max(6, cell * 0.65);
    };
    section("YOU", game.human.lines, game.human.level);
    if (ry < ly + lh - 12) section("CPU", game.cpu.lines, game.cpu.level);
  }

  function drawGameOver() {
    const { W, H, cell } = layout;
    ctx.fillStyle = "rgba(0, 0, 0, 0.78)";
    ctx.fillRect(0, 0, W, H);
    const panelW = Math.min(W * 0.7, 360);
    const panelH = Math.min(H * 0.66, 210);
    const px = (W - panelW) / 2;
    const py = (H - panelH) / 2;
    drawPanelRect(px, py, panelW, panelH);
    const cx = W / 2;
    const titleFont = `bold ${Math.max(16, Math.round(cell * 1.5))}px ${FONT}`;
    const bigFont = `bold ${Math.max(11, Math.round(cell * 1.05))}px ${FONT}`;
    const smallFont = `bold ${Math.max(8, Math.round(cell * 0.62))}px ${FONT}`;
    let cy = py + Math.max(16, panelH * 0.2);
    drawCentered(
      game.humanWon ? "YOU WIN!" : "GAME OVER",
      titleFont,
      game.humanWon ? GOLD_COLOR : "#ff6e6e",
      cx,
      cy
    );
    cy += Math.max(18, cell * 1.6);
    drawCentered(
      game.humanWon ? "CPU topped out" : "You topped out",
      bigFont,
      TEXT_COLOR,
      cx,
      cy
    );
    cy += Math.max(14, cell * 1.3);
    drawCentered(
      `You: ${game.human.lines} lines   CPU: ${game.cpu.lines} lines`,
      smallFont,
      DIM_TEXT,
      cx,
      cy
    );
    cy += Math.max(14, cell * 1.15);
    drawCentered("Enter / Start / click Play again", smallFont, DIM_TEXT, cx, cy);
    const btnW = Math.min(panelW - 32, 150);
    const btnH = Math.max(24, cell * 2.0);
    const bx = cx - btnW / 2;
    const by = Math.max(cy + 10, py + panelH - btnH - 12);
    ctx.fillStyle = GOLD_COLOR;
    ctx.fillRect(bx, by, btnW, btnH);
    ctx.strokeStyle = "#fff0be";
    ctx.lineWidth = 1;
    ctx.strokeRect(bx + 0.5, by + 0.5, btnW - 1, btnH - 1);
    drawCentered(
      "PLAY AGAIN",
      `bold ${Math.max(9, Math.round(cell * 0.78))}px ${FONT}`,
      "#19140a",
      cx,
      by + btnH / 2
    );
  }

  function draw() {
    if (!els || !els.canvas) return;
    if (!canvasMetrics) {
      const rect = els.canvas.getBoundingClientRect();
      if (rect.width < 2 || rect.height < 2) return;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const pw = Math.max(1, Math.round(rect.width * dpr));
      const ph = Math.max(1, Math.round(rect.height * dpr));
      if (els.canvas.width !== pw || els.canvas.height !== ph) {
        els.canvas.width = pw;
        els.canvas.height = ph;
      }
      canvasMetrics = { width: rect.width, height: rect.height, dpr };
    }
    const { width: canvasWidth, height: canvasHeight, dpr } = canvasMetrics;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    layout = computeLayout(canvasWidth, canvasHeight);

    // Background gradient
    const grad = ctx.createLinearGradient(0, 0, 0, canvasHeight);
    grad.addColorStop(0, rgb(BG_TOP));
    grad.addColorStop(1, rgb(BG_BOTTOM));
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, canvasWidth, canvasHeight);

    if (layout.compact) drawCompact();
    else drawSidePanels();

    drawBoard(game.human, layout.humanX, layout.boardY, true);
    drawBoard(game.cpu, layout.cpuX, layout.boardY, false);

    if (game.mode === "gameover") drawGameOver();
  }

  // ---- loop -----------------------------------------------------------

  function frame(ts) {
    if (!running || !isOpen()) {
      running = false;
      return;
    }
    const dt = lastTime ? Math.min(0.1, Math.max(0, (ts - lastTime) / 1000)) : 0;
    lastTime = ts;

    const gp = pollGamepad();
    updateGamepadLabel(gp.name);
    if (mapOpen) {
      if (captureAction && gp.capture) {
        assignBinding(captureAction, gp.capture);
      }
      raf = requestAnimationFrame(frame);
      return;
    }
    gamepadHeld = gp.held;
    for (const action of gp.edges) triggerEdge(action);

    if (dt > 0 && game.mode === "playing") {
      processHeld(dt);
      if (game.mode === "playing") {
        game.human.update(dt);
        game.cpu.update(dt);
        flushAttacks();
        checkGameOver();
      }
    }
    if (
      (game.mode === "playing" && game.human && game.human.tspinFlash > 0) ||
      lastHeaderStatus === "T-SPIN!"
    ) {
      updateHeader();
    }
    draw();
    raf = requestAnimationFrame(frame);
  }

  function startLoop() {
    if (running) return;
    running = true;
    lastTime = 0;
    raf = requestAnimationFrame(frame);
  }

  function stopLoop() {
    running = false;
    if (raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
  }

  // ---- public API -----------------------------------------------------

  function open() {
    buildDOM();
    mapOpen = false;
    captureAction = null;
    capturePadSnapshot = null;
    pressedKeys.clear();
    els.panel.classList.remove("mapping");
    els.mapBtn.classList.remove("active");
    updateCaptureUI();
    els.overlay.classList.remove("hidden");
    canvasMetrics = null;
    updateHeader();
    startGame();
    startLoop();
  }

  function close() {
    buildDOM();
    stopLoop();
    mapOpen = false;
    captureAction = null;
    capturePadSnapshot = null;
    els.panel.classList.remove("mapping");
    els.mapBtn.classList.remove("active");
    updateCaptureUI();
    clearHeld();
    els.overlay.classList.add("hidden");
  }

  function handleEscape() {
    if (!isOpen()) return false;
    if (mapOpen) {
      if (captureAction) cancelCapture();
      else closeMap();
      return true;
    }
    return false;
  }

  function isOpen() {
    const overlay = document.getElementById("tetris-overlay");
    return Boolean(overlay && !overlay.classList.contains("hidden"));
  }

  function init(options = {}) {
    Object.assign(cfg, options);
    buildDOM();
  }

  window.TetrisGame = {
    init,
    open,
    close,
    isOpen,
    handleEscape,
    _internals: { Player, attackRowsFor },
  };
})();
