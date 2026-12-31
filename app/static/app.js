(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const els = {
    modelSelect: $("model-select"),
    newChatBtn: $("new-chat-btn"),
    statusPill: $("status-pill"),
    statusText: $("status-text"),
    messages: $("messages"),
    emptyState: $("empty-state"),
    composer: $("composer"),
    prompt: $("prompt"),
    stopBtn: $("stop-btn"),
    sendBtn: $("send-btn"),
    systemPrompt: $("system-prompt"),
    temperature: $("temperature"),
    temperatureValue: $("temperature-value"),
    maxTokens: $("max-tokens"),
    infoActive: $("info-active"),
    infoRole: $("info-role"),
    infoQuant: $("info-quant"),
    infoLoad: $("info-load"),
    infoHint: $("info-hint"),
    infoThreads: $("info-threads"),
    infoCtx: $("info-ctx"),
    infoPort: $("info-port"),
  };

  const DEFAULT_SYSTEM_PROMPT =
    "You are a helpful assistant running locally on a Raspberry Pi. " +
    "Keep answers clear and reasonably concise unless the user asks for detail.";
  const STORAGE_KEY = "pi4agent.settings.v1";

  const state = {
    models: [],
    status: {},
    messages: [],
    streaming: false,
    switching: false,
    abortController: null,
    activeHandle: null,
    lastErrorShown: null,
    modelSig: "",
  };

  // ---- settings -------------------------------------------------------

  function loadSettings() {
    let saved = {};
    try {
      saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    } catch (_) {
      saved = {};
    }
    els.systemPrompt.value =
      typeof saved.systemPrompt === "string" ? saved.systemPrompt : DEFAULT_SYSTEM_PROMPT;
    els.temperature.value =
      typeof saved.temperature === "number" ? String(saved.temperature) : "0.7";
    els.maxTokens.value =
      typeof saved.maxTokens === "number" ? String(saved.maxTokens) : "512";
    els.temperatureValue.textContent = Number(els.temperature.value).toFixed(1);
  }

  function saveSettings() {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          systemPrompt: els.systemPrompt.value,
          temperature: Number(els.temperature.value),
          maxTokens: Number(els.maxTokens.value),
        })
      );
    } catch (_) {
      /* ignore storage failures */
    }
  }

  // ---- markdown-lite --------------------------------------------------

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (ch) => {
      switch (ch) {
        case "&": return "&amp;";
        case "<": return "&lt;";
        case ">": return "&gt;";
        case '"': return "&quot;";
        case "'": return "&#39;";
        default: return ch;
      }
    });
  }

  function formatTextSegment(text) {
    const parts = text.split(/(`[^`\n]+`)/g);
    return parts
      .map((part) => {
        if (part.length > 1 && part.startsWith("`") && part.endsWith("`")) {
          return `<code>${escapeHtml(part.slice(1, -1))}</code>`;
        }
        let out = escapeHtml(part);
        out = out.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
        return out.replace(/\n/g, "<br>");
      })
      .join("");
  }

  function renderMarkdownLite(text) {
    const source = String(text || "");
    const fence = /```([^\n`]*)\n?([\s\S]*?)```/g;
    let out = "";
    let last = 0;
    let match;
    while ((match = fence.exec(source)) !== null) {
      out += formatTextSegment(source.slice(last, match.index));
      const lang = match[1].trim();
      const cls = lang ? ` class="language-${escapeHtml(lang)}"` : "";
      out += `<pre><code${cls}>${escapeHtml(match[2])}</code></pre>`;
      last = fence.lastIndex;
    }
    out += formatTextSegment(source.slice(last));
    return out;
  }

  // ---- UI helpers -----------------------------------------------------

  function shortName(id) {
    const model = state.models.find((m) => m.id === id);
    return model ? model.short : id || "model";
  }

  function setStatus(kind, text, title) {
    els.statusPill.className = `status-pill ${kind}`;
    els.statusText.textContent = text;
    els.statusPill.title = title || "";
  }

  function hideEmptyState() {
    els.emptyState.classList.add("hidden");
  }

  function showSystemNote(text, isError = false) {
    hideEmptyState();
    const note = document.createElement("div");
    note.className = "system-note" + (isError ? " error" : "");
    note.textContent = text;
    els.messages.appendChild(note);
    scrollToBottom(true);
    if (isError) {
      state.lastErrorShown = text;
    }
  }

  function scrollToBottom(force = false) {
    const box = els.messages;
    const nearBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 180;
    if (force || nearBottom) {
      box.scrollTop = box.scrollHeight;
    }
  }

  function autoResizePrompt() {
    els.prompt.style.height = "auto";
    els.prompt.style.height = `${Math.min(els.prompt.scrollHeight, 180)}px`;
  }

  function renderModelSelect() {
    const select = els.modelSelect;
    const previous = select.value;
    select.innerHTML = "";

    if (!state.models.length) {
      const opt = document.createElement("option");
      opt.textContent = "No models";
      select.appendChild(opt);
      return;
    }

    for (const model of state.models) {
      const opt = document.createElement("option");
      opt.value = model.id;
      opt.textContent = `${model.short}${model.installed ? "" : " (not installed)"}`;
      if (!model.installed) {
        opt.disabled = true;
      }
      select.appendChild(opt);
    }

    const active = state.status.active_model;
    if (active && state.models.some((m) => m.id === active)) {
      select.value = active;
    } else if (previous && state.models.some((m) => m.id === previous)) {
      select.value = previous;
    } else {
      const firstInstalled = state.models.find((m) => m.installed);
      if (firstInstalled) select.value = firstInstalled.id;
    }
  }

  function updateUI() {
    const status = state.status || {};
    const ready = Boolean(status.ready);
    const starting = Boolean(status.starting);
    const error = status.error;
    const activeId = status.active_model;

    let kind = "loading";
    let text = "Starting…";
    if (state.switching || starting) {
      kind = "loading";
      text = activeId ? `Loading ${shortName(activeId)}…` : "Starting…";
    } else if (ready) {
      kind = "ready";
      text = "Ready";
    } else if (error) {
      kind = "error";
      text = "Model error";
    } else {
      kind = "loading";
      text = "Starting…";
    }
    setStatus(kind, text, error || "");

    const locked = state.streaming || state.switching || starting;
    els.modelSelect.disabled = locked || state.models.length === 0;
    els.prompt.disabled = !ready || state.streaming || state.switching;
    els.sendBtn.disabled =
      !ready || state.streaming || state.switching || !els.prompt.value.trim();
    els.stopBtn.classList.toggle("hidden", !state.streaming);
    els.newChatBtn.disabled = state.streaming;

    if (activeId && state.models.some((m) => m.id === activeId)) {
      if (els.modelSelect.value !== activeId && !locked) {
        els.modelSelect.value = activeId;
      }
    }

    const activeModel = state.models.find((m) => m.id === activeId);
    els.infoActive.textContent = activeModel ? activeModel.short : "—";
    els.infoRole.textContent = activeModel ? activeModel.role || "—" : "—";
    els.infoQuant.textContent = activeModel ? activeModel.quant || "—" : "—";
    if (ready && status.switch_seconds != null) {
      els.infoLoad.textContent = `${status.switch_seconds}s`;
    } else if (starting) {
      els.infoLoad.textContent = "loading…";
    } else if (error) {
      els.infoLoad.textContent = "failed";
    } else {
      els.infoLoad.textContent = "—";
    }
    els.infoThreads.textContent = status.threads != null ? String(status.threads) : "—";
    els.infoCtx.textContent =
      status.ctx_size != null ? Number(status.ctx_size).toLocaleString() : "—";
    els.infoPort.textContent = status.llama_port != null ? String(status.llama_port) : "—";

    if (
      error &&
      !starting &&
      !state.switching &&
      error !== state.lastErrorShown
    ) {
      showSystemNote(error, true);
    } else if (!error) {
      state.lastErrorShown = null;
    }
  }

  // ---- status / models ------------------------------------------------

  function applyStatus(status) {
    if (!status || typeof status !== "object") return;
    state.status = status;
    if (Array.isArray(status.models)) {
      state.models = status.models;
      const sig = status.models
        .map((m) => `${m.id}:${m.installed ? 1 : 0}`)
        .join("|");
      if (sig !== state.modelSig) {
        state.modelSig = sig;
        renderModelSelect();
      }
    }
    updateUI();
  }

  async function pollStatus() {
    try {
      const res = await fetch("/api/status", { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const status = await res.json();
      applyStatus(status);
    } catch (_err) {
      setStatus("error", "Server unreachable");
    }
  }

  async function loadInitial() {
    try {
      const res = await fetch("/api/models", { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const status = data.status || {};
      status.models = data.models || [];
      applyStatus(status);
    } catch (err) {
      setStatus("error", "Server unreachable");
      showSystemNote(`Could not reach Pi4Agent server: ${err.message}`, true);
    }
  }

  // ---- chat -----------------------------------------------------------

  function buildPayloadMessages() {
    const convo = state.messages
      .filter((m) => typeof m.content === "string" && m.content.trim().length > 0)
      .map((m) => ({ role: m.role, content: m.content }));

    const systemText = els.systemPrompt.value.trim();
    const system = systemText ? [{ role: "system", content: systemText }] : [];
    const all = system.concat(convo);

    // Keep the request comfortably within the model context window.
    const ctx = Number(state.status.ctx_size) || 2048;
    const maxChars = Math.max(1200, Math.floor(ctx * 2.7));
    const totalChars = () => all.reduce((sum, m) => sum + m.content.length, 0);

    while (convo.length > 1 && totalChars() > maxChars) {
      convo.shift();
    }
    return system.concat(convo);
  }

  function appendUserMessage(text) {
    hideEmptyState();
    state.messages.push({ role: "user", content: text });

    const node = document.createElement("div");
    node.className = "msg user";
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = "You";
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = text;
    node.appendChild(meta);
    node.appendChild(bubble);
    els.messages.appendChild(node);
    scrollToBottom(true);
  }

  function appendAssistantPlaceholder() {
    const msg = { role: "assistant", content: "", reasoning: "" };
    state.messages.push(msg);

    const node = document.createElement("div");
    node.className = "msg assistant";
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = shortName(state.status.active_model);
    const bubble = document.createElement("div");
    bubble.className = "bubble";

    const details = document.createElement("details");
    details.className = "reasoning hidden";
    const summary = document.createElement("summary");
    summary.textContent = "Reasoning";
    const reasoningText = document.createElement("div");
    reasoningText.className = "reasoning-text";
    details.appendChild(summary);
    details.appendChild(reasoningText);

    const contentEl = document.createElement("div");
    contentEl.className = "content";

    bubble.appendChild(details);
    bubble.appendChild(contentEl);
    node.appendChild(meta);
    node.appendChild(bubble);
    els.messages.appendChild(node);

    let raf = null;
    const handle = {
      message: msg,
      node,
      renderNow() {
        raf = null;
        const cursor =
          state.activeHandle === handle && state.streaming
            ? '<span class="cursor"></span>'
            : "";
        contentEl.innerHTML = renderMarkdownLite(msg.content) + cursor;
      },
      scheduleRender() {
        if (raf == null) {
          raf = requestAnimationFrame(() => handle.renderNow());
        }
      },
      finalize() {
        if (raf != null) {
          cancelAnimationFrame(raf);
          raf = null;
        }
        handle.renderNow();
      },
      setReasoning(text) {
        details.classList.remove("hidden");
        reasoningText.textContent = text;
      },
    };
    return handle;
  }

  async function sendMessage() {
    if (state.streaming || state.switching) return;
    const text = els.prompt.value.trim();
    if (!text) return;
    if (!state.status.ready) return;

    els.prompt.value = "";
    autoResizePrompt();

    appendUserMessage(text);
    const payloadMessages = buildPayloadMessages();
    const handle = appendAssistantPlaceholder();

    state.streaming = true;
    state.activeHandle = handle;
    state.abortController = new AbortController();
    updateUI();
    handle.renderNow();
    scrollToBottom(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: payloadMessages,
          stream: true,
          temperature: Number(els.temperature.value),
          max_tokens: Number(els.maxTokens.value),
        }),
        signal: state.abortController.signal,
      });

      if (!res.ok) {
        let message = `HTTP ${res.status}`;
        try {
          const data = await res.json();
          message = data.error || message;
          if (data.detail) message += `\n${data.detail}`;
        } catch (_) {
          /* ignore parse error */
        }
        throw new Error(message);
      }
      if (!res.body) {
        throw new Error("This browser does not support streaming responses.");
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finished = false;

      while (!finished) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        let newlineIndex;
        while ((newlineIndex = buffer.indexOf("\n")) >= 0) {
          const line = buffer.slice(0, newlineIndex).trim();
          buffer = buffer.slice(newlineIndex + 1);
          if (!line || line.startsWith(":")) continue;
          if (!line.startsWith("data:")) continue;
          const data = line.slice(5).trim();
          if (data === "[DONE]") {
            finished = true;
            break;
          }
          let chunk;
          try {
            chunk = JSON.parse(data);
          } catch (_) {
            continue;
          }
          if (chunk.error) {
            throw new Error(chunk.error.message || JSON.stringify(chunk.error));
          }
          const choice = chunk.choices && chunk.choices[0];
          if (!choice) continue;
          const delta = choice.delta || {};
          if (typeof delta.reasoning_content === "string" && delta.reasoning_content) {
            handle.message.reasoning =
              (handle.message.reasoning || "") + delta.reasoning_content;
            handle.setReasoning(handle.message.reasoning);
          }
          if (typeof delta.content === "string" && delta.content) {
            handle.message.content += delta.content;
            handle.scheduleRender();
            scrollToBottom();
          }
        }
      }

      if (!handle.message.content) {
        handle.message.content = "(no output)";
      }
    } catch (err) {
      if (err && err.name === "AbortError") {
        if (!handle.message.content) {
          handle.message.content = "(stopped)";
        }
      } else {
        const message = err && err.message ? err.message : String(err);
        showSystemNote(`Request failed: ${message}`, true);
        if (!handle.message.content) {
          handle.message.content = "(error)";
        }
      }
    } finally {
      state.activeHandle = null;
      state.streaming = false;
      state.abortController = null;
      handle.finalize();
      updateUI();
      scrollToBottom();
    }
  }

  // ---- model switching ------------------------------------------------

  async function selectModel() {
    const id = els.modelSelect.value;
    if (!id || state.switching || state.streaming) return;
    if (state.status.active_model === id && state.status.ready) return;

    state.switching = true;
    updateUI();
    setStatus("loading", `Loading ${shortName(id)}…`);
    showSystemNote(`Switching model to ${shortName(id)}…`);

    try {
      const res = await fetch("/api/models/select", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok || !data.ok) {
        throw new Error(data.error || `HTTP ${res.status}`);
      }
      applyStatus(data.status);
      const seconds = data.status && data.status.switch_seconds;
      showSystemNote(
        `${shortName(id)} is ready${seconds != null ? ` (loaded in ${seconds}s)` : ""}.`
      );
    } catch (err) {
      const message = err && err.message ? err.message : String(err);
      showSystemNote(`Failed to switch model: ${message}`, true);
      setStatus("error", "Model load failed");
    } finally {
      state.switching = false;
      updateUI();
    }
  }

  function newChat() {
    if (state.streaming) return;
    state.messages = [];
    for (const child of Array.from(els.messages.children)) {
      if (child !== els.emptyState) child.remove();
    }
    els.emptyState.classList.remove("hidden");
    state.lastErrorShown = null;
    updateUI();
  }

  // ---- wiring ---------------------------------------------------------

  function bindEvents() {
    els.composer.addEventListener("submit", (event) => {
      event.preventDefault();
      sendMessage();
    });

    els.prompt.addEventListener("input", () => {
      autoResizePrompt();
      updateUI();
    });

    els.prompt.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        if (!els.sendBtn.disabled) {
          sendMessage();
        }
      }
    });

    els.stopBtn.addEventListener("click", () => {
      if (state.abortController) {
        state.abortController.abort();
      }
    });

    els.newChatBtn.addEventListener("click", newChat);
    els.modelSelect.addEventListener("change", selectModel);

    els.systemPrompt.addEventListener("input", saveSettings);
    els.temperature.addEventListener("input", () => {
      els.temperatureValue.textContent = Number(els.temperature.value).toFixed(1);
      saveSettings();
    });
    els.maxTokens.addEventListener("input", saveSettings);
  }

  async function init() {
    loadSettings();
    bindEvents();
    autoResizePrompt();
    await loadInitial();
    setInterval(pollStatus, 1500);
  }

  init();
})();
