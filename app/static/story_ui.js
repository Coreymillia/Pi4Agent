(() => {
  "use strict";

  const cfg = {
    mode: "local",
    toast: () => {},
    onPayload: null,
  };

  let els = null;
  let lastPayload = null;
  let journalEntries = [];
  let activeTab = "journal";
  let lastJournalCount = -1;
  let loadingJournal = false;

  function collect() {
    const $ = (id) => document.getElementById(id);
    els = {
      stage: $("stage"),
      thought: $("thought"),
      wonderLine: $("wonder-line"),
      storyBtn: $("story-btn"),
      storyStrip: $("story-strip"),
      overlay: $("story-overlay"),
      close: $("story-close"),
      modeToggle: $("story-mode-toggle"),
      summary: $("story-summary"),
      tabJournal: $("story-tab-journal"),
      tabWorld: $("story-tab-world"),
      journalView: $("story-journal-view"),
      worldView: $("story-world-view"),
    };
  }

  function toast(message, isError = false) {
    try {
      cfg.toast(message, isError);
    } catch (_) {
      /* ignore */
    }
  }

  function storyFrom(payload) {
    return payload && payload.story ? payload.story : null;
  }

  function storyEnabled(payload) {
    const story = storyFrom(payload);
    return Boolean(story && story.enabled);
  }

  function fmtWhen(ts) {
    const n = Number(ts) || 0;
    if (!n) return "";
    const d = new Date(n * 1000 - 7 * 60 * 60 * 1000);
    const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    let h = d.getUTCHours();
    const m = d.getUTCMinutes();
    const suffix = h >= 12 ? "PM" : "AM";
    h = h % 12 || 12;
    return `${months[d.getUTCMonth()]} ${d.getUTCDate()}, ${h}:${String(m).padStart(2, "0")} ${suffix}`;
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function renderSummary(story) {
    if (!els.summary) return;
    els.summary.textContent = "";
    if (!story) {
      els.summary.appendChild(el("div", "story-summary-empty", "Story mode is off."));
      return;
    }
    const lines = [
      `Chapter ${story.chapter || 1} · ${story.chapter_title || ""}`,
      `${story.location || "unknown place"} · ${story.universe || "unknown branch"} · ${story.quantum_condition || "?"}`,
      `Plan: ${story.plan || "—"}`,
      `Beats: ${Number(story.total_beats) || 0} · Journal entries: ${Number(story.journal_count) || 0}${story.generating ? " · writing next beat…" : ""}`,
    ];
    for (const line of lines) {
      els.summary.appendChild(el("div", "story-summary-line", line));
    }
    if (story.last_error) {
      els.summary.appendChild(el("div", "story-summary-error", story.last_error));
    }
  }

  function renderJournal() {
    if (!els.journalView) return;
    els.journalView.textContent = "";
    if (loadingJournal) {
      els.journalView.appendChild(el("div", "story-empty", "Opening Mote's journal…"));
      return;
    }
    if (!journalEntries.length) {
      els.journalView.appendChild(el("div", "story-empty", "No journal entries yet. Mote is still finding the first doorway."));
      return;
    }
    for (const entry of journalEntries) {
      const card = el("article", "story-journal-entry");
      const head = el(
        "div",
        "story-journal-head",
        `CH ${entry.chapter || 1} · ${fmtWhen(entry.ts)} · ${entry.location || ""}`
      );
      card.appendChild(head);
      if (entry.chapter_title) {
        card.appendChild(el("div", "story-journal-title", entry.chapter_title));
      }
      card.appendChild(el("p", "story-journal-body", entry.body || ""));
      if (entry.concept) {
        card.appendChild(el("div", "story-journal-concept", entry.concept));
      }
      els.journalView.appendChild(card);
    }
  }

  function addListSection(root, title, items) {
    if (!items || !items.length) return;
    const section = el("section", "story-world-section");
    section.appendChild(el("h3", "story-section-title", title));
    const list = el("ul", "story-world-list");
    for (const item of items) {
      list.appendChild(el("li", null, item));
    }
    section.appendChild(list);
    root.appendChild(section);
  }

  function renderWorld(story) {
    if (!els.worldView) return;
    els.worldView.textContent = "";
    if (!story) {
      els.worldView.appendChild(el("div", "story-empty", "Story mode is off."));
      return;
    }
    const current = el("section", "story-world-section");
    current.appendChild(el("h3", "story-section-title", "Current situation"));
    const facts = [
      `Location: ${story.location || "—"}`,
      `Universe: ${story.universe || "—"}`,
      `Quantum condition: ${story.quantum_condition || "—"}`,
      `Plan: ${story.plan || "—"}`,
    ];
    const list = el("ul", "story-world-list");
    for (const fact of facts) list.appendChild(el("li", null, fact));
    current.appendChild(list);
    els.worldView.appendChild(current);

    addListSection(els.worldView, "Things Mote carries", story.inventory || []);
    const characters = (story.characters || []).map(
      (c) =>
        `${c.name} — ${c.status || c.note || "nearby"}${
          c.last_seen_chapter ? ` (ch. ${c.last_seen_chapter})` : ""
        }`
    );
    addListSection(els.worldView, "Characters & creatures", characters);
    const mysteries = (story.mysteries || []).map(
      (m) =>
        `${m.question || ""}${
          m.last_clue ? ` · clue: ${m.last_clue} (ch. ${m.clue_chapter || "?"})` : ""
        }`
    );
    addListSection(els.worldView, "Unresolved mysteries", mysteries);
    addListSection(els.worldView, "Discoveries", story.discoveries || []);
    const decisions = (story.decisions || []).map(
      (d) => `Ch ${d.chapter || "?"} · ${d.choice || ""}`
    );
    addListSection(els.worldView, "Decisions Mote has made", decisions);
    const timelines = (story.timelines || []).map(
      (t) => `${t.label || t.id || "branch"} — ${t.status || ""}${t.note ? ` · ${t.note}` : ""}`
    );
    addListSection(els.worldView, "Timelines", timelines);
    const alternates = (story.alternate_versions || []).map(
      (a) => `Ch ${a.chapter || "?"} · ${a.note || ""}`
    );
    addListSection(els.worldView, "Alternate versions of events", alternates);
    const summaries = (story.chapter_summaries || []).map(
      (s) => `Ch ${s.chapter || "?"} · ${s.title || ""}: ${s.summary || ""}`
    );
    addListSection(els.worldView, "Earlier chapter memories", summaries);
  }

  function setTab(tab) {
    activeTab = tab === "world" ? "world" : "journal";
    if (els.tabJournal) els.tabJournal.classList.toggle("active", activeTab === "journal");
    if (els.tabWorld) els.tabWorld.classList.toggle("active", activeTab === "world");
    if (els.journalView) els.journalView.classList.toggle("hidden", activeTab !== "journal");
    if (els.worldView) els.worldView.classList.toggle("hidden", activeTab !== "world");
  }

  async function fetchJournal() {
    if (loadingJournal) return;
    loadingJournal = true;
    renderJournal();
    try {
      const res = await fetch("/api/story/journal?limit=100", { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        journalEntries = Array.isArray(data.entries) ? data.entries : [];
      }
    } catch (_) {
      /* ignore */
    } finally {
      loadingJournal = false;
      renderJournal();
    }
  }

  function renderOverlay() {
    if (!els.overlay || els.overlay.classList.contains("hidden")) return;
    const story = storyFrom(lastPayload);
    renderSummary(story);
    renderWorld(story);
    if (els.modeToggle) {
      els.modeToggle.classList.toggle("hidden", cfg.mode !== "local");
    }
  }

  function openPanel() {
    if (!els.overlay) return;
    els.overlay.classList.remove("hidden");
    setTab(activeTab);
    renderOverlay();
    fetchJournal();
  }

  function closePanel() {
    if (els.overlay) els.overlay.classList.add("hidden");
  }

  async function setStoryMode(enabled) {
    try {
      if (window.MotePlayback && MotePlayback.isActive && MotePlayback.isActive()) {
        MotePlayback.stop();
      }
      const res = await fetch("/api/story/mode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: Boolean(enabled) }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      if (cfg.onPayload) cfg.onPayload(data);
      toast(enabled ? "Story mode on" : "Story mode off");
      if (!enabled) closePanel();
    } catch (err) {
      toast(`Could not change Story mode: ${err.message || err}`, true);
    }
  }

  function bind() {
    if (els.storyBtn) {
      els.storyBtn.addEventListener("click", () => {
        const enabled = storyEnabled(lastPayload);
        if (cfg.mode === "guest") {
          if (enabled) openPanel();
          else toast("Story mode is off");
          return;
        }
        if (enabled) openPanel();
        else setStoryMode(true);
      });
    }
    if (els.close) els.close.addEventListener("click", closePanel);
    if (els.overlay) {
      els.overlay.addEventListener("click", (event) => {
        if (event.target === els.overlay) closePanel();
      });
    }
    if (els.tabJournal) els.tabJournal.addEventListener("click", () => setTab("journal"));
    if (els.tabWorld) els.tabWorld.addEventListener("click", () => setTab("world"));
    if (els.modeToggle) {
      els.modeToggle.addEventListener("click", () => setStoryMode(false));
    }
  }

  function init(options = {}) {
    Object.assign(cfg, options);
    collect();
    bind();
  }

  function updateStoryUI(payload) {
    lastPayload = payload;
    if (!els || !els.stage) return false;
    const story = storyFrom(payload);
    const enabled = Boolean(story && story.enabled);
    els.stage.classList.toggle("story-mode", enabled);
    if (els.storyBtn) {
      els.storyBtn.classList.toggle("active", enabled);
      els.storyBtn.title = enabled
        ? cfg.mode === "guest"
          ? "Read Mote's story journal & world"
          : "Open Mote's story journal & world"
        : "Turn Story mode on";
    }
    if (els.storyStrip) {
      if (enabled && story) {
        els.storyStrip.textContent = `CH ${story.chapter || 1} · ${story.chapter_title || ""} · ${story.location || ""}`;
        els.storyStrip.title = `${story.location || ""} (${story.universe || ""}) · ${story.quantum_condition || ""}`;
        els.storyStrip.classList.remove("hidden");
      } else {
        els.storyStrip.classList.add("hidden");
      }
    }
    if (els.overlay && !els.overlay.classList.contains("hidden")) {
      renderOverlay();
      const count = story ? Number(story.journal_count) || 0 : 0;
      if (count !== lastJournalCount) {
        lastJournalCount = count;
        fetchJournal();
      }
    }
    return enabled;
  }

  function renderBubble(payload) {
    if (!els || !els.thought) return;
    const story = storyFrom(payload);
    const latest = story && story.latest_event;
    els.thought.classList.remove("placeholder");
    els.wonderLine.classList.add("hidden");
    els.wonderLine.textContent = "";
    els.thought.textContent =
      latest && latest.story ? latest.story : "the air begins to fold…";
    els.thought.dataset.storyId = latest && latest.id != null ? String(latest.id) : "";
  }

  window.MoteStoryUI = { init, updateStoryUI, renderBubble, openPanel, closePanel, isOpen: () => Boolean(els && els.overlay && !els.overlay.classList.contains("hidden")) };
})();
