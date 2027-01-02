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
    };
  }

  function hide() {
    if (!els || !els.popup) return;
    els.popup.classList.add("hidden");
    if (hideTimer) {
      clearTimeout(hideTimer);
      hideTimer = null;
    }
  }

  function init(options = {}) {
    Object.assign(cfg, options);
    collect();
    if (els && els.popup) {
      els.popup.addEventListener("click", hide);
    }
  }

  function update(payload) {
    if (!els) collect();
    if (!els || !els.popup) return;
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
    if (els.title) {
      els.title.textContent = image.label || "New story image";
    }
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

  window.MoteStoryImages = { init, update, hide };
})();
