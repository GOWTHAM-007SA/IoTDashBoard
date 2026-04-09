/**
 * statistics.js
 * Logic specifically for the detailed statistics page.
 * Assumes dashboard.js is already loaded (for apiFetch, Chart defaults, escHtml).
 */

let combinedChart = null;

function initStatisticsPage() {
    initCombinedChart();
    updateStatsPageGauges();
    updateStatsChart();
    updateStatsPageAlerts();

    // Poll for updates
    setInterval(() => {
        updateStatsPageGauges();
        updateStatsChart();
        updateStatsPageAlerts();
    }, 10_000);
}

function initCombinedChart() {
    const canvas = document.getElementById("combinedChart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    combinedChart = new Chart(ctx, {
        type: "line",
        data: {
            labels: [],
            datasets: [
                {
                    label: "Temperature (°C)",
                    borderColor: "#f97316",
                    backgroundColor: "transparent",
                    borderWidth: 2,
                    tension: 0.4,
                    pointRadius: 0,
                    pointHoverRadius: 4,
                    data: []
                },
                {
                    label: "Humidity (%)",
                    borderColor: "#22d3ee",
                    backgroundColor: "transparent",
                    borderWidth: 2,
                    tension: 0.4,
                    pointRadius: 0,
                    pointHoverRadius: 4,
                    data: []
                },
                {
                    label: "Light (lux ÷ 10)", // Scaled down for visual balance
                    borderColor: "#facc15",
                    backgroundColor: "transparent",
                    borderWidth: 2,
                    tension: 0.4,
                    pointRadius: 0,
                    pointHoverRadius: 4,
                    data: []
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            plugins: {
                legend: {
                    position: "top",
                    labels: { color: "#94a3b8", font: { family: "'Inter'", size: 12 }, boxWidth: 15, usePointStyle: true, pointStyle: 'rectRounded' }
                },
                tooltip: {
                    backgroundColor: "rgba(10,11,20,0.9)",
                    borderColor: "rgba(99,102,241,0.25)",
                    borderWidth: 1,
                    titleColor: "#94a3b8",
                    bodyFont: { family: "'JetBrains Mono'", size: 12 },
                    callbacks: {
                        label: function(context) {
                            let label = context.dataset.label || '';
                            let val = context.parsed.y;
                            if (label.includes("Light")) {
                                val = val * 10; // Un-scale for tooltip
                            }
                            return label + ': ' + val.toFixed(1);
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { color: "rgba(255,255,255,0.04)" },
                    ticks: { color: "#475569", maxTicksLimit: 10, font: { family: "'JetBrains Mono'" } }
                },
                y: {
                    grid: { color: "rgba(255,255,255,0.04)" },
                    ticks: { color: "#475569", font: { family: "'JetBrains Mono'" } }
                }
            }
        }
    });
}

function updateStatsChart() {
    const limitSelect = document.getElementById("stats-history-limit");
    if (!limitSelect || !combinedChart) return;
    const limit = parseInt(limitSelect.value) || 50;

    apiFetch(`/api/history?limit=${limit}`).then(data => {
        if (!data || !data.success) return;
        
        combinedChart.data.labels = data.labels;
        combinedChart.data.datasets[0].data = data.datasets.temperature;
        combinedChart.data.datasets[1].data = data.datasets.humidity;
        combinedChart.data.datasets[2].data = data.datasets.light.map(v => v / 10); // Scale down
        
        combinedChart.update("none");
    });
}

function updateStatsPageGauges() {
    apiFetch("/api/stats").then(data => {
        if (!data || !data.success || !data.stats) return;
        const s = data.stats;

        // Helper to update gauge
        const updateGauge = (prefix, dataObj) => {
            document.getElementById(`${prefix}-stat-min`).textContent = dataObj.min;
            document.getElementById(`${prefix}-stat-avg`).textContent = dataObj.avg;
            document.getElementById(`${prefix}-stat-max`).textContent = dataObj.max;

            const min = parseFloat(dataObj.min);
            const max = parseFloat(dataObj.max);
            const avg = parseFloat(dataObj.avg);
            const bar = document.getElementById(`${prefix}-gauge`);
            
            if (bar && max > min) {
                const percent = ((avg - min) / (max - min)) * 100;
                bar.style.width = `${Math.max(5, Math.min(100, percent))}%`;
            }
        };

        if (s.temperature && s.temperature.min !== null) updateGauge("temp", s.temperature);
        if (s.humidity && s.humidity.min !== null) updateGauge("hum", s.humidity);
        if (s.light && s.light.min !== null) updateGauge("light", s.light);

        // Motion / Summary
        if (s.total_readings) {
            document.getElementById("total-readings").textContent = s.total_readings;
            document.getElementById("motion-events").textContent = s.motion_events;
            
            const pct = (s.motion_events / s.total_readings) * 100;
            document.getElementById("motion-pct").textContent = pct.toFixed(1) + "%";
        }
    });
}

function updateStatsPageAlerts() {
    apiFetch("/api/alerts?limit=100").then(data => {
        if (!data || !data.success) return;
        
        const badge = document.getElementById("alert-count-badge");
        if (badge) badge.textContent = `${data.alerts.length} alerts`;

        const tbody = document.getElementById("alerts-table-body");
        if (!tbody) return;

        if (data.alerts.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" class="table-loading">No alerts recorded yet.</td></tr>`;
            return;
        }

        tbody.innerHTML = data.alerts.map(a => {
            const time = a.timestamp || "—";
            const dirBadge = a.direction === "above" 
                ? `<span class="badge-above">above</span>` 
                : `<span class="badge-below">below</span>`;

            // Adding appropriate icon matching the logic in dashboard.js
            const icons = { temperature: "🌡️", humidity: "💧", light: "💡", motion: "🏃" };
            const msgWithIcon = `<span>${icons[a.sensor_type] || "⚠️"}</span> ${escHtml(a.message)}`;

            return `<tr>
                <td style="font-family: var(--font-mono)">${time}</td>
                <td>${a.sensor_type}</td>
                <td style="font-family: var(--font-mono); font-weight: 600">${a.value}</td>
                <td style="font-family: var(--font-mono)">${a.threshold}</td>
                <td>${dirBadge}</td>
                <td style="color: var(--color-text-primary)">${msgWithIcon}</td>
            </tr>`;
        }).join("");
    });
}
