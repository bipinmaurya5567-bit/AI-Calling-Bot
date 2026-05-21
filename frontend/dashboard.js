// dashboard.js — AI Calling Bot Dashboard

const API_BASE = "";
let API_KEY = "";
let allCalls = [];

// ── API Key gate ─────────────────────────────────────────────────────────────
const apikeyOverlay = document.getElementById("apikey-overlay");
const apikeyInput   = document.getElementById("apikey-input");
const btnSaveKey    = document.getElementById("btn-save-key");

btnSaveKey.addEventListener("click", () => {
  const key = apikeyInput.value.trim();
  if (!key) return;
  API_KEY = key;
  sessionStorage.setItem("bot_api_key", key);
  apikeyOverlay.classList.add("hidden");
  init();
});

// Pre-fill from session
const savedKey = sessionStorage.getItem("bot_api_key");
if (savedKey) {
  API_KEY = savedKey;
  apikeyOverlay.classList.add("hidden");
  document.addEventListener("DOMContentLoaded", init);
}

// ── Fetch helpers ─────────────────────────────────────────────────────────────
async function apiFetch(path) {
  const r = await fetch(API_BASE + path, {
    headers: { "X-API-Key": API_KEY }
  });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}

// ── Init ──────────────────────────────────────────────────────────────────────
async function init() {
  await Promise.all([loadAnalytics(), loadCalls()]);
  loadHealth();
  setInterval(loadHealth, 15000);
}

// ── Analytics ─────────────────────────────────────────────────────────────────
async function loadAnalytics() {
  try {
    const d = await apiFetch("/api/analytics");
    document.getElementById("stat-calls-today").querySelector(".stat-value").textContent =
      d.calls_today ?? "0";
    document.getElementById("stat-calls-total").querySelector(".stat-value").textContent =
      d.calls_alltime ?? "0";
    document.getElementById("stat-callers").querySelector(".stat-value").textContent =
      d.unique_callers ?? "0";
    document.getElementById("stat-achievements").querySelector(".stat-value").textContent =
      d.total_achievements ?? "0";
    const avg = d.avg_duration_seconds ?? 0;
    document.getElementById("stat-avg-dur").querySelector(".stat-value").textContent =
      avg < 60 ? `${avg}s` : `${Math.floor(avg/60)}m ${avg%60}s`;

    // Keywords
    const container = document.getElementById("keywords-container");
    if (d.top_keywords && d.top_keywords.length) {
      container.innerHTML = d.top_keywords.map(([word, count]) =>
        `<span class="keyword-chip">${word}<span class="keyword-count">${count}</span></span>`
      ).join("");
    } else {
      container.innerHTML = `<p class="muted">No achievements recorded yet.</p>`;
    }
  } catch (e) {
    console.error("Analytics error:", e);
  }
}

// ── Health ─────────────────────────────────────────────────────────────────────
async function loadHealth() {
  try {
    const d = await fetch(API_BASE + "/health").then(r => r.json());
    document.getElementById("stat-active").querySelector(".stat-value").textContent =
      d.active_calls ?? "0";
  } catch (e) {}
}

// ── Calls Table ───────────────────────────────────────────────────────────────
async function loadCalls() {
  try {
    const d = await apiFetch("/api/calls");
    allCalls = d.calls || [];
    renderTable(allCalls);
  } catch (e) {
    document.getElementById("calls-tbody").innerHTML =
      `<tr><td colspan="6" class="empty-row">Failed to load calls. Check API key.</td></tr>`;
  }
}

function renderTable(calls) {
  const tbody = document.getElementById("calls-tbody");
  if (!calls.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-row">No calls yet. Trigger the first call!</td></tr>`;
    return;
  }
  tbody.innerHTML = calls.map(c => `
    <tr>
      <td>${c.id}</td>
      <td>${esc(c.name || "—")}</td>
      <td>${esc(c.phone || "—")}</td>
      <td>${esc(c.date || "—")}</td>
      <td>${fmtDur(c.duration)}</td>
      <td><button class="transcript-btn" onclick="openTranscript(${c.id}, '${esc(c.name)}')">View →</button></td>
    </tr>
  `).join("");
}

// ── Search ─────────────────────────────────────────────────────────────────────
document.getElementById("search-input").addEventListener("input", e => {
  const q = e.target.value.toLowerCase();
  const filtered = allCalls.filter(c =>
    (c.name || "").toLowerCase().includes(q) ||
    (c.phone || "").toLowerCase().includes(q)
  );
  renderTable(filtered);
});

// ── Transcript Modal ──────────────────────────────────────────────────────────
const modalOverlay = document.getElementById("modal-overlay");
const modalTitle   = document.getElementById("modal-title");
const modalBody    = document.getElementById("modal-body");

async function openTranscript(id, name) {
  modalTitle.textContent = `Transcript — ${name}`;
  modalBody.innerHTML = `<p class="muted">Loading…</p>`;
  modalOverlay.classList.remove("hidden");
  try {
    const d = await apiFetch(`/api/calls/${id}/transcript`);
    const turns = d.transcript || [];
    if (!turns.length) {
      modalBody.innerHTML = `<p class="muted">No conversation recorded.</p>`;
      return;
    }
    modalBody.innerHTML = turns.map(t => `
      <div class="turn">
        <div class="turn-role ${t.role === 'user' ? 'user' : 'bot'}">
          ${t.role === 'user' ? '👤 You' : '🤖 Bot'}
        </div>
        <div class="turn-text">${esc(t.content)}</div>
      </div>
    `).join("");
  } catch (e) {
    modalBody.innerHTML = `<p class="muted" style="color:#ef4444">Error loading transcript.</p>`;
  }
}

document.getElementById("modal-close").addEventListener("click", () => {
  modalOverlay.classList.add("hidden");
});
modalOverlay.addEventListener("click", e => {
  if (e.target === modalOverlay) modalOverlay.classList.add("hidden");
});

// ── New Call Modal ────────────────────────────────────────────────────────────
const callModalOverlay = document.getElementById("call-modal-overlay");
document.getElementById("btn-call-modal").addEventListener("click", () =>
  callModalOverlay.classList.remove("hidden"));
document.getElementById("call-modal-close").addEventListener("click", () =>
  callModalOverlay.classList.add("hidden"));
callModalOverlay.addEventListener("click", e => {
  if (e.target === callModalOverlay) callModalOverlay.classList.add("hidden");
});

document.getElementById("btn-trigger-call").addEventListener("click", async () => {
  const number = document.getElementById("call-number").value.trim();
  const name   = document.getElementById("call-name").value.trim() || "Friend";
  const msg    = document.getElementById("call-status-msg");
  if (!number) { showMsg(msg, "Please enter a phone number.", "error"); return; }
  try {
    showMsg(msg, "Initiating call…", "");
    const r = await apiFetch(`/api/make-call?number=${encodeURIComponent(number)}&name=${encodeURIComponent(name)}`);
    showMsg(msg, `✅ Call initiated! SID: ${r.call?.call_sid || "N/A"}`, "success");
    setTimeout(() => { callModalOverlay.classList.add("hidden"); loadCalls(); }, 2500);
  } catch (e) {
    showMsg(msg, `❌ Failed: ${e.message}`, "error");
  }
});

// ── Refresh ───────────────────────────────────────────────────────────────────
document.getElementById("btn-refresh").addEventListener("click", () => init());

// ── Utils ─────────────────────────────────────────────────────────────────────
function esc(str) {
  return String(str)
    .replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

function fmtDur(s) {
  if (!s) return "—";
  return s < 60 ? `${s}s` : `${Math.floor(s/60)}m ${s%60}s`;
}

function showMsg(el, text, type) {
  el.textContent = text;
  el.className = `status-msg ${type}`;
  el.classList.remove("hidden");
}
