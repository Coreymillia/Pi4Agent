(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const statusEl = $("gallery-status");
  const weeksEl = $("gallery-weeks");
  const refreshBtn = $("gallery-refresh");

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function fmtWhen(ts) {
    const n = Number(ts) || 0;
    if (!n) return "";
    return new Date(n * 1000).toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  }

  function renderStatus(status) {
    statusEl.textContent = "";
    const s = status && typeof status === "object" ? status : {};
    const grid = el("div", "status-grid");
    const pill = el("span", "status-pill", s.enabled ? "Story images on" : "Story images off");
    grid.appendChild(pill);
    grid.appendChild(el("span", null, `Meta key: ${s.configured ? "saved" : "missing"}`));
    grid.appendChild(el("span", null, `Model: ${s.model || "muse-image-2.0"}`));
    grid.appendChild(el("span", null, `Style: ${s.style_name || s.style || "Vector Sheet"}`));
    grid.appendChild(
      el(
        "span",
        null,
        `Today: ${Number(s.completed_today) || 0}/${Number(s.per_day) || 5}`
      )
    );
    if (s.enabled && s.story_enabled && s.configured) {
      if (s.generating) grid.appendChild(el("span", null, "Generating an image…"));
      else if (s.last_error) {
        grid.appendChild(el("span", "status-error", `Last error: ${s.last_error}`));
      } else if (s.next_slot_at) {
        const next = new Date(Number(s.next_slot_at) * 1000).toLocaleTimeString([], {
          hour: "numeric",
          minute: "2-digit",
        });
        grid.appendChild(el("span", null, `Next scheduled: ${next}`));
      }
    } else if (s.enabled && !s.story_enabled) {
      grid.appendChild(el("span", "status-muted", "Story mode is off"));
    } else if (s.enabled && !s.configured) {
      grid.appendChild(el("span", "status-muted", "Enter a Meta API key in Mote settings"));
    }
    statusEl.appendChild(grid);
  }

  function renderWeeks(data) {
    weeksEl.textContent = "";
    const weeks = Array.isArray(data && data.weeks) ? data.weeks : [];
    if (!weeks.length) {
      weeksEl.appendChild(
        el(
          "div",
          "empty",
          "No story images yet. Enable Story images in Mote settings with a Meta API key; images will appear here in weekly galleries as Mote's adventure generates them."
        )
      );
      return;
    }
    for (const week of weeks) {
      const section = el("section", "week");
      const head = el("div", "week-head");
      const title = el("h2", null, `Week ${week.week}`);
      title.appendChild(el("span", "week-meta", `${week.count} image${week.count === 1 ? "" : "s"}`));
      head.appendChild(title);
      const zip = el("a", "btn ghost", "Download week ZIP");
      zip.href = week.zip_url || "#";
      zip.setAttribute("download", `mote-story-images-${week.week}.zip`);
      head.appendChild(zip);
      section.appendChild(head);

      const grid = el("div", "image-grid");
      for (const image of week.images || []) {
        const card = el("article", "image-card");
        const img = document.createElement("img");
        img.loading = "lazy";
        img.src = image.file_url || "";
        img.alt = image.label || image.subject || "Story image";
        card.appendChild(img);

        const body = el("div", "image-body");
        body.appendChild(el("div", "image-title", image.label || "Story image"));
        body.appendChild(
          el(
            "div",
            "image-meta",
            `CH ${image.chapter || "?"} · ${image.chapter_title || ""} · ${image.location || ""} · ${fmtWhen(image.ts)}`
          )
        );
        const tags = el("div", "image-tags");
        if (image.style_name) tags.appendChild(el("span", "tag", image.style_name));
        if (image.concept) tags.appendChild(el("span", "tag", image.concept));
        if (image.kind) tags.appendChild(el("span", "tag", image.kind));
        if (image.event_id) tags.appendChild(el("span", "tag", `beat #${image.event_id}`));
        body.appendChild(tags);

        const actions = el("div", "image-actions");
        const download = el("a", "btn primary", "Download JPG");
        download.href = `${image.file_url}${image.file_url.includes("?") ? "&" : "?"}download=1`;
        download.setAttribute("download", image.filename || image.file || "story-image.jpg");
        actions.appendChild(download);
        body.appendChild(actions);

        if (image.prompt) {
          const details = el("details", "prompt-details");
          details.appendChild(el("summary", null, "Full Meta prompt"));
          details.appendChild(el("pre", null, image.prompt));
          body.appendChild(details);
        }
        card.appendChild(body);
        grid.appendChild(card);
      }
      section.appendChild(grid);
      weeksEl.appendChild(section);
    }
  }

  async function load() {
    if (refreshBtn) refreshBtn.disabled = true;
    try {
      const res = await fetch("/api/story/images", { cache: "no-store" });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      renderStatus(data.status || {});
      renderWeeks(data);
    } catch (err) {
      statusEl.textContent = `Could not load gallery: ${err.message || err}`;
    } finally {
      if (refreshBtn) refreshBtn.disabled = false;
    }
  }

  if (refreshBtn) refreshBtn.addEventListener("click", load);
  load();
  setInterval(load, 30000);
})();
