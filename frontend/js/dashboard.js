// Time-of-Use Smart Energy Meter - Frontend Logic

let chartPower = null;
let chartEnergy = null;
let isPolling = false;
let relayCommandPending = false;

// Initialize on page load
document.addEventListener("DOMContentLoaded", () => {
    initCharts();
    fetchLiveMeter();
    fetchHistory();
    fetchSimulation();

    // Polling schedules
    setInterval(fetchLiveMeter, 2000);   // Live data every 2s
    setInterval(fetchHistory, 10000);    // History records & chart trends every 10s
    setInterval(fetchSimulation, 2000); // Simulation updates every 2s
});

// ---------------- CHART INITIALIZATION ----------------
function initCharts() {
    const ctxP = document.getElementById("chart-power").getContext("2d");
    chartPower = new Chart(ctxP, {
        type: "line",
        data: {
            labels: [],
            datasets: [
                {
                    label: "Real Power (W)",
                    data: [],
                    borderColor: "#38bdf8",
                    backgroundColor: "rgba(56, 189, 248, 0.1)",
                    borderWidth: 2,
                    tension: 0.2,
                    yAxisID: "y"
                },
                {
                    label: "Voltage (V)",
                    data: [],
                    borderColor: "#f59e0b",
                    borderWidth: 1.5,
                    borderDash: [4, 4],
                    pointRadius: 0,
                    tension: 0.2,
                    yAxisID: "y1"
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            scales: {
                x: {
                    ticks: { color: "#64748b", maxTicksLimit: 8 },
                    grid: { color: "#1e293b" }
                },
                y: {
                    type: "linear",
                    display: true,
                    position: "left",
                    title: { display: true, text: "Power (W)", color: "#94a3b8" },
                    ticks: { color: "#94a3b8" },
                    grid: { color: "#1e293b" }
                },
                y1: {
                    type: "linear",
                    display: true,
                    position: "right",
                    title: { display: true, text: "Voltage (V)", color: "#64748b" },
                    ticks: { color: "#64748b" },
                    grid: { drawOnChartArea: false }
                }
            },
            plugins: {
                legend: { labels: { color: "#94a3b8" } }
            }
        }
    });

    const ctxE = document.getElementById("chart-energy").getContext("2d");
    chartEnergy = new Chart(ctxE, {
        type: "line",
        data: {
            labels: [],
            datasets: [
                {
                    label: "Cumulative Energy (kWh)",
                    data: [],
                    borderColor: "#10b981",
                    backgroundColor: "rgba(16, 185, 129, 0.1)",
                    borderWidth: 2,
                    fill: true,
                    tension: 0.1,
                    yAxisID: "y"
                },
                {
                    label: "Estimated Bill (₹)",
                    data: [],
                    borderColor: "#a855f7",
                    borderWidth: 1.5,
                    tension: 0.1,
                    yAxisID: "y1"
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            scales: {
                x: {
                    ticks: { color: "#64748b", maxTicksLimit: 8 },
                    grid: { color: "#1e293b" }
                },
                y: {
                    type: "linear",
                    display: true,
                    position: "left",
                    title: { display: true, text: "Energy (kWh)", color: "#94a3b8" },
                    ticks: { color: "#94a3b8" },
                    grid: { color: "#1e293b" }
                },
                y1: {
                    type: "linear",
                    display: true,
                    position: "right",
                    title: { display: true, text: "Bill (₹)", color: "#64748b" },
                    ticks: { color: "#64748b" },
                    grid: { drawOnChartArea: false }
                }
            },
            plugins: {
                legend: { labels: { color: "#94a3b8" } }
            }
        }
    });
}

// ---------------- LIVE METER POLLING ----------------
async function fetchLiveMeter() {
    if (isPolling) return;
    isPolling = true;

    try {
        const [resLive, resStatus] = await Promise.all([
            fetch("/api/meter/live"),
            fetch("/api/status")
        ]);

        const liveData = await resLive.json();
        const statusData = await resStatus.json();

        // Update Connection Status
        const connDot = document.querySelector(".status-dot");
        const connText = document.getElementById("conn-text");
        const portText = document.getElementById("port-text");

        if (statusData.esp32_connected) {
            connDot.className = "status-dot connected";
            connText.textContent = "ESP32: Connected";
        } else {
            connDot.className = "status-dot disconnected";
            connText.textContent = statusData.is_stale ? "ESP32: Stale Data" : "ESP32: Disconnected";
        }
        portText.textContent = `Port: ${statusData.port || "COM --"}`;

        // Update Meter Metrics
        const d = liveData.data;
        if (d) {
            document.getElementById("val-voltage").textContent = (d.v !== undefined ? d.v : d.voltage).toFixed(1);
            document.getElementById("val-current").textContent = (d.i !== undefined ? d.i : d.current).toFixed(2);
            document.getElementById("val-power").textContent = (d.p !== undefined ? d.p : d.power).toFixed(1);

            const eTot = d.e_tot !== undefined ? d.e_tot : d.energy_total;
            const eOff = d.e_off !== undefined ? d.e_off : d.energy_offpeak;
            const eNor = d.e_nor !== undefined ? d.e_nor : d.energy_normal;
            const ePk  = d.e_pk  !== undefined ? d.e_pk  : d.energy_peak;

            document.getElementById("val-energy").textContent = Number(eTot || 0).toFixed(4);
            document.getElementById("val-bill").textContent = Number(d.bill || 0).toFixed(2);

            // Tariff info & Period Code (OP = Off-Peak, NP = Normal, PP = Peak)
            const tPeriod = (d.tariff || d.tariff_period || "offpeak").toLowerCase();
            const tRate = d.rate || d.tariff_rate || 4.0;
            const tBadge = document.getElementById("tariff-badge");
            if (tBadge) {
                tBadge.textContent = `TARIFF: ${tPeriod.toUpperCase()}`;
                tBadge.className = `badge ${tPeriod}`;
            }
            const rateBadge = document.getElementById("rate-badge");
            if (rateBadge) {
                rateBadge.textContent = `RATE: ₹${tRate}/kWh`;
            }

            // Dedicated Tariff Period Badge (OP / NP / PP)
            let tCode = d.tariff_code;
            if (!tCode) {
                if (tPeriod.includes("peak") && !tPeriod.includes("off")) {
                    tCode = "PP";
                } else if (tPeriod.includes("normal")) {
                    tCode = "NP";
                } else {
                    tCode = "OP";
                }
            }
            let tDesc = "Off-Peak Period (₹4/kWh)";
            if (tCode === "PP") tDesc = "Peak Period (₹9/kWh)";
            else if (tCode === "NP") tDesc = "Normal Period (₹6/kWh)";

            const codeBadge = document.getElementById("val-tariff-code");
            if (codeBadge) {
                codeBadge.textContent = tCode;
                codeBadge.className = `tariff-code-badge ${tCode.toLowerCase()}`;
            }
            const descEl = document.getElementById("val-tariff-desc");
            if (descEl) {
                descEl.textContent = tDesc;
            }

            // Breakdown
            document.getElementById("val-energy-offpeak").textContent = Number(eOff || 0).toFixed(4);
            document.getElementById("val-cost-offpeak").textContent = (Number(eOff || 0) * 4.0).toFixed(2);

            document.getElementById("val-energy-normal").textContent = Number(eNor || 0).toFixed(4);
            document.getElementById("val-cost-normal").textContent = (Number(eNor || 0) * 6.0).toFixed(2);

            document.getElementById("val-energy-peak").textContent = Number(ePk || 0).toFixed(4);
            document.getElementById("val-cost-peak").textContent = (Number(ePk || 0) * 9.0).toFixed(2);

            // RTC Time
            const rtcTs = d.ts || d.rtc_timestamp;
            if (rtcTs && rtcTs.includes("T")) {
                const timePart = rtcTs.split("T")[1];
                document.getElementById("rtc-time-display").textContent = `RTC: ${timePart}`;
            }
        }
    } catch (err) {
        console.warn("Telemetry fetch error:", err);
    } finally {
        isPolling = false;
    }
}

// ---------------- HISTORICAL DATA & TABLE ----------------
async function fetchHistory() {
    try {
        let url = "/api/meter/history?limit=30";
        if (filterStartDate) url += `&start=${encodeURIComponent(filterStartDate)}`;
        if (filterEndDate) url += `&end=${encodeURIComponent(filterEndDate)}`;
        const res = await fetch(url);
        const data = await res.json();
        const records = data.records || [];

        // Update Records Table (latest first)
        const tbody = document.getElementById("table-records-body");
        if (records.length === 0) {
            tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No database records logged yet.</td></tr>`;
            return;
        }

        const reversedForTable = [...records].reverse();
        tbody.innerHTML = reversedForTable.slice(0, 10).map(r => {
            const timePart = r.pc_timestamp.split("T")[1]?.split(".")[0] || r.pc_timestamp;
            const pCode = (r.tariff_period === "peak") ? "PP" : (r.tariff_period === "normal" ? "NP" : "OP");
            return `
                <tr>
                    <td>${timePart}</td>
                    <td>${r.voltage.toFixed(1)} V</td>
                    <td>${r.current.toFixed(2)} A</td>
                    <td>${r.power.toFixed(1)} W</td>
                    <td>${r.energy_total.toFixed(4)}</td>
                    <td><span class="badge ${r.tariff_period}">${r.tariff_period}</span></td>
                    <td>₹${r.tariff_rate}</td>
                    <td>₹${r.bill.toFixed(2)}</td>
                    <td><span class="tariff-code-badge ${pCode.toLowerCase()}" style="font-size:0.85rem; padding: 2px 8px;">${pCode}</span></td>
                </tr>
            `;
        }).join("");

        // Update Chart Datasets
        if (chartPower && chartEnergy && records.length > 0) {
            const labels = records.map(r => r.pc_timestamp.split("T")[1]?.split(".")[0] || "");
            const powerData = records.map(r => r.power);
            const voltData = records.map(r => r.voltage);
            const energyData = records.map(r => r.energy_total);
            const billData = records.map(r => r.bill);

            chartPower.data.labels = labels;
            chartPower.data.datasets[0].data = powerData;
            chartPower.data.datasets[1].data = voltData;
            chartPower.update();

            chartEnergy.data.labels = labels;
            chartEnergy.data.datasets[0].data = energyData;
            chartEnergy.data.datasets[1].data = billData;
            chartEnergy.update();
        }
    } catch (err) {
        console.warn("History fetch error:", err);
    }
}

// ---------------- SIMULATION HANDLERS (ISOLATED) ----------------
async function fetchSimulation() {
    try {
        const res = await fetch("/api/simulation");
        const sim = await res.json();

        document.getElementById("sim-clock-display").textContent = sim.sim_time;
        document.getElementById("sim-tariff-display").textContent = sim.tariff_period.toUpperCase();
        document.getElementById("sim-rate-display").textContent = sim.tariff_rate;
        document.getElementById("sim-power-display").textContent = sim.load_power.toFixed(1);
        document.getElementById("sim-energy-display").textContent = sim.energy_total.toFixed(4);
        document.getElementById("sim-cost-display").textContent = sim.cost_total.toFixed(2);

        document.getElementById("sim-e-off").textContent = sim.energy_offpeak.toFixed(4);
        document.getElementById("sim-e-nor").textContent = sim.energy_normal.toFixed(4);
        document.getElementById("sim-e-pk").textContent = sim.energy_peak.toFixed(4);

        document.getElementById("sim-power-source-label").textContent = sim.use_live_power 
            ? "Source: Live Meter" 
            : "Source: Manual Load";
    } catch (err) {
        console.warn("Sim fetch error:", err);
    }
}

async function updateSimControls() {
    const enabled = document.getElementById("sim-enable-toggle").checked;
    const powerSource = document.querySelector('input[name="sim-power-source"]:checked').value;
    const useLive = (powerSource === "live");
    const manualWattsInput = document.getElementById("sim-manual-watts");
    manualWattsInput.style.display = useLive ? "none" : "block";

    document.getElementById("sim-state-text").textContent = enabled ? "Running" : "Disabled";

    await fetch("/api/simulation/control", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            enabled: enabled,
            use_live: useLive,
            watts: parseFloat(manualWattsInput.value) || 100.0
        })
    });
    fetchSimulation();
}

async function setSimTime() {
    const timeVal = document.getElementById("sim-time-input").value;
    if (!timeVal) return;
    const [h, m] = timeVal.split(":").map(Number);
    await fetch("/api/simulation/time", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hour: h, minute: m, second: 0 })
    });
    fetchSimulation();
}

function setSimTimePreset(hour, minute) {
    const formatted = `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
    document.getElementById("sim-time-input").value = formatted;
    setSimTime();
}

async function resetSimulation() {
    if (!confirm("Reset simulation energy and cost counters? (Real meter data will NOT be touched).")) return;
    await fetch("/api/simulation/reset", { method: "POST" });
    fetchSimulation();
}

// ================= HISTORICAL DATE FILTERING =================
let filterStartDate = null;
let filterEndDate = null;

function applyDateFilter() {
    const startVal = document.getElementById("filter-start-date").value;
    const endVal = document.getElementById("filter-end-date").value;
    filterStartDate = startVal ? startVal : null;
    filterEndDate = endVal ? endVal : null;
    fetchHistory();
}

function resetDateFilter() {
    document.getElementById("filter-start-date").value = "";
    document.getElementById("filter-end-date").value = "";
    filterStartDate = null;
    filterEndDate = null;
    fetchHistory();
}
