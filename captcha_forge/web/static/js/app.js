/**
 * CaptchaForge — Frontend Application
 * Single-page app that talks to the Flask REST API.
 */

"use strict";

// ═══════════════════════════════════════════════════════════
//  State
// ═══════════════════════════════════════════════════════════

const state = {
  activeTab: "generator",
  captchaType: "text",
  difficulty: "medium",
  palette: "random",
  length: 6,
  width: 320,
  height: 120,
  bgMode: "gradient",
  currentResult: null,     // last generated captcha result
  currentSessionId: null,  // session for inline verification
  history: [],             // array of {dataUri, type, difficulty, id}
};

// ═══════════════════════════════════════════════════════════
//  DOM references
// ═══════════════════════════════════════════════════════════

const $ = id => document.getElementById(id);
const $$ = sel => document.querySelectorAll(sel);

const elements = {
  // Tabs
  navBtns: $$(".nav-btn"),
  tabPanels: $$(".tab-panel"),

  // Theme
  themeToggle: $("themeToggle"),

  // Generator
  typeBtns: $$(".type-btn"),
  diffBtns: $$(".diff-btn"),
  paletteSelect: $("paletteSelect"),
  lengthRange: $("lengthRange"),
  lengthHint: $("lengthHint"),
  widthInput: $("widthInput"),
  heightInput: $("heightInput"),
  bgModeSelect: $("bgModeSelect"),
  generateBtn: $("generateBtn"),
  lengthGroup: $("lengthGroup"),

  // Preview
  previewCanvas: $("previewCanvas"),
  previewPlaceholder: $("previewPlaceholder"),
  previewImage: $("previewImage"),
  previewSpinner: $("previewSpinner"),
  copyBtn: $("copyBtn"),
  downloadBtn: $("downloadBtn"),

  // Meta
  metaType: $("metaType"),
  metaDiff: $("metaDiff"),
  metaId: $("metaId"),

  // Inline verify
  verifyWidget: $("verifyWidget"),
  verifyHint: $("verifyHint"),
  verifyInput: $("verifyInput"),
  verifyBtn: $("verifyBtn"),
  verifyResult: $("verifyResult"),
  revealAnswer: $("revealAnswer"),
  answerReveal: $("answerReveal"),

  // History
  historyList: $("historyList"),
  clearHistoryBtn: $("clearHistoryBtn"),

  // Batch
  batchCount: $("batchCount"),
  batchCountHint: $("batchCountHint"),
  batchType: $("batchType"),
  batchDifficulty: $("batchDifficulty"),
  batchPalette: $("batchPalette"),
  batchGenerateBtn: $("batchGenerateBtn"),
  batchResults: $("batchResults"),
  batchProgress: $("batchProgress"),
  batchProgressFill: $("batchProgressFill"),
  batchProgressLabel: $("batchProgressLabel"),

  // Verify tab
  verifySessionId: $("verifySessionId"),
  verifyAnswer: $("verifyAnswer"),
  verifySubmitBtn: $("verifySubmitBtn"),
  verifyOutput: $("verifyOutput"),
  inspectSessionId: $("inspectSessionId"),
  inspectBtn: $("inspectBtn"),
  inspectOutput: $("inspectOutput"),

  // Stats
  refreshStatsBtn: $("refreshStatsBtn"),
  statsCards: $("statsCards"),
  sessionsBody: $("sessionsBody"),

  // Toast
  toastContainer: $("toastContainer"),
};

// ═══════════════════════════════════════════════════════════
//  API helpers
// ═══════════════════════════════════════════════════════════

async function apiPost(endpoint, body) {
  const res = await fetch(`/api/${endpoint}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

async function apiGet(endpoint) {
  const res = await fetch(`/api/${endpoint}`);
  return res.json();
}

// ═══════════════════════════════════════════════════════════
//  Toast notifications
// ═══════════════════════════════════════════════════════════

function toast(message, type = "info", duration = 3000) {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  elements.toastContainer.appendChild(el);
  setTimeout(() => {
    el.style.animation = "fadeOut 0.3s ease forwards";
    setTimeout(() => el.remove(), 300);
  }, duration);
}

// ═══════════════════════════════════════════════════════════
//  Tab navigation
// ═══════════════════════════════════════════════════════════

function switchTab(tabId) {
  state.activeTab = tabId;
  elements.navBtns.forEach(btn => btn.classList.toggle("active", btn.dataset.tab === tabId));
  elements.tabPanels.forEach(panel => {
    panel.classList.toggle("active", panel.id === `tab-${tabId}`);
  });
  if (tabId === "stats") loadStats();
}

elements.navBtns.forEach(btn => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

// ═══════════════════════════════════════════════════════════
//  Theme toggle
// ═══════════════════════════════════════════════════════════

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("theme", theme);
}

elements.themeToggle.addEventListener("click", () => {
  const current = document.documentElement.getAttribute("data-theme") || "dark";
  applyTheme(current === "dark" ? "light" : "dark");
});

// Restore saved theme
applyTheme(localStorage.getItem("theme") || "dark");

// ═══════════════════════════════════════════════════════════
//  Generator controls
// ═══════════════════════════════════════════════════════════

// Type buttons
elements.typeBtns.forEach(btn => {
  btn.addEventListener("click", () => {
    elements.typeBtns.forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.captchaType = btn.dataset.type;
    // Show/hide length option
    elements.lengthGroup.style.display = state.captchaType === "text" ? "" : "none";
    updateVerifyHint();
  });
});

// Difficulty buttons
elements.diffBtns.forEach(btn => {
  btn.addEventListener("click", () => {
    elements.diffBtns.forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.difficulty = btn.dataset.diff;
  });
});

// Range inputs
elements.lengthRange.addEventListener("input", () => {
  state.length = parseInt(elements.lengthRange.value);
  elements.lengthHint.textContent = state.length;
});

elements.widthInput.addEventListener("change", () => { state.width = parseInt(elements.widthInput.value) || 320; });
elements.heightInput.addEventListener("change", () => { state.height = parseInt(elements.heightInput.value) || 120; });
elements.paletteSelect.addEventListener("change", () => { state.palette = elements.paletteSelect.value; });
elements.bgModeSelect.addEventListener("change", () => { state.bgMode = elements.bgModeSelect.value; });

// ═══════════════════════════════════════════════════════════
//  Palette loading
// ═══════════════════════════════════════════════════════════

async function loadPalettes() {
  try {
    const data = await apiGet("palettes");
    const names = data.palettes || [];
    const populateSelect = (sel) => {
      const existing = ["random"];
      [...sel.options].forEach(o => {
        if (!existing.includes(o.value)) sel.remove(sel.options.length - 1);
      });
      names.forEach(name => {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name.replace("_", " ").replace(/\b\w/g, c => c.toUpperCase());
        sel.appendChild(opt);
      });
    };
    populateSelect(elements.paletteSelect);
    populateSelect(elements.batchPalette);
  } catch (e) {
    console.warn("Could not load palettes:", e);
  }
}

// ═══════════════════════════════════════════════════════════
//  Generate
// ═══════════════════════════════════════════════════════════

elements.generateBtn.addEventListener("click", generateCaptcha);

async function generateCaptcha() {
  setGenerating(true);

  const body = {
    type: state.captchaType,
    difficulty: state.difficulty,
    palette: state.palette,
    width: state.width,
    height: state.height,
    create_session: true,
  };
  if (state.captchaType === "text") body.length = state.length;

  try {
    const data = await apiPost("generate", body);
    if (!data.ok) {
      toast(data.error || "Generation failed", "error");
      return;
    }
    handleGenerateResult(data);
  } catch (err) {
    toast("Network error — is the server running?", "error");
    console.error(err);
  } finally {
    setGenerating(false);
  }
}

function handleGenerateResult(data) {
  state.currentResult = data;
  state.currentSessionId = data.session_id || null;

  // Update preview image
  elements.previewPlaceholder.classList.add("hidden");
  elements.previewImage.classList.remove("hidden");
  elements.previewImage.src = data.data_uri;

  // Metadata
  elements.metaType.textContent = data.captcha_type;
  elements.metaDiff.textContent = data.difficulty;
  elements.metaId.textContent = data.captcha_id;
  elements.metaId.title = data.captcha_id;

  // Enable buttons
  elements.copyBtn.disabled = false;
  elements.downloadBtn.disabled = false;

  // Verify widget
  elements.verifyWidget.classList.remove("hidden");
  elements.verifyInput.value = "";
  elements.verifyResult.classList.add("hidden");
  elements.answerReveal.removeAttribute("open");
  elements.revealAnswer.textContent = data.metadata?.text || data.metadata?.expression || data.answer || "";

  // Update hint for pattern
  updateVerifyHint(data);

  // Add to history
  addToHistory(data);
}

function updateVerifyHint(data) {
  if (!data) {
    elements.verifyHint.textContent = state.captchaType === "pattern"
      ? "Enter the position of the odd cell, e.g. R2C3"
      : "Type the characters shown in the captcha above.";
    return;
  }
  if (data.captcha_type === "pattern") {
    const rows = data.metadata?.rows || "?";
    const cols = data.metadata?.cols || "?";
    elements.verifyHint.textContent = `Grid: ${rows}×${cols}. Find the odd cell and enter its position (e.g. R2C3).`;
  } else if (data.captcha_type === "math") {
    elements.verifyHint.textContent = `Solve: ${data.metadata?.expression || "?"} — enter the numeric answer.`;
  } else {
    elements.verifyHint.textContent = "Type the characters shown in the captcha above.";
  }
}

function setGenerating(loading) {
  elements.generateBtn.disabled = loading;
  elements.previewSpinner.classList.toggle("hidden", !loading);
  if (loading) elements.generateBtn.textContent = "Generating…";
  else {
    elements.generateBtn.innerHTML = `<svg viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M4 2a1 1 0 011 1v2.101a7.002 7.002 0 0111.601 2.566 1 1 0 11-1.885.666A5.002 5.002 0 005.999 7H9a1 1 0 010 2H4a1 1 0 01-1-1V3a1 1 0 011-1zm.008 9.057a1 1 0 011.276.61A5.002 5.002 0 0014.001 13H11a1 1 0 110-2h5a1 1 0 011 1v5a1 1 0 11-2 0v-2.101a7.002 7.002 0 01-11.601-2.566 1 1 0 01.61-1.276z" clip-rule="evenodd"/></svg>Generate Captcha`;
  }
}

// ═══════════════════════════════════════════════════════════
//  Copy / Download
// ═══════════════════════════════════════════════════════════

elements.copyBtn.addEventListener("click", async () => {
  if (!state.currentResult?.data_uri) return;
  try {
    const res = await fetch(state.currentResult.data_uri);
    const blob = await res.blob();
    await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
    toast("Image copied to clipboard", "success");
  } catch {
    toast("Copy not supported in this browser", "error");
  }
});

elements.downloadBtn.addEventListener("click", () => {
  if (!state.currentResult?.data_uri) return;
  const a = document.createElement("a");
  a.href = state.currentResult.data_uri;
  a.download = `captcha-${state.currentResult.captcha_id?.slice(0, 8) || "img"}.png`;
  a.click();
  toast("Image downloading…", "info");
});

// ═══════════════════════════════════════════════════════════
//  Inline verification
// ═══════════════════════════════════════════════════════════

elements.verifyBtn.addEventListener("click", verifyInline);
elements.verifyInput.addEventListener("keydown", e => { if (e.key === "Enter") verifyInline(); });

async function verifyInline() {
  const answer = elements.verifyInput.value.trim();
  const sessionId = state.currentSessionId;
  if (!sessionId || !answer) return;

  try {
    const data = await apiPost("verify", { session_id: sessionId, answer });
    const ok = data.success;
    elements.verifyResult.className = `verify-result ${ok ? "success" : "error"}`;
    elements.verifyResult.textContent = ok
      ? `✓ ${data.message}`
      : `✗ ${data.message}`;
    elements.verifyResult.classList.remove("hidden");

    if (ok) {
      toast("Captcha verified successfully!", "success");
      elements.verifyInput.disabled = true;
      elements.verifyBtn.disabled = true;
    }
  } catch (err) {
    toast("Verification request failed", "error");
  }
}

// ═══════════════════════════════════════════════════════════
//  History
// ═══════════════════════════════════════════════════════════

function addToHistory(data) {
  state.history.unshift(data);
  if (state.history.length > 20) state.history = state.history.slice(0, 20);
  renderHistory();
}

function renderHistory() {
  const list = elements.historyList;
  if (!state.history.length) {
    list.innerHTML = `<p class="history-empty">No captchas generated yet.</p>`;
    return;
  }
  list.innerHTML = state.history.map((item, idx) => `
    <div class="history-item" data-idx="${idx}" title="Click to restore">
      <span class="history-badge badge-${item.captcha_type}">${item.captcha_type}</span>
      <img src="${item.data_uri}" alt="captcha" loading="lazy" />
      <div class="history-item-meta">
        <span>${item.difficulty}</span>
        <span>${item.captcha_id?.slice(0, 8) || "—"}</span>
      </div>
    </div>
  `).join("");

  list.querySelectorAll(".history-item").forEach(el => {
    el.addEventListener("click", () => {
      const idx = parseInt(el.dataset.idx);
      const item = state.history[idx];
      if (item) handleGenerateResult(item);
    });
  });
}

elements.clearHistoryBtn.addEventListener("click", () => {
  state.history = [];
  renderHistory();
  toast("History cleared", "info");
});

// ═══════════════════════════════════════════════════════════
//  Batch generation
// ═══════════════════════════════════════════════════════════

elements.batchCount.addEventListener("input", () => {
  elements.batchCountHint.textContent = elements.batchCount.value;
});

elements.batchGenerateBtn.addEventListener("click", runBatch);

async function runBatch() {
  const count = parseInt(elements.batchCount.value);
  const type = elements.batchType.value;
  const difficulty = elements.batchDifficulty.value;
  const palette = elements.batchPalette.value;

  elements.batchGenerateBtn.disabled = true;
  elements.batchProgress.classList.remove("hidden");
  elements.batchProgressFill.style.width = "0%";
  elements.batchProgressLabel.textContent = `Generating ${count} captchas…`;
  elements.batchResults.innerHTML = "";

  try {
    const data = await apiPost("batch", { count, type, difficulty, palette, create_sessions: true });
    if (!data.ok) { toast(data.error || "Batch failed", "error"); return; }

    elements.batchProgressFill.style.width = "100%";
    elements.batchProgressLabel.textContent = `Done — ${data.count} captchas generated`;

    const items = data.items || [];
    const grid = document.createElement("div");
    grid.className = "batch-grid";

    items.forEach((item, i) => {
      if (item.error) return;
      const card = document.createElement("div");
      card.className = "batch-card";
      card.innerHTML = `
        <img src="${item.data_uri}" alt="captcha ${i+1}" loading="lazy" />
        <div class="batch-card-footer">
          <strong>#${i+1}</strong> · ${item.difficulty}<br/>
          <span class="mono" style="font-size:0.68rem;opacity:.7">${item.captcha_id?.slice(0,12)}…</span>
        </div>
      `;
      // Click to download
      card.title = "Click to download";
      card.style.cursor = "pointer";
      card.addEventListener("click", () => {
        const a = document.createElement("a");
        a.href = item.data_uri;
        a.download = `captcha-${item.captcha_id?.slice(0,8)}.png`;
        a.click();
      });
      grid.appendChild(card);
    });

    elements.batchResults.appendChild(grid);
    toast(`${data.count} captchas ready — click any to download`, "success");
  } catch (err) {
    toast("Batch request failed", "error");
    console.error(err);
  } finally {
    elements.batchGenerateBtn.disabled = false;
    setTimeout(() => elements.batchProgress.classList.add("hidden"), 2000);
  }
}

// ═══════════════════════════════════════════════════════════
//  Verify tab
// ═══════════════════════════════════════════════════════════

elements.verifySubmitBtn.addEventListener("click", async () => {
  const sessionId = elements.verifySessionId.value.trim();
  const answer = elements.verifyAnswer.value.trim();
  if (!sessionId || !answer) { toast("Please fill in both fields", "error"); return; }

  try {
    const data = await apiPost("verify", { session_id: sessionId, answer });
    const ok = data.success;
    elements.verifyOutput.innerHTML = `
      <div class="result-card ${ok ? "success" : "error"}">
        <h3>${ok ? "✓ Verified" : "✗ Failed"}</h3>
        <p>${data.message}</p>
        <p>Attempts remaining: <strong>${data.attempts_left}</strong></p>
        <p>Code: <code>${data.code}</code></p>
      </div>
    `;
  } catch (err) {
    toast("Request failed", "error");
  }
});

elements.inspectBtn.addEventListener("click", async () => {
  const sessionId = elements.inspectSessionId.value.trim();
  if (!sessionId) { toast("Enter a session ID", "error"); return; }

  try {
    const data = await apiGet(`session/${sessionId}`);
    if (!data.ok) { elements.inspectOutput.innerHTML = `<p style="color:var(--error)">${data.error}</p>`; return; }

    const s = data;
    const expiry = new Date(s.expires_at * 1000).toLocaleTimeString();
    const status = s.is_expired ? "expired" : s.used ? "used" : "active";
    elements.inspectOutput.innerHTML = `
      <div class="result-card ${status === "active" ? "success" : "error"}">
        <h3>Session Inspector</h3>
        <p>ID: <code>${s.session_id}</code></p>
        <p>Type: <strong>${s.captcha_type}</strong> · Difficulty: <strong>${s.difficulty}</strong></p>
        <p>Attempts: <strong>${s.attempts}/${s.max_attempts}</strong></p>
        <p>Expires at: <strong>${expiry}</strong> (${Math.max(0, Math.round(s.remaining_seconds))}s left)</p>
        <p>Status: <span class="status-badge ${status}">${status}</span></p>
      </div>
    `;
  } catch (err) {
    toast("Request failed", "error");
  }
});

// ═══════════════════════════════════════════════════════════
//  Stats
// ═══════════════════════════════════════════════════════════

elements.refreshStatsBtn.addEventListener("click", loadStats);

async function loadStats() {
  try {
    const [statsData, sessionsData] = await Promise.all([
      apiGet("stats"),
      apiGet("sessions?include_used=true"),
    ]);

    // Cards
    const s = statsData;
    const cardDefs = [
      { label: "Total Created", value: s.created, cls: "accent" },
      { label: "Verified", value: s.verified, cls: "success" },
      { label: "Failed", value: s.failed, cls: "error" },
      { label: "Expired", value: s.expired || 0, cls: "" },
      { label: "Locked", value: s.locked || 0, cls: "error" },
      { label: "Active Sessions", value: s.active_sessions, cls: "accent" },
    ];
    elements.statsCards.innerHTML = cardDefs.map(c => `
      <div class="stat-card ${c.cls}">
        <div class="stat-label">${c.label}</div>
        <div class="stat-value">${c.value ?? 0}</div>
      </div>
    `).join("");

    // Sessions table
    const sessions = sessionsData.sessions || [];
    if (!sessions.length) {
      elements.sessionsBody.innerHTML = `<tr><td colspan="6" class="empty-cell">No sessions found.</td></tr>`;
    } else {
      elements.sessionsBody.innerHTML = sessions.map(s => {
        const status = s.is_expired ? "expired" : s.used ? "used" : "active";
        const expiry = new Date(s.expires_at * 1000).toLocaleTimeString();
        return `<tr>
          <td>${s.session_id.slice(0, 14)}…</td>
          <td>${s.captcha_type}</td>
          <td>${s.difficulty}</td>
          <td>${s.attempts}/${s.max_attempts}</td>
          <td>${expiry}</td>
          <td><span class="status-badge ${status}">${status}</span></td>
        </tr>`;
      }).join("");
    }
    toast("Statistics refreshed", "success");
  } catch (err) {
    toast("Could not load statistics", "error");
    console.error(err);
  }
}

// ═══════════════════════════════════════════════════════════
//  Docs tab — active link on scroll
// ═══════════════════════════════════════════════════════════

document.querySelectorAll(".docs-link").forEach(link => {
  link.addEventListener("click", () => {
    document.querySelectorAll(".docs-link").forEach(l => l.classList.remove("active"));
    link.classList.add("active");
  });
});

// ═══════════════════════════════════════════════════════════
//  Keyboard shortcut: G to generate
// ═══════════════════════════════════════════════════════════

document.addEventListener("keydown", e => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
  if (e.key === "g" && state.activeTab === "generator") generateCaptcha();
  if (e.key === "1") switchTab("generator");
  if (e.key === "2") switchTab("batch");
  if (e.key === "3") switchTab("verify");
  if (e.key === "4") switchTab("stats");
});

// ═══════════════════════════════════════════════════════════
//  Auto-generate on load
// ═══════════════════════════════════════════════════════════

async function init() {
  await loadPalettes();
  // Trigger an initial captcha so the UI isn't empty
  generateCaptcha();
}

init();
