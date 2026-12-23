
const API_URL = "http://localhost:8000/api";

function attackLabel(event) {
    if (event.attack_type) {
        return event.attack_type;
    }

    if (event.risk_level === "medium" && event.rule_score === 0) {
        return "bilinmeyen (ML)";
    }

    return "bilinmeyen";
}


// İstatistikleri yükle
async function loadStats() {
    const response = await fetch(`${API_URL}/stats`);

    if (!response.ok) {
        throw new Error("İstatistikler alınamadı.");
    }

    const data = await response.json();

    document.getElementById("totalDevices").textContent =
        data.total_devices;

    document.getElementById("totalEvents").textContent =
        data.total_events;

    document.getElementById("mediumRisk").textContent =
        data.risk_counts.medium;

    document.getElementById("highRisk").textContent =
        data.risk_counts.high;
}


// Cihazları yükle
async function loadDevices() {
    const response = await fetch(`${API_URL}/devices`);

    if (!response.ok) {
        throw new Error("Cihazlar alınamadı.");
    }

    const devices = await response.json();
    const table = document.getElementById("devicesTable");

    table.innerHTML = "";

    if (devices.length === 0) {
        table.innerHTML =
            '<tr><td colspan="4">Henüz cihaz bulunmuyor.</td></tr>';
        return;
    }

    devices.forEach(device => {
        const row = document.createElement("tr");

        [
            device.id,
            device.type,
            device.first_seen,
            device.last_seen
        ].forEach(value => {
            const cell = document.createElement("td");
            cell.textContent = value ?? "-";
            row.appendChild(cell);
        });

        table.appendChild(row);
    });
}


// Grafik açıklamasını seçilen risk filtresine göre güncelle
function updateAttackChartDescription() {
    const risk = document.getElementById("riskFilter").value;
    const description = document.getElementById("attackChartDescription");

    const descriptions = {
        "medium,high": "Listelenen son 100 orta ve yüksek riskli olayın saldırı türü dağılımı",
        "": "Listelenen son 100 olayın saldırı türü dağılımı",
        "low": "Listelenen son 100 düşük riskli olayın saldırı türü dağılımı",
        "medium": "Listelenen son 100 orta riskli olayın saldırı türü dağılımı",
        "high": "Listelenen son 100 yüksek riskli olayın saldırı türü dağılımı"
    };

    description.textContent =
        descriptions[risk] || "Listelenen olayların saldırı türü dağılımı";
}


// Saldırı dağılımı grafiğini oluştur
function renderAttackChart(events) {
    const chart = document.getElementById("attackChart");
    chart.innerHTML = "";

    if (events.length === 0) {
        chart.textContent = "Gösterilecek olay bulunmuyor.";
        return;
    }

    const attackCounts = {};

    events.forEach(event => {
        const attackType = attackLabel(event);

        attackCounts[attackType] =
            (attackCounts[attackType] || 0) + 1;
    });

    const maxCount = Math.max(...Object.values(attackCounts));

    Object.entries(attackCounts).forEach(([name, count]) => {
        const row = document.createElement("div");
        row.className = "attack-row";

        const attackName = document.createElement("span");
        attackName.className = "attack-name";
        attackName.textContent = name;

        const barBackground = document.createElement("div");
        barBackground.className = "bar-background";

        const barFill = document.createElement("div");
        barFill.className = "bar-fill";
        barFill.style.width = `${(count / maxCount) * 100}%`;

        const attackCount = document.createElement("span");
        attackCount.className = "attack-count";
        attackCount.textContent = count;

        barBackground.appendChild(barFill);

        row.appendChild(attackName);
        row.appendChild(barBackground);
        row.appendChild(attackCount);

        chart.appendChild(row);
    });
}


// Güvenlik olaylarını yükle ve filtrele
async function loadEvents() {
    const table = document.getElementById("eventsTable");
    const chart = document.getElementById("attackChart");

    try {
        const risk = document.getElementById("riskFilter").value;

        updateAttackChartDescription();

        const params = new URLSearchParams();

        // En fazla 100 olay iste
        params.append("limit", "100");

        if (risk) {
            params.append("risk", risk);
        }

        const response = await fetch(
            `${API_URL}/events?${params.toString()}`
        );

        if (!response.ok) {
            throw new Error("Olaylar alınamadı.");
        }

        const events = await response.json();

        table.innerHTML = "";

        renderAttackChart(events);

        if (events.length === 0) {
            table.innerHTML =
                '<tr><td colspan="7">Bu filtreye uygun olay bulunamadı.</td></tr>';
            return true;
        }

        events.forEach(event => {
            const row = document.createElement("tr");

            const values = [
                event.ts,
                event.device_id,
                event.risk_level === "low" ? "-" : attackLabel(event),
                event.rule_score,
                event.ml_score
            ];

            values.forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = value ?? "-";
                row.appendChild(cell);
            });

            const riskCell = document.createElement("td");
            const riskBadge = document.createElement("span");

            riskBadge.className = `risk ${event.risk_level}`;
            riskBadge.textContent = event.risk_level;

            riskCell.appendChild(riskBadge);
            row.appendChild(riskCell);

            const messageCell = document.createElement("td");
            messageCell.textContent = event.message ?? "-";
            row.appendChild(messageCell);

            table.appendChild(row);
        });

        return true;

    } catch (error) {
        console.error("Olaylar yüklenirken hata:", error);

        table.innerHTML =
            '<tr><td colspan="7">Olaylar yüklenemedi. API bağlantısını kontrol edin.</td></tr>';

        chart.textContent = "Grafik yüklenemedi.";

        return false;
    }
}


// Paneli yenile
async function refreshDashboard() {
    try {
        const results = await Promise.all([
            loadStats(),
            loadDevices(),
            loadEvents()
        ]);

        if (results[2] === false) {
            throw new Error("Olaylar yüklenemedi.");
        }

        document.getElementById("connectionStatus").textContent =
            "API bağlantısı aktif";

        document.querySelector(".status-dot").style.background =
            "#22c55e";

    } catch (error) {
        console.error("Panel güncelleme hatası:", error);

        document.getElementById("connectionStatus").textContent =
            "API bağlantısı başarısız";

        document.querySelector(".status-dot").style.background =
            "#ef4444";
    }
}


// Risk filtresi değiştiğinde olayları yenile
document.getElementById("riskFilter").addEventListener(
    "change",
    loadEvents
);


// Sayfa açıldığında paneli yükle
refreshDashboard();

// Her 5 saniyede bir yenile
setInterval(refreshDashboard, 5000);
