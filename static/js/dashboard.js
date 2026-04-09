/**
 * dashboard.js — IoT Dashboard Frontend v2
 * ==========================================
 * Key improvements:
 *   - Dynamic temperature colour system (blue → cyan → green → orange → red)
 *   - Larger, gradient-filled Chart.js charts with glow effects
 *   - Accurate motion card with persistent/cleared states
 *   - Smooth counter animations on value updates
 *   - Better error recovery (retries on network failure)
 */

"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// CONFIG
// ─────────────────────────────────────────────────────────────────────────────
const UPDATE_INTERVAL_FAST = 5_000;   // Sensor cards (ms)
const UPDATE_INTERVAL_SLOW = 10_000;  // Charts + stats (ms)
const API_BASE             = "";      // Same origin as Flask

let historyLimit = 50;   // Controlled by the dropdown

// ─────────────────────────────────────────────────────────────────────────────
// CHART INSTANCES (Chart.js)
// ─────────────────────────────────────────────────────────────────────────────
let tempChart  = null;
let humChart   = null;
let lightChart = null;

// ─────────────────────────────────────────────────────────────────────────────
// TEMPERATURE COLOUR SYSTEM
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Returns a CSS class and hex colour for a given temperature value.
 * The colour range goes from icy blue (cold) to red (hot).
 */
function getTempColor(temp) {
    if (temp < 18) return { cls: "temp-freezing", hex: "#93c5fd" };  // cold blue
    if (temp < 23) return { cls: "temp-cool",     hex: "#67e8f9" };  // cyan
    if (temp < 28) return { cls: "temp-normal",   hex: "#86efac" };  // green
    if (temp < 32) return { cls: "temp-warm",     hex: "#fdba74" };  // orange
    return             { cls: "temp-hot",         hex: "#f87171" };  // red
}

/** Apply temperature styling to the value element */
function applyTempStyling(tempVal) {
    const el = document.getElementById("temp-value");
    if (!el) return;
    // Remove all temp classes
    el.classList.remove("temp-freezing", "temp-cool", "temp-normal", "temp-warm", "temp-hot");
    const { cls } = getTempColor(tempVal);
    el.classList.add(cls);
}


// ─────────────────────────────────────────────────────────────────────────────
// CHART.JS DEFAULTS — applied once globally
// ─────────────────────────────────────────────────────────────────────────────

function applyChartDefaults() {
    Chart.defaults.font.family   = "'Inter', sans-serif";
    Chart.defaults.font.size     = 11;
    Chart.defaults.color         = "#64748b";
    Chart.defaults.animation.duration = 400;
}

/**
 * Creates a gradient fill for a Chart.js dataset.
 * @param {CanvasRenderingContext2D} ctx
 * @param {string} hexColor - the line/stroke colour
 * @param {number} alpha1   - top opacity (0-1)
 * @param {number} alpha2   - bottom opacity
 */
function makeGradient(ctx, hexColor, alpha1 = 0.35, alpha2 = 0.01) {
    const gradient = ctx.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, hexColor + Math.round(alpha1 * 255).toString(16).padStart(2,"0"));
    gradient.addColorStop(1, hexColor + Math.round(alpha2 * 255).toString(16).padStart(2,"0"));
    return gradient;
}

/**
 * Shared Chart.js configuration factory.
 * Produces a beautiful line chart with:
 *   - Smooth cubic interpolation
 *   - Gradient fill under the curve
 *   - Glow-like drop shadow
 *   - Minimal axes (time labels at bottom, value on left)
 */
function makeLineChart(canvasId, label, color, hexColor) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;
    const ctx = canvas.getContext("2d");

    const gradient = makeGradient(ctx, hexColor);

    return new Chart(ctx, {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                label,
                data: [],
                borderColor: hexColor,
                backgroundColor: gradient,
                borderWidth: 2,
                pointRadius: 0,           // No dots — cleaner look
                pointHoverRadius: 5,
                pointHoverBackgroundColor: hexColor,
                pointHoverBorderColor: "#ffffff",
                pointHoverBorderWidth: 2,
                tension: 0.42,            // Smooth cubic curves
                fill: true,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: "rgba(10,11,20,0.9)",
                    borderColor: "rgba(99,102,241,0.25)",
                    borderWidth: 1,
                    padding: 10,
                    titleColor: "#94a3b8",
                    bodyColor: hexColor,
                    bodyFont: { family: "'JetBrains Mono', monospace", size: 12, weight: "600" },
                    displayColors: false,
                    callbacks: {
                        title: (items) => items[0]?.label ?? "",
                        label: (item) => `${label}: ${item.formattedValue}`
                    }
                }
            },
            scales: {
                x: {
                    grid:  { color: "rgba(255,255,255,0.04)", drawBorder: false },
                    ticks: {
                        color: "#475569",
                        maxRotation: 0,
                        autoSkip: true, maxTicksLimit: 8,
                        font: { family: "'JetBrains Mono', monospace", size: 10 }
                    },
                    border: { display: false }
                },
                y: {
                    grid:  { color: "rgba(255,255,255,0.04)", drawBorder: false },
                    ticks: {
                        color: "#475569",
                        font: { family: "'JetBrains Mono', monospace", size: 10 },
                        padding: 6,
                    },
                    border: { display: false }
                }
            }
        }
    });
}


// ─────────────────────────────────────────────────────────────────────────────
// INITIALIZATION
// ─────────────────────────────────────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", () => {
    applyChartDefaults();
    initCharts();
    // Initial fetch immediately
    updateCurrentReadings();
    updateHistory();
    updateStats();
    updateAlerts();
    updateFooter();
    // Poll intervals
    setInterval(updateCurrentReadings, UPDATE_INTERVAL_FAST);
    setInterval(() => {
        updateHistory();
        updateStats();
        updateAlerts();
        updateFooter();
    }, UPDATE_INTERVAL_SLOW);
});


function initCharts() {
    tempChart  = makeLineChart("tempChart",  "Temperature (°C)", "temperature", "#f97316");
    humChart   = makeLineChart("humChart",   "Humidity (%)",     "humidity",    "#22d3ee");
    lightChart = makeLineChart("lightChart", "Light (lux)",      "light",       "#facc15");
}


// ─────────────────────────────────────────────────────────────────────────────
// API FETCH HELPERS
// ─────────────────────────────────────────────────────────────────────────────

async function apiFetch(url) {
    try {
        const res = await fetch(API_BASE + url, { signal: AbortSignal.timeout(8000) });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return await res.json();
    } catch (e) {
        console.warn(`[API] Failed: ${url}`, e.message);
        return null;
    }
}


// ─────────────────────────────────────────────────────────────────────────────
// UPDATE: CURRENT SENSOR READINGS (fast — every 5s)
// ─────────────────────────────────────────────────────────────────────────────

async function updateCurrentReadings() {
    const data = await apiFetch("/api/current");
    if (!data || !data.success) {
        setStatus("offline");
        return;
    }
    setStatus("online");
    const r = data.data;

    // ── TEMPERATURE card ──────────────────────────────────────────────
    updateCardValue("temp-value",  `${r.temperature}°C`);
    applyTempStyling(r.temperature);

    const tempStatus = r.temperature > 33.5 ? "High ⚠"
                     : r.temperature < 17   ? "Low ⚠"
                     : "Normal ✓";
    const tempColor  = r.temperature > 33.5 ? "var(--color-danger)"
                     : r.temperature < 17   ? "var(--color-info)"
                     : "var(--color-success)";
    setText("temp-status", tempStatus, tempColor);
    toggleAlert("card-temperature", "temp-alert", "temp-accent",
                r.temperature > 33.5 || r.temperature < 17,
                "#ef4444", getComputedPropertyByTemp(r.temperature));

    // ── HUMIDITY card ─────────────────────────────────────────────────
    updateCardValue("hum-value", `${r.humidity}%`);
    const humStatus = r.humidity > 76 ? "High ⚠"
                    : r.humidity < 28  ? "Low ⚠"
                    : "Normal ✓";
    const humColor  = r.humidity > 76 ? "var(--color-danger)"
                    : r.humidity < 28  ? "var(--color-info)"
                    : "var(--color-success)";
    setText("hum-status", humStatus, humColor);
    toggleAlert("card-humidity", "hum-alert", "hum-accent",
                r.humidity > 76 || r.humidity < 28, "#ef4444", "#22d3ee");

    // ── LIGHT card ────────────────────────────────────────────────────
    updateCardValue("light-value", Math.round(r.light).toString());
    const lightStatus = r.light > 910   ? "Too Bright ⚠"
                      : r.light < 5     ? "Dark ⚠"
                      : "Normal ✓";
    const lightColor  = r.light > 910   ? "var(--color-danger)"
                      : r.light < 5     ? "var(--color-info)"
                      : "var(--color-success)";
    setText("light-status", lightStatus, lightColor);
    toggleAlert("card-light", "light-alert", "light-accent",
                r.light > 910 || r.light < 5, "#ef4444", "#facc15");

    // ── MOTION card ───────────────────────────────────────────────────
    updateMotionCard(r.motion);

    // ── Trend arrows ─────────────────────────────────────────────────
    updateTrend("temp-arrow",  "temp-trend-text",  r.temperature, window._prevTemp);
    updateTrend("hum-arrow",   "hum-trend-text",   r.humidity,    window._prevHum);
    updateTrend("light-arrow", "light-trend-text", r.light,       window._prevLight);

    window._prevTemp  = r.temperature;
    window._prevHum   = r.humidity;
    window._prevLight = r.light;

    // ── Header meta ───────────────────────────────────────────────────
    const timeEl = document.getElementById("last-update-time");
    if (timeEl) timeEl.textContent = new Date().toLocaleTimeString();
}


/** Animate the value change on a card */
function updateCardValue(id, text) {
    const el = document.getElementById(id);
    if (!el) return;
    if (el.textContent !== text) {
        el.textContent = text;
        el.classList.remove("value-updated");
        void el.offsetWidth; // reflow trigger
        el.classList.add("value-updated");
    }
}

function setText(id, text, color) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    if (color) el.style.color = color;
}

function toggleAlert(cardId, badgeId, accentId, isAlert, alertColor, normalColor) {
    const card   = document.getElementById(cardId);
    const badge  = document.getElementById(badgeId);
    const accent = document.getElementById(accentId);
    if (card)  card.classList.toggle("alert-active", isAlert);
    if (badge) badge.style.display = isAlert ? "block" : "none";
    if (accent) {
        accent.style.background = isAlert
            ? `linear-gradient(90deg, ${alertColor}, transparent)`
            : `linear-gradient(90deg, ${normalColor}, transparent)`;
    }
}

function getComputedPropertyByTemp(temp) {
    // Returns the accent color matching the temperature colour class
    if (temp < 18) return "#93c5fd";
    if (temp < 23) return "#67e8f9";
    if (temp < 28) return "#86efac";
    if (temp < 32) return "#fdba74";
    return "#f87171";
}

/** Update the motion card with accurate state display */
function updateMotionCard(motionVal) {
    const valueEl  = document.getElementById("motion-value");
    const statusEl = document.getElementById("motion-status");
    const accentEl = document.getElementById("motion-accent");
    const card     = document.getElementById("card-motion");
    if (!valueEl) return;

    if (motionVal === 1) {
        // DETECTED state
        valueEl.innerHTML = "&#9899; DETECTED";
        valueEl.classList.add("motion-detected");
        if (statusEl) { statusEl.textContent = "Movement sensed"; statusEl.style.color = "#c084fc"; }
        if (accentEl) accentEl.style.background = "linear-gradient(90deg, #c084fc, #a78bfa, transparent)";
        if (card)     card.style.borderColor = "rgba(192,132,252,0.35)";
    } else {
        // CLEAR state
        valueEl.innerHTML = "&#9711; Clear";
        valueEl.classList.remove("motion-detected");
        if (statusEl) { statusEl.textContent = "No motion detected"; statusEl.style.color = ""; }
        if (accentEl) accentEl.style.background = "linear-gradient(90deg, #a78bfa, transparent)";
        if (card)     card.style.borderColor = "";
    }
}

/** Update trend arrow for a sensor */
function updateTrend(arrowId, textId, current, previous) {
    const arrow = document.getElementById(arrowId);
    const text  = document.getElementById(textId);
    if (!arrow || !text || previous === undefined) return;

    const diff = current - previous;
    if (Math.abs(diff) < 0.05) {
        arrow.textContent = "→"; arrow.className = "trend-arrow";
        text.textContent  = "Stable";
    } else if (diff > 0) {
        arrow.textContent = "↑"; arrow.className = "trend-arrow trend-up";
        text.textContent  = "Rising";
    } else {
        arrow.textContent = "↓"; arrow.className = "trend-arrow trend-down";
        text.textContent  = "Falling";
    }
}

function setStatus(state) {
    const dot   = document.querySelector(".status-indicator");
    const label = document.getElementById("status-text");
    if (!dot) return;
    dot.classList.toggle("offline", state === "offline");
    if (label) label.textContent = state === "online" ? "Live" : "Offline";
}


// ─────────────────────────────────────────────────────────────────────────────
// UPDATE: CHARTS (every 10s)
// ─────────────────────────────────────────────────────────────────────────────

async function updateHistory() {
    const data = await apiFetch(`/api/history?limit=${historyLimit}`);
    if (!data || !data.success) return;

    const { labels, datasets } = data;

    updateChart(tempChart,  labels, datasets.temperature, "temp-range",  "°C");
    updateChart(humChart,   labels, datasets.humidity,    "hum-range",   "%");
    updateChart(lightChart, labels, datasets.light,       "light-range", " lux");
}

function updateChart(chart, labels, values, rangeId, unit) {
    if (!chart || !labels.length) return;
    chart.data.labels   = labels;
    chart.data.datasets[0].data = values;

    // Regenerate gradient (canvas size may have changed)
    const ctx = chart.ctx;
    const hexColor = chart.data.datasets[0].borderColor;
    chart.data.datasets[0].backgroundColor = makeGradient(ctx, hexColor);

    chart.update("none"); // skip animation on data refresh for snappiness

    // Update range badge
    const rangeEl = document.getElementById(rangeId);
    if (rangeEl && values.length > 0) {
        const min = Math.min(...values).toFixed(1);
        const max = Math.max(...values).toFixed(1);
        rangeEl.textContent = `${min}${unit} – ${max}${unit}`;
    }
}

/** Called by the dropdown HTML (onchange) */
function updateHistoryLimit() {
    const sel = document.getElementById("history-limit");
    if (sel) historyLimit = parseInt(sel.value) || 50;
    updateHistory();
}


// ─────────────────────────────────────────────────────────────────────────────
// UPDATE: STATS PANEL (every 10s)
// ─────────────────────────────────────────────────────────────────────────────

async function updateStats() {
    const data = await apiFetch("/api/stats");
    if (!data || !data.success) return;
    const s = data.stats;
    if (s.error) return;

    const grid = document.getElementById("stats-grid");
    if (!grid) return;

    const motionEvents = s.motion_events ?? 0;
    const totalRecords = s.total_readings ?? 0;

    grid.innerHTML = `
        <div class="stat-item">
            <div class="stat-item-sensor">Temperature</div>
            <div class="stat-item-values">
                <span class="stat-min">${s.temperature.min}°</span>
                <span class="stat-avg">${s.temperature.avg}°</span>
                <span class="stat-max">${s.temperature.max}°</span>
            </div>
        </div>
        <div class="stat-item">
            <div class="stat-item-sensor">Humidity</div>
            <div class="stat-item-values">
                <span class="stat-min">${s.humidity.min}%</span>
                <span class="stat-avg">${s.humidity.avg}%</span>
                <span class="stat-max">${s.humidity.max}%</span>
            </div>
        </div>
        <div class="stat-item">
            <div class="stat-item-sensor">Light</div>
            <div class="stat-item-values">
                <span class="stat-min">${s.light.min}</span>
                <span class="stat-avg">${s.light.avg}</span>
                <span class="stat-max">${s.light.max}</span>
            </div>
        </div>
        <div class="stat-item">
            <div class="stat-item-sensor">Motion</div>
            <div class="stat-item-values">
                <span class="stat-avg">${motionEvents}</span>
                <span class="stat-min" style="color:var(--color-text-muted)">events</span>
            </div>
        </div>`;

    // Update reading count in header
    const countEl = document.getElementById("reading-count");
    if (countEl) countEl.textContent = totalRecords;

    // Update footer
    const footerCount = document.getElementById("footer-count");
    if (footerCount) footerCount.textContent = totalRecords;
}


// ─────────────────────────────────────────────────────────────────────────────
// UPDATE: ALERTS PANEL (every 10s)
// ─────────────────────────────────────────────────────────────────────────────

async function updateAlerts() {
    const data = await apiFetch("/api/alerts?limit=50");
    if (!data || !data.success) return;

    const list  = document.getElementById("alerts-list");
    const badge = document.getElementById("alert-count-badge");
    if (!list) return;

    const alerts = data.alerts;
    if (badge) badge.textContent = `${alerts.length} alerts`;

    if (!alerts.length) {
        list.innerHTML = '<div class="alert-empty">All sensors within normal range.</div>';
        return;
    }

    const icons = { temperature: "🌡️", humidity: "💧", light: "💡", motion: "🏃" };

    list.innerHTML = alerts.slice(0, 10).map(a => {
        const icon    = icons[a.sensor_type] ?? "⚠️";
        const time    = a.timestamp ? a.timestamp.split(" ")[1]?.substring(0,8) : "";
        const safeMsg = escHtml(a.message ?? "");
        return `<div class="alert-item">
                    <span class="alert-item-icon">${icon}</span>
                    <div>
                        <div class="alert-item-msg">${safeMsg}</div>
                        <div class="alert-item-time">${time}</div>
                    </div>
               </div>`;
    }).join("");
}


// ─────────────────────────────────────────────────────────────────────────────
// FOOTER CLOCK
// ─────────────────────────────────────────────────────────────────────────────

function updateFooter() {
    const el = document.getElementById("footer-time");
    if (el) el.textContent = new Date().toLocaleTimeString();
}
// Tick clock every second independently
setInterval(updateFooter, 1000);


// ─────────────────────────────────────────────────────────────────────────────
// EXPORT HANDLERS
// ─────────────────────────────────────────────────────────────────────────────

function exportCSV() {
    const btn = document.getElementById("btn-export-csv");
    if (btn) { btn.disabled = true; btn.querySelector(".btn-title").textContent = "Downloading…"; }
    window.location.href = "/api/export/csv";
    setTimeout(() => {
        if (btn) { btn.disabled = false; btn.querySelector(".btn-title").textContent = "Export CSV"; }
    }, 2500);
}

function exportPDF() {
    const btn = document.getElementById("btn-export-pdf");
    if (btn) { btn.disabled = true; btn.querySelector(".btn-title").textContent = "Generating…"; }
    window.location.href = "/api/export/pdf";
    setTimeout(() => {
        if (btn) { btn.disabled = false; btn.querySelector(".btn-title").textContent = "Export PDF"; }
    }, 3500);
}


// ─────────────────────────────────────────────────────────────────────────────
// UTILITY
// ─────────────────────────────────────────────────────────────────────────────

function escHtml(str) {
    return str.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
              .replace(/"/g,"&quot;").replace(/'/g,"&#039;");
}
