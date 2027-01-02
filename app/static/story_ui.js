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
  let chaptersData = null;
  let selectedChapter = null;
  let selectedBranch = null;
  let lastActiveBranch = null;
  let activeTab = "journal";
  let lastJournalCount = -1;
  let lastChaptersSig = "";
  let loadingJournal = false;
  let loadingChapters = false;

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
      tabTimeline: $("story-tab-timeline"),
      tabWorld: $("story-tab-world"),
      journalView: $("story-journal-view"),
      timelineView: $("story-timeline-view"),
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
    const resolved = (story.resolved_mysteries || []).map(
      (m) =>
        `${m.question || ""} — resolved in ch. ${m.resolved_chapter || "?"}: ${
          m.resolution || ""
        }`
    );
    addListSection(els.worldView, "Resolved mysteries", resolved);
    addListSection(els.worldView, "Discoveries", story.discoveries || []);
    const decisions = (story.decisions || []).map(
      (d) =>
        `Ch ${d.chapter || "?"} · ${d.choice || ""}${
          d.consequence ? ` → ${d.consequence}` : ""
        }`
    );
    addListSection(els.worldView, "Decisions Mote has made", decisions);
    const timelines = (story.timelines || []).map(
      (t) =>
        `${t.label || t.id || "branch"} — ${
          t.kind === "ghost" ? "ghost branch" : t.status || "branch"
        }${t.fork_chapter ? ` · forked ch. ${t.fork_chapter}` : ""}${
          t.fork_location ? ` at ${t.fork_location}` : ""
        }${t.echo_count ? ` · echoed ${t.echo_count}×` : ""}${
          t.alternate_story || t.note ? ` · ${t.alternate_story || t.note}` : ""
        }`
    );
    addListSection(els.worldView, "Timelines & ghost branches", timelines);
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
    activeTab = tab === "world" ? "world" : tab === "timeline" ? "timeline" : "journal";
    if (els.tabJournal) els.tabJournal.classList.toggle("active", activeTab === "journal");
    if (els.tabTimeline) els.tabTimeline.classList.toggle("active", activeTab === "timeline");
    if (els.tabWorld) els.tabWorld.classList.toggle("active", activeTab === "world");
    if (els.journalView) els.journalView.classList.toggle("hidden", activeTab !== "journal");
    if (els.timelineView) els.timelineView.classList.toggle("hidden", activeTab !== "timeline");
    if (els.worldView) els.worldView.classList.toggle("hidden", activeTab !== "world");
    if (activeTab === "timeline") {
      if (!chaptersData) fetchChapters();
      else renderTimeline();
    }
  }

  function chapterReaderText(ev) {
    const parts = [];
    if (ev.choice) parts.push(`Choice: ${ev.choice}`);
    if (ev.next_plan) parts.push(`Next: ${ev.next_plan}`);
    if (ev.style) parts.push(`Flavor: ${ev.style}`);
    if (ev.resolved_mystery) parts.push(`Resolved: ${ev.resolved_mystery}`);
    if (ev.echo_choice) parts.push(`Echoed choice: ${ev.echo_choice}`);
    if (ev.echo_branch) parts.push(`Echoed branch: ${ev.echo_branch}`);
    if (ev.fork_branch) parts.push(`Forked: ${ev.fork_branch}`);
    return parts.join(" · ");
  }

  function renderTimeline() {
    if (!els.timelineView) return;
    els.timelineView.textContent = "";
    if (loadingChapters && !chaptersData) {
      els.timelineView.appendChild(el("div", "story-empty", "Reading the timelines…"));
      return;
    }
    if (!chaptersData) {
      els.timelineView.appendChild(el("div", "story-empty", "No chapters yet."));
      return;
    }
    const branches = Array.isArray(chaptersData.branches)
      ? chaptersData.branches
      : Array.isArray(chaptersData.timelines)
      ? chaptersData.timelines
      : [];
    if (branches.length) {
      const active =
        branches.find((b) => b.status === "active" && b.kind !== "ghost") ||
        branches.find((b) => b.status === "active") ||
        branches[branches.length - 1];
      if (
        active &&
        lastActiveBranch &&
        selectedBranch === lastActiveBranch &&
        active.id !== lastActiveBranch
      ) {
        selectedBranch = active.id;
      }
      if (selectedBranch == null || !branches.some((b) => b.id === selectedBranch)) {
        selectedBranch = active ? active.id : null;
      }
      lastActiveBranch = active ? active.id : lastActiveBranch;

      const section = el("section", "story-world-section story-timeline-branches");
      section.appendChild(el("h3", "story-section-title", "Timeline branches"));
      section.appendChild(
        el(
          "div",
          "story-branch-hint",
          "Tap a branch to read its history. Ghost branches are paths Mote did not take."
        )
      );
      for (const tl of branches) {
        const isSelected = tl.id === selectedBranch;
        const kindClass =
          tl.kind === "ghost" ? "ghost" : tl.status === "active" ? "active" : "behind";
        const card = el("button", `story-branch-card ${kindClass}${isSelected ? " selected" : ""}`, "");
        card.type = "button";
        const head = el("div", "story-branch-head");
        head.appendChild(el("strong", null, tl.label || tl.id || "branch"));
        head.appendChild(
          el(
            "span",
            "story-branch-status",
            tl.kind === "ghost"
              ? `ghost${tl.echo_count ? ` · echoed ${tl.echo_count}×` : ""}`
              : tl.status || "branch"
          )
        );
        card.appendChild(head);
        if (tl.kind === "ghost") {
          card.appendChild(
            el(
              "div",
              "story-branch-meta",
              `Forked CH ${tl.fork_chapter || "?"}${
                tl.fork_location ? ` · ${tl.fork_location}` : ""
              }${tl.fork_concept_name ? ` · ${tl.fork_concept_name}` : ""}`
            )
          );
          card.appendChild(
            el("div", "story-branch-note", tl.alternate_story || tl.alternate_outcome || tl.note || "")
          );
        } else if (tl.note) {
          card.appendChild(el("div", "story-branch-note", tl.note));
        }
        card.addEventListener("click", () => {
          selectedBranch = tl.id;
          renderTimeline();
        });
        section.appendChild(card);
      }
      els.timelineView.appendChild(section);

      const chosenBranch = branches.find((b) => b.id === selectedBranch);
      if (chosenBranch) {
        const branchReader = el("section", "story-world-section story-branch-reader");
        branchReader.appendChild(
          el(
            "h3",
            "story-section-title",
            `Branch reader — ${chosenBranch.label || chosenBranch.id || "branch"}`
          )
        );
        const facts = [];
        facts.push(
          chosenBranch.kind === "ghost"
            ? "Kind: ghost branch (a path not taken)"
            : `Kind: main timeline · ${chosenBranch.status || "branch"}`
        );
        if (chosenBranch.parent) facts.push(`Parent timeline: ${chosenBranch.parent}`);
        if (chosenBranch.fork_chapter) {
          facts.push(
            `Forked: CH ${chosenBranch.fork_chapter}${
              chosenBranch.fork_beat ? ` · beat #${chosenBranch.fork_beat}` : ""
            }${chosenBranch.fork_location ? ` · ${chosenBranch.fork_location}` : ""}`
          );
        }
        if (chosenBranch.choice) facts.push(`Original choice: ${chosenBranch.choice}`);
        if (chosenBranch.alternate_choice) {
          facts.push(`Alternate choice: ${chosenBranch.alternate_choice}`);
        }
        if (chosenBranch.alternate_outcome || chosenBranch.alternate_story) {
          facts.push(
            `Alternate outcome: ${chosenBranch.alternate_outcome || chosenBranch.alternate_story}`
          );
        }
        if (chosenBranch.consequence) facts.push(`Consequence: ${chosenBranch.consequence}`);
        if (Array.isArray(chosenBranch.echoes) && chosenBranch.echoes.length) {
          facts.push(
            `Echoed into main story: ${chosenBranch.echoes
              .map((e) => `CH ${e.chapter || "?"} #${e.event_id || "?"}`)
              .join(", ")}`
          );
        }
        const metaList = el("ul", "story-world-list story-branch-meta-list");
        for (const fact of facts) metaList.appendChild(el("li", null, fact));
        branchReader.appendChild(metaList);
        const branchEvents = Array.isArray(chosenBranch.events) ? chosenBranch.events : [];
        if (!branchEvents.length) {
          branchReader.appendChild(
            el("div", "story-empty", "No recorded beats in this branch yet.")
          );
        }
        for (const ev of branchEvents) {
          const card = el("article", "story-timeline-event");
          card.appendChild(
            el(
              "div",
              "story-journal-head",
              `#${ev.id || "?"} · ${fmtWhen(ev.ts)} · ${ev.location || ""} · ${
                ev.concept_name || ""
              }`
            )
          );
          card.appendChild(el("p", "story-journal-body", ev.story || ""));
          const meta = chapterReaderText(ev);
          if (meta) card.appendChild(el("div", "story-journal-concept", meta));
          branchReader.appendChild(card);
        }
        els.timelineView.appendChild(branchReader);
      }
    }
    const alternates = Array.isArray(chaptersData.alternate_versions)
      ? chaptersData.alternate_versions
      : [];
    if (alternates.length) {
      const section = el("section", "story-world-section");
      section.appendChild(el("h3", "story-section-title", "Alternate versions of events"));
      const list = el("ul", "story-world-list");
      for (const alt of alternates) {
        list.appendChild(
          el("li", null, `Ch ${alt.chapter || "?"} · ${alt.note || ""}`)
        );
      }
      section.appendChild(list);
      els.timelineView.appendChild(section);
    }
    const chapters = Array.isArray(chaptersData.chapters) ? chaptersData.chapters : [];
    if (!chapters.length) {
      els.timelineView.appendChild(el("div", "story-empty", "No chapters yet."));
      return;
    }
    if (selectedChapter == null || !chapters.some((c) => c.chapter === selectedChapter)) {
      selectedChapter =
        chaptersData.current_chapter != null
          ? chaptersData.current_chapter
          : chapters[chapters.length - 1].chapter;
    }
    const chapterList = el("section", "story-world-section");
    chapterList.appendChild(el("h3", "story-section-title", "Chapter reader"));
    const list = el("div", "story-chapter-list");
    for (const ch of chapters) {
      const btn = el("button", `story-chapter-card${ch.chapter === selectedChapter ? " selected" : ""}`, "");
      btn.type = "button";
      btn.appendChild(el("div", "story-chapter-card-head", `CH ${ch.chapter} · ${ch.title || ""}${ch.current ? " · current" : ""}`));
      if (ch.summary) btn.appendChild(el("div", "story-chapter-card-summary", ch.summary));
      btn.appendChild(el("div", "story-chapter-card-meta", `${(ch.events || []).length} beat${(ch.events || []).length === 1 ? "" : "s"}${ch.alternates && ch.alternates.length ? ` · ${ch.alternates.length} alternate` : ""}`));
      btn.addEventListener("click", () => {
        selectedChapter = ch.chapter;
        renderTimeline();
      });
      list.appendChild(btn);
    }
    chapterList.appendChild(list);
    els.timelineView.appendChild(chapterList);

    const chosen = chapters.find((c) => c.chapter === selectedChapter) || chapters[chapters.length - 1];
    const reader = el("section", "story-world-section story-chapter-reader");
    reader.appendChild(el("h3", "story-section-title", `Reading — CH ${chosen.chapter} · ${chosen.title || ""}`));
    if (chosen.summary) reader.appendChild(el("div", "story-chapter-summary", chosen.summary));
    for (const ev of chosen.events || []) {
      const card = el("article", "story-timeline-event");
      card.appendChild(
        el(
          "div",
          "story-journal-head",
          `#${ev.id || "?"} · ${fmtWhen(ev.ts)} · ${ev.location || ""} · ${ev.concept_name || ""}`
        )
      );
      card.appendChild(el("p", "story-journal-body", ev.story || ""));
      const meta = chapterReaderText(ev);
      if (meta) card.appendChild(el("div", "story-journal-concept", meta));
      reader.appendChild(card);
    }
    for (const alt of chosen.alternates || []) {
      reader.appendChild(el("div", "story-alternate-note", `Alternate: ${alt.note || ""}`));
    }
    els.timelineView.appendChild(reader);
  }

  async function fetchChapters() {
    if (loadingChapters) return;
    loadingChapters = true;
    renderTimeline();
    try {
      const res = await fetch("/api/story/chapters", { cache: "no-store" });
      if (res.ok) {
        chaptersData = await res.json();
        const branchSig = (chaptersData.branches || chaptersData.timelines || [])
          .map((b) => `${b.id || ""}:${b.echo_count || 0}:${(b.events || []).length}`)
          .join(",");
        lastChaptersSig = `${chaptersData.current_chapter || 0}:${(chaptersData.chapters || []).reduce((n, c) => n + (c.events || []).length, 0)}:${branchSig}`;
      }
    } catch (_) {
      /* ignore */
    } finally {
      loadingChapters = false;
      renderTimeline();
    }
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
    if (activeTab === "timeline") renderTimeline();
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
    if (activeTab === "timeline") fetchChapters();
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
    if (els.tabTimeline) els.tabTimeline.addEventListener("click", () => setTab("timeline"));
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
    if (enabled && story) {
      const condition =
        story.quantum_condition_id ||
        (story.latest_event && story.latest_event.concept_id) ||
        "superposition";
      els.stage.dataset.storyCondition = condition;
      const loc = String(story.location || "");
      let hash = 0;
      for (let i = 0; i < loc.length; i += 1) hash = (hash * 31 + loc.charCodeAt(i)) >>> 0;
      els.stage.style.setProperty("--story-shift-x", `${(hash % 17) - 8}%`);
      els.stage.style.setProperty("--story-hue", `${hash % 36}deg`);
      els.stage.style.setProperty("--story-location-hash", String(hash % 100));
    } else {
      delete els.stage.dataset.storyCondition;
      els.stage.style.removeProperty("--story-shift-x");
      els.stage.style.removeProperty("--story-hue");
      els.stage.style.removeProperty("--story-location-hash");
    }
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
      const chaptersSig = story
        ? `${Number(story.chapter) || 0}:${Number(story.total_beats) || 0}`
        : "0:0";
      if (chaptersSig !== lastChaptersSig && (activeTab === "timeline" || chaptersData)) {
        fetchChapters();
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
