(() => {
  "use strict";

  const cfg = { toast: () => {} };
  let els = null;
  let lastKey = "";
  let hideTimer = null;

  function collect() {
    const $ = (id) => document.getElementById(id);
    els = {
      popup: $("story-image-popup"),
      img: $("story-image-popup-img"),
      title: $("story-image-popup-title"),
      meta: $("story-image-popup-meta"),
      btn: $("gallery-btn"),
      overlay: $("gallery-overlay"),
      body: $("gallery-overlay-body"),
      close: $("gallery-close"),
    };
  }

  function make(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function hide() {
    if (!els || !els.popup) return;
    els.popup.classList.add("hidden");
    if (hideTimer) {
      clearTimeout(hideTimer);
      hideTimer = null;
    }
  }

  function renderGallery(data) {
    if (!els || !els.body) return;
    els.body.textContent = "";
    const status = (data && data.status) || {};
    const statusLine = make("div", "gallery-overlay-status");
    const bits = [
      `Story images: ${status.enabled ? "on" : "off"}`,
      status.configured ? "Meta key saved" : "Meta key missing",
      `${Number(status.completed_today) || 0}/${Number(status.per_day) || 5} today`,
    ];
    if (status.style_name) bits.push(status.style_name);
    if (status.model) bits.push(status.model);
    if (status.enabled && status.story_enabled && status.configured) {
      if (status.generating) bits.push("generating…");
      else if (status.last_error) bits.push(`error: ${status.last_error}`);
      else if (status.next_slot_at) {
        const d = new Date(Number(status.next_slot_at) * 1000);
        bits.push(`next ${d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`);
      }
    }
    statusLine.textContent = bits.join(" · ");
    els.body.appendChild(statusLine);

    const weeks = Array.isArray(data && data.weeks) ? data.weeks : [];
    if (!weeks.length) {
      els.body.appendChild(
        make(
          "div",
          "gallery-overlay-empty",
          "No story images yet. Enable Story images in Settings → Story images (Meta) with a Meta API key; new images will appear here in weekly galleries."
        )
      );
      return;
    }
    for (const week of weeks) {
      const section = make("section", "gallery-overlay-week");
      const head = make("div", "gallery-overlay-week-head");
      head.appendChild(make("strong", null, `Week ${week.week} · ${week.count} image${week.count === 1 ? "" : "s"}`));
      const zip = make("a", "action-btn secondary mini-btn", "Download week ZIP");
      zip.href = week.zip_url || "#";
      zip.setAttribute("download", `mote-story-images-${week.week}.zip`);
      head.appendChild(zip);
      section.appendChild(head);
      const grid = make("div", "gallery-overlay-grid");
      for (const image of week.images || []) {
        const card = make("article", "gallery-overlay-card");
        const img = document.createElement("img");
        img.loading = "lazy";
        img.src = image.file_url || "";
        img.alt = image.label || image.subject || "Story image";
        card.appendChild(img);
        const info = make("div", "gallery-overlay-info");
        info.appendChild(make("div", "gallery-overlay-title", image.label || "Story image"));
        const metaBits = [];
        if (image.chapter) metaBits.push(`CH ${image.chapter}`);
        if (image.location) metaBits.push(image.location);
        if (image.style_name) metaBits.push(image.style_name);
        info.appendChild(make("div", "gallery-overlay-meta", metaBits.join(" · ")));
        const actions = make("div", "gallery-overlay-actions");
        const download = make("a", "action-btn secondary mini-btn", "Download JPG");
        download.href = `${image.file_url}${String(image.file_url || "").includes("?") ? "&" : "?"}download=1`;
        download.setAttribute("download", image.filename || image.file || "story-image.jpg");
        actions.appendChild(download);
        if (image.prompt) {
          const details = document.createElement("details");
          details.appendChild(make("summary", null, "Prompt"));
          details.appendChild(make("pre", null, image.prompt));
          actions.appendChild(details);
        }
        info.appendChild(actions);
        card.appendChild(info);
        grid.appendChild(card);
      }
      section.appendChild(grid);
      els.body.appendChild(section);
    }
  }

  async function loadGallery() {
    if (!els || !els.body) return;
    els.body.textContent = "";
    els.body.appendChild(make("div", "gallery-overlay-empty", "Loading story images…"));
    try {
      const res = await fetch("/api/story/images", { cache: "no-store" });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      renderGallery(data);
    } catch (err) {
      renderGallery({ status: {}, weeks: [] });
      els.body.insertBefore(
        make("div", "gallery-overlay-error", `Could not load gallery: ${err.message || err}`),
        els.body.firstChild
      );
    }
  }

  function open() {
    if (!els || !els.overlay) return;
    hide();
    els.overlay.classList.remove("hidden");
    loadGallery();
  }

  function close() {
    if (els && els.overlay) els.overlay.classList.add("hidden");
  }

  function isOpen() {
    return Boolean(els && els.overlay && !els.overlay.classList.contains("hidden"));
  }

  function init(options = {}) {
    Object.assign(cfg, options);
    collect();
    if (els && els.popup) els.popup.addEventListener("click", hide);
    if (els && els.btn) els.btn.addEventListener("click", open);
    if (els && els.close) els.close.addEventListener("click", close);
    if (els && els.overlay) {
      els.overlay.addEventListener("click", (event) => {
        if (event.target === els.overlay) close();
      });
    }
  }

  function update(payload) {
    if (!els) collect();
    if (!els || !els.popup) return;
    if (isOpen()) {
      hide();
      return;
    }
    if (payload && payload.sleeping) {
      hide();
      return;
    }
    const si = payload && payload.story_images;
    if (!si || !si.enabled || !si.configured) return;
    const image = si.last_image;
    if (!image || !image.file_url) return;
    const key = String(image.id || `${image.week || ""}/${image.file || ""}` || image.ts || "");
    if (!key || key === lastKey) return;
    lastKey = key;
    const minutes = Number(si.popup_minutes);
    if (!Number.isFinite(minutes) || minutes <= 0) return;
    const ts = Number(image.ts) || 0;
    const age = Math.max(0, Date.now() / 1000 - (ts || Date.now() / 1000));
    const remainingMs = (minutes * 60 - age) * 1000;
    if (remainingMs <= 0) return;
    els.img.src = `${image.file_url}${image.file_url.includes("?") ? "&" : "?"}v=${encodeURIComponent(String(ts || Date.now()))}`;
    els.img.alt = image.label || image.subject || "New story image";
    if (els.title) els.title.textContent = image.label || "New story image";
    if (els.meta) {
      const bits = [];
      if (image.chapter) bits.push(`CH ${image.chapter}`);
      if (image.location) bits.push(image.location);
      if (image.style_name) bits.push(image.style_name);
      els.meta.textContent = bits.join(" · ");
    }
    els.popup.title = image.subject || "New image from Mote's story";
    els.popup.classList.remove("hidden");
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(hide, Math.max(1500, Math.min(remainingMs, minutes * 60 * 1000)));
  }

  window.MoteStoryImages = { init, update, hide, open, close, isOpen };
})();
