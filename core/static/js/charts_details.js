document.addEventListener('DOMContentLoaded', function() {
    const ctx = document.getElementById('assetChart');
    if (!ctx) return;

    // Pobieranie danych z JSON Islands
    function getData(id) {
        try { return JSON.parse(document.getElementById(id).textContent); }
        catch (e) { return []; }
    }

    const masterDates = getData('c-dates');
    const masterPrices = getData('c-prices');
    // Znaczniki kupna/sprzedaży: backend (services/portfolio.py) wysyła stare kolory, tu mapujemy je na tokeny
    const LEGACY_MARKERS = { '#00ff7f': Theme.color('--gain'), '#ff4d4d': Theme.color('--loss') };
    const masterColors = getData('c-colors').map(c => LEGACY_MARKERS[c] || c);
    const masterRadius = getData('c-radius');
    const firstTradeDate = getData('first-trade-date');
    const valATH = getData('val-ath');
    const valATL = getData('val-atl');

    let assetChart = null;
    let currentStartPrice = null;

    // Znajdź indeks pierwszej transakcji (gdzie radius > 0)
    let firstTradeIndex = masterRadius.findIndex(r => r > 0);
    if (firstTradeIndex === -1) firstTradeIndex = 0;

    // Plugin do rysowania linii ATH/ATL
    const horizontalLinesPlugin = {
        id: 'horizontalLines',
        afterDraw: (chart) => {
            const ctx = chart.ctx;
            const yScale = chart.scales.y;
            const chartArea = chart.chartArea;

            ctx.save();
            ctx.lineWidth = 1;
            ctx.font = '10px sans-serif';

            function drawLine(value, color, text, isDashed = true) {
                const y = yScale.getPixelForValue(value);
                if(y < chartArea.top || y > chartArea.bottom) return;

                ctx.beginPath();
                ctx.strokeStyle = color;
                if(isDashed) ctx.setLineDash([5, 5]);
                else ctx.setLineDash([2, 4]);

                ctx.moveTo(chartArea.left, y);
                ctx.lineTo(chartArea.right, y);
                ctx.stroke();

                ctx.fillStyle = color;
                ctx.fillText(text + ' (' + value.toFixed(2) + ')', chartArea.right - 80, y - 5);
            }

            if (valATH) drawLine(valATH, Theme.color('--gain'), 'ATH');
            if (valATL) drawLine(valATL, Theme.color('--loss'), 'ATL');
            if (currentStartPrice !== null) drawLine(currentStartPrice, Theme.color('--muted'), 'Ref', false);

            ctx.restore();
        }
    };

    function getStartIndexForRange(range) {
        const totalPoints = masterDates.length;

        if (range === 'SINCE_BUY') {
            // Jeśli mamy datę pierwszej transakcji, szukamy jej indeksu
            if (firstTradeDate) {
                const idx = masterDates.indexOf(firstTradeDate);
                // Cofamy się o 3 dni dla kontekstu, ale nie mniej niż 0
                return (idx !== -1) ? Math.max(0, idx - 3) : 0;
            }
            return 0; // Fallback
        }

        // Logika YTD
        if (range === 'YTD') {
            const currentYear = new Date().getFullYear();
            const ytdDateStr = currentYear + '-01-01';
            const idx = masterDates.findIndex(d => d >= ytdDateStr);
            return (idx !== -1) ? idx : 0;
        }

        let sliceCount = totalPoints;
        if (range === '1M') sliceCount = 21;
        else if (range === '3M') sliceCount = 63;
        else if (range === '1Y') sliceCount = 252;

        if (sliceCount > totalPoints) sliceCount = totalPoints;
        return totalPoints - sliceCount;
    }

    function updateDynamicTile(range, startIndex) {
        const lbl = document.getElementById('dynamic-label');
        const val = document.getElementById('dynamic-value');
        const sub = document.getElementById('dynamic-sub');

        let displayRange = range.replace('_', ' ');
        if (range === 'SINCE_BUY' && masterRadius.every(r => r === 0)) {
            displayRange = 'SINCE ADDED';
        }

        if (lbl) lbl.innerText = displayRange + " Change %";

        // Update main return percentage
        if (masterPrices.length > 0) {
            const currentSlice = masterPrices.slice(startIndex);
            const startPrice = currentSlice[0];
            const endPrice = currentSlice[currentSlice.length - 1];

            if (val && sub) {
                if (startPrice && startPrice > 0) {
                    const diff = endPrice - startPrice;
                    const pct = (diff / startPrice) * 100;
                    const sign = pct >= 0 ? '+' : '';
                    const colorClass = pct >= 0 ? 'text-success' : 'text-danger';

                    val.className = `fw-bold mb-0 ${colorClass}`;
                    val.innerText = `${sign}${pct.toFixed(2)}%`;
                    sub.innerText = `Price: ${startPrice.toFixed(2)} -> ${endPrice.toFixed(2)}`;
                } else {
                    val.innerText = "N/A";
                }
            }

            // Update dynamic High/Low if they exist in the DOM (only on watchlist items)
            const highVal = document.getElementById('dynamic-high-value');
            const lowVal = document.getElementById('dynamic-low-value');
            
            if (highVal && lowVal && currentSlice.length > 0) {
                let maxPrice = -Infinity;
                let minPrice = Infinity;
                for (let i = 0; i < currentSlice.length; i++) {
                    const p = currentSlice[i];
                    if (p > maxPrice) maxPrice = p;
                    if (p < minPrice) minPrice = p;
                }
                
                highVal.innerHTML = `${maxPrice.toFixed(2)} <small class="fs-6 text-muted">PLN</small>`;
                lowVal.innerHTML = `${minPrice.toFixed(2)} <small class="fs-6 text-muted">PLN</small>`;
                
                const highLbl = document.getElementById('dynamic-high-label');
                const lowLbl = document.getElementById('dynamic-low-label');
                if (highLbl) highLbl.innerText = displayRange + " High";
                if (lowLbl) lowLbl.innerText = displayRange + " Low";
            }
        }
    }

    function initChart() {
        // Gradient liczony do obszaru wykresu (jak na dashboardzie), nie na sztywno 450 px
        const gradient = context => {
            const area = context.chart.chartArea;
            if (!area) return 'transparent';
            const g = context.chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
            g.addColorStop(0, Theme.rgba('--gain-rgb', 0.25));
            g.addColorStop(1, Theme.rgba('--gain-rgb', 0));
            return g;
        };

        const initialRange = 'SINCE_BUY';
        const chartStartIndex = getStartIndexForRange(initialRange);

        currentStartPrice = masterPrices[chartStartIndex];

        // Dla kafelka Period Change, jeśli SINCE_BUY to bierzemy od pierwszej transakcji
        let mathStartIndex = chartStartIndex;
        if (initialRange === 'SINCE_BUY') mathStartIndex = firstTradeIndex;

        updateDynamicTile(initialRange, mathStartIndex);

        assetChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: masterDates.slice(chartStartIndex),
                datasets: [{
                    label: 'Price (PLN)',
                    data: masterPrices.slice(chartStartIndex),
                    borderColor: Theme.color('--gain'),
                    backgroundColor: gradient,
                    borderWidth: 2,
                    pointBackgroundColor: masterColors.slice(chartStartIndex),
                    pointBorderColor: Theme.color('--text'),
                    pointRadius: masterRadius.slice(chartStartIndex),
                    pointHoverRadius: 8,
                    fill: true,
                    tension: 0.2
                }]
            },
            plugins: [horizontalLinesPlugin],
            options: {
                responsive: true, maintainAspectRatio: false, animation: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        displayColors: false,
                        callbacks: { label: c => `${c.dataset.label}: ${Theme.money(c.parsed.y)}` }
                    }
                },
                scales: {
                    x: { grid: { display: false }, border: { display: false },
                         ticks: { color: Theme.color('--muted'), font: { size: 11 }, maxRotation: 0, autoSkip: true, maxTicksLimit: window.innerWidth < 768 ? 4 : 8 } },
                    y: { position: 'right', grid: { color: Theme.color('--line'), drawTicks: false }, border: { display: false },
                         ticks: { color: Theme.color('--muted'), font: { family: Theme.color('--font-num'), size: 11 }, padding: 8, maxTicksLimit: 6 } }
                }
            }
        });
    }

    window.updateChartRange = function(range) {
        if (!assetChart) return;

        document.querySelectorAll('#asset-range [data-range]').forEach(btn => {
            const active = btn.dataset.range === range;
            btn.classList.toggle('is-active', active);
            btn.setAttribute('aria-pressed', String(active));
        });

        const chartStartIndex = getStartIndexForRange(range);

        assetChart.data.labels = masterDates.slice(chartStartIndex);
        assetChart.data.datasets[0].data = masterPrices.slice(chartStartIndex);
        assetChart.data.datasets[0].pointBackgroundColor = masterColors.slice(chartStartIndex);
        assetChart.data.datasets[0].pointRadius = masterRadius.slice(chartStartIndex);

        currentStartPrice = masterPrices[chartStartIndex];
        assetChart.update();

        let mathStartIndex = chartStartIndex;
        if (range === 'SINCE_BUY' || range === 'MAX') {
            mathStartIndex = firstTradeIndex;
        }
        updateDynamicTile(range, mathStartIndex);
    };

    initChart();
});