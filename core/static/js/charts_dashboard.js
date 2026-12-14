document.addEventListener('DOMContentLoaded', function() {
    const ChartDefaults = {
        font: {
            legendMain: 15,
            legendSmall: 11,
            labels: 12
        },
        colors: {
            text: Theme.color('--text-2'),
            grid: Theme.color('--line')
        },
        layout: {
            padding: 25,
            boxMain: 20,
            boxSmall: 10
        },
        tooltip: {
            backgroundColor: Theme.color('--surface-2'),
            titleColor: Theme.color('--gain'),
            bodyColor: Theme.color('--text'),
            borderColor: Theme.rgba('--gain-rgb', 0.2),
            borderWidth: 1,
            padding: 12,
            cornerRadius: 8,
            titleFont: { size: 14, weight: 'bold' },
            bodyFont: { size: 13 },
            displayColors: true,
            boxPadding: 6
        },
        animation: {
            duration: 2000,
            easing: 'easeOutQuart'
        }
    };

    const NEON_GREEN = Theme.color('--gain');
    const SOFT_RED = Theme.color('--loss');
    // Waluta aktywnego portfela (includes/value_chart.html)
    const CURRENCY = (document.getElementById('timelineChart') || {dataset: {}}).dataset.currency || 'PLN';

    // Dymek wykresu jako element strony (css/pages/dashboard.css .chart-tip). Dymek Chart.js
    // rysuje się w kanwie, a kanwa alokacji ma 220 px, więc dłuższe nazwy były ucinane.
    let chartTip = null;
    function hideChartTip() { if (chartTip) chartTip.classList.remove('is-visible'); }
    window.addEventListener('scroll', hideChartTip, { passive: true });
    function showChartTip(chart, tooltip, fill) {
        if (!chartTip) {
            chartTip = document.createElement('div');
            chartTip.className = 'chart-tip';
            chartTip.setAttribute('role', 'tooltip');
            document.body.appendChild(chartTip);
        }
        if (!tooltip.opacity || !tooltip.dataPoints || !tooltip.dataPoints.length) { hideChartTip(); return; }
        chartTip.replaceChildren();
        fill(chartTip, tooltip.dataPoints[0].dataIndex);
        chartTip.classList.add('is-visible');
        const box = chart.canvas.getBoundingClientRect();
        const x = box.left + tooltip.caretX, y = box.top + tooltip.caretY, gap = 14, edge = 8;
        const w = chartTip.offsetWidth, h = chartTip.offsetHeight;
        let left = x + gap, top = y + gap;
        if (left + w > window.innerWidth - edge) left = Math.max(edge, x - w - gap);
        if (top + h > window.innerHeight - edge) top = Math.max(edge, y - h - gap);
        chartTip.style.left = left + 'px';   // położenie liczone w JS (geometria, nie styl)
        chartTip.style.top = top + 'px';
    }
    function tipLine(parent, className, text) {
        const el = document.createElement('div');
        el.className = className;
        el.textContent = text;
        parent.appendChild(el);
        return el;
    }

    // Fetch API URL (with current query string for range selection)
    const apiUrl = '/dashboard/api/data/' + window.location.search;

    fetch(apiUrl)
        .then(response => response.json())
        .then(data => {
            // 1. Karta wartości i kafelki (includes/summary_tiles.html).
            //    Kolor zmiany przez classList (is-up / is-down / is-flat), żeby nie kasować klas układu.
            const toNum = v => {
                const n = parseFloat(String(v ?? '').replace(/\s/g, ''));
                return isNaN(n) ? 0 : n;
            };
            const toneOf = v => (Math.round(v * 100) === 0 ? 'is-flat' : (v > 0 ? 'is-up' : 'is-down'));
            const setTone = (id, v) => {
                const el = document.getElementById(id);
                if (!el) return;
                el.classList.remove('is-up', 'is-down', 'is-flat');
                el.classList.add(toneOf(v));
            };
            const group = s => s.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
            // Kwota ze znakiem: "+1 032.10"; withFrac = grosze w <span class="money-frac">
            const formatMoney = (n, { signed = false, withFrac = false, decimals = 2 } = {}) => {
                const [i, f] = Math.abs(n).toFixed(decimals).split('.');
                const sign = n < 0 && Math.round(Math.abs(n) * 100) > 0 ? '-' : (signed && Math.round(n * 100) > 0 ? '+' : '');
                const frac = f === undefined ? '' : (withFrac ? `<span class="money-frac">.${f}</span>` : `.${f}`);
                return sign + group(i) + frac;
            };
            const show = (id, val, fmtOpts = {}) => {
                const el = document.getElementById(id);
                if (!el) return;
                const formattingFn = n => formatMoney(n, fmtOpts);
                if (typeof countUp !== 'undefined') {
                    const cu = new countUp.CountUp(el, val, { duration: 1.5, decimalPlaces: fmtOpts.decimals ?? 2, formattingFn });
                    if (!cu.error) { cu.start(); return; }
                }
                el.innerHTML = formattingFn(val);
            };

            const valTotal = toNum(data.tile_value_raw);
            const valDayPln = toNum(data.tile_day_pln_raw);
            const valDayPct = toNum(data.tile_day_pct_raw);
            const valProfit = toNum(data.tile_total_profit_raw);
            const valReturn = toNum(data.tile_return_pct_raw);
            const valTwr = toNum(data.tile_twr);
            const valMwr = toNum(data.tile_mwr);
            const valUnrealized = toNum(data.tile_current_profit_raw);
            const valRealized = toNum(data.tile_realized_raw);
            const valDividends = toNum(data.tile_dividends_raw);

            show('cu-total-value', valTotal, { withFrac: true });

            setTone('val-day', valDayPln);
            const dayArrow = document.getElementById('day-arrow');
            if (dayArrow) dayArrow.textContent = { 'is-up': '▲', 'is-down': '▼', 'is-flat': '' }[toneOf(valDayPln)];
            show('cu-day-pln', valDayPln, { signed: true });
            show('cu-day-pct', valDayPct, { signed: true });

            setTone('period-profit', valProfit);
            setTone('period-return', valReturn);
            show('cu-total-profit', valProfit, { signed: true });
            show('cu-return-pct', valReturn, { signed: true });

            setTone('val-twr', valTwr);
            setTone('val-mwr', valMwr);
            show('cu-twr', valTwr, { signed: true });
            show('cu-mwr', valMwr, { signed: true });

            const athEl = document.getElementById('val-ath');
            if (athEl) athEl.textContent = data.tile_ath_str ? String(data.tile_ath_str).split('.')[0] : '–';

            setTone('val-unrealized', valUnrealized);
            setTone('val-realized', valRealized);
            show('cu-unrealized', valUnrealized, { signed: true });
            show('cu-realized', valRealized, { signed: true });
            show('cu-dividends', valDividends, { signed: true });

            show('cu-gainers', toNum(data.tile_gainers), { decimals: 0 });
            show('cu-losers', toNum(data.tile_losers), { decimals: 0 });

            // Initialize Last Market Date in local timezone
            const marketDateEl = document.getElementById('last-market-date-val');
            if (marketDateEl) {
                if (data.last_market_date) {
                    const dateObj = new Date(data.last_market_date);
                    if (!isNaN(dateObj)) {
                        const formattedDate = dateObj.toLocaleDateString('pl-PL') + ' ' + dateObj.toLocaleTimeString('pl-PL', { hour: '2-digit', minute: '2-digit' });
                        marketDateEl.textContent = formattedDate;
                        
                        const spinner = document.getElementById('market-date-spinner');
                        if (spinner) {
                            const year = dateObj.getFullYear();
                            if (year >= 2025) {
                                spinner.className = 'spinner-grow text-success me-2';
                            } else {
                                spinner.className = 'spinner-grow text-info me-2';
                            }
                        }
                    } else {
                        marketDateEl.textContent = 'N/A';
                    }
                } else {
                    marketDateEl.textContent = 'N/A';
                }
            }

            // 2. Kafelek „Today's movers” (js/movers.js)
            if (window.Movers) Movers.render(data.tile_gainers_list, data.tile_losers_list);

            // 2b. Mapa cieplna pozycji (js/heatmap.js, includes/heatmap.html)
            if (window.Heatmap) Heatmap.render(data.holdings_map);

            // 3. Render Transactions Table
            const tbody = document.getElementById('tx-tbody');
            if (tbody) {
                tbody.innerHTML = '';
                if (data.last_transactions && data.last_transactions.length > 0) {
                    data.last_transactions.forEach(t => {
                        const tr = document.createElement('tr');
                        tr.setAttribute('data-type', t.type);
                        
                        // Odznaki (css/components.css .tx-badge): kupno niebieskie, dywidenda bursztynowa,
                        // reszta neutralnie. Kwota to przepływ gotówki (kupno = minus), a nie zysk/strata:
                        // bez zieleni i czerwieni, dywidendy bursztynem.
                        const BADGES = {
                            DEPOSIT: ['', 'DEP'], WITHDRAWAL: ['', 'WITH'], BUY: ['tx-badge--buy', 'BUY'],
                            SELL: ['', 'SELL'], CLOSE: ['', 'CLOSE'], DIVIDEND: ['tx-badge--div', 'DIV'], TAX: ['', 'TAX']
                        };
                        const [badgeMod, badgeText] = BADGES[t.type] || ['', t.type];
                        const badgeClass = badgeMod ? `tx-badge ${badgeMod}` : 'tx-badge';

                        const formattedDate = new Date(t.date).toISOString().replace('T', ' ').substring(0, 16);
                        const amountClass = t.type === 'DIVIDEND' ? 'text-dividend' : 'text-white';
                        
                        // Built with textContent (not innerHTML): asset names come from user input / imports.
                        const addCell = (className, text) => {
                            const td = document.createElement('td');
                            td.className = className;
                            td.textContent = text;
                            tr.appendChild(td);
                            return td;
                        };
                        addCell('ps-4 text-muted num', formattedDate);
                        const badgeCell = addCell('', '');
                        const badge = document.createElement('span');
                        badge.className = badgeClass;
                        badge.textContent = badgeText;
                        badgeCell.appendChild(badge);
                        addCell('text-white small', t.asset_display_name);
                        addCell(`text-end pe-4 fw-bold num ${amountClass}`, formatMoney(t.amount, { signed: true }));
                        tbody.appendChild(tr);
                    });
                } else {
                    tbody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-5">No transactions.</td></tr>`;
                }
            }

            // 4. Render Performance Card
            const perfCardBody = document.getElementById('perf-card-body');
            if (perfCardBody) {
                if (data.perf_total_closed > 0) {
                    document.getElementById('perf-content').classList.replace('d-none', 'd-flex');
                    document.getElementById('perf-empty').classList.add('d-none');
                    
                    document.getElementById('perf-win-rate').textContent = data.perf_win_rate;
                    
                    const realizedRaw = toNum(data.perf_total_realized_raw);
                    setTone('perf-total-realized', realizedRaw);
                    document.getElementById('perf-total-realized').textContent = formatMoney(realizedRaw, { signed: true });

                    document.getElementById('perf-wins').textContent = data.perf_win_count;
                    document.getElementById('perf-losses').textContent = data.perf_loss_count;

                    // Najlepsza / najgorsza transakcja: kolor i znak wg wyniku, nie wg pozycji na liście
                    // (najgorsza też bywa na plusie).
                    [['best', data.perf_best_trade], ['worst', data.perf_worst_trade]].forEach(([key, trade]) => {
                        const row = document.getElementById(`perf-${key}-row`);
                        if (!trade) { row.classList.add('d-none'); return; }
                        row.classList.remove('d-none');
                        const gain = toNum(trade.gain_fmt);
                        const pct = toNum(trade.pct_fmt);
                        document.getElementById(`perf-${key}-symbol`).textContent = trade.symbol;
                        setTone(`perf-${key}-gain`, gain);
                        document.getElementById(`perf-${key}-gain`).textContent =
                            `${formatMoney(gain, { signed: true })} (${formatMoney(pct, { signed: true })}%)`;
                    });

                    // Win Rate Chart
                    const ctxWin = document.getElementById('winRateChart');
                    if (ctxWin) {
                        new Chart(ctxWin, {
                            type: 'doughnut',
                            data: {
                                labels: ['Wins', 'Losses'],
                                datasets: [{
                                    data: [data.perf_win_count, data.perf_loss_count],
                                    backgroundColor: [NEON_GREEN, SOFT_RED],
                                    borderColor: Theme.color('--surface'), borderWidth: 2,
                                    hoverOffset: 5
                                }]
                            },
                            options: {
                                maintainAspectRatio: false,
                                cutout: '80%',
                                animation: ChartDefaults.animation,
                                plugins: {
                                    legend: { display: false },
                                    tooltip: ChartDefaults.tooltip
                                }
                            }
                        });
                    }
                } else {
                    document.getElementById('perf-content').classList.add('d-none');
                    document.getElementById('perf-empty').classList.replace('d-none', 'd-block');
                }
            }

            // 5. Alokacja (krok 8). Paleta kategorii z tokenów --cat-1..4, sprawdzona walidatorem
            //    (dataviz): bez zieleni/czerwieni/bursztynu zostają 4 rozróżnialne odcienie, więc
            //    4 największe pozycje w kolorze, reszta w „Other” (szary), z listą w tooltipie.
            const ctxAlloc = document.getElementById('allocationChart');
            if (ctxAlloc) {
                const allocData = {
                    asset: { labels: data.chart_labels || [], values: data.chart_allocation || [] },
                    sector: { labels: data.chart_sector_labels || [], values: data.chart_sector_values || [] },
                    type: { labels: data.chart_type_labels || [], values: data.chart_type_values || [] }
                };
                const CAT = Theme.categorical();
                const OTHER = Theme.color('--cat-other');
                const allocLegend = document.getElementById('alloc-legend');
                let allocChartInstance = null;

                function groupAlloc(d) {
                    const items = d.labels
                        .map((label, i) => ({ label, value: Number(d.values[i]) || 0 }))
                        .filter(it => it.value > 0)
                        .sort((a, b) => b.value - a.value);
                    const total = items.reduce((a, it) => a + it.value, 0);
                    const head = items.length > CAT.length + 1 ? items.slice(0, CAT.length) : items.slice(0, CAT.length + 1);
                    const rest = items.slice(head.length);
                    const slices = head.map((it, i) => ({ ...it, color: CAT[i] || OTHER, members: [] }));
                    if (rest.length) {
                        slices.push({
                            label: `Other (${rest.length})`,
                            value: rest.reduce((a, it) => a + it.value, 0),
                            color: OTHER,
                            members: rest
                        });
                    }
                    return { slices, total };
                }

                function renderAllocLegend(slices, total) {
                    if (!allocLegend) return;
                    allocLegend.innerHTML = '';
                    slices.forEach(s => {
                        const li = document.createElement('li');
                        li.className = 'alloc-legend__item';
                        const sw = document.createElement('span');
                        sw.className = 'alloc-legend__swatch';
                        sw.style.backgroundColor = s.color;   // kolor serii z tokenu (dane, nie styl szablonu)
                        const name = document.createElement('span');
                        name.className = 'alloc-legend__name';
                        name.textContent = s.label;
                        const pct = document.createElement('span');
                        pct.className = 'alloc-legend__pct num';
                        pct.textContent = (total > 0 ? (s.value / total) * 100 : 0).toFixed(1) + '%';
                        li.append(sw, name, pct);
                        allocLegend.appendChild(li);
                    });
                }

                function renderAllocChart(mode) {
                    if (allocChartInstance) allocChartInstance.destroy();
                    const d = allocData[mode];
                    if (!d || !d.values.length) return;
                    const { slices, total } = groupAlloc(d);
                    renderAllocLegend(slices, total);

                    allocChartInstance = new Chart(ctxAlloc, {
                        type: 'doughnut',
                        data: {
                            labels: slices.map(s => s.label),
                            datasets: [{
                                data: slices.map(s => s.value),
                                backgroundColor: slices.map(s => s.color),
                                borderColor: Theme.color('--surface'),   // 2 px odstępu między wycinkami
                                borderWidth: 2,
                                hoverOffset: 6
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            cutout: '68%',
                            plugins: {
                                legend: { display: false },
                                tooltip: {
                                    enabled: false,
                                    external: ({ chart, tooltip }) => showChartTip(chart, tooltip, (tip, i) => {
                                        const s = slices[i];
                                        const share = v => (total > 0 ? (v / total) * 100 : 0).toFixed(1) + '%';
                                        tipLine(tip, 'chart-tip__title', s.label);
                                        const row = tipLine(tip, 'chart-tip__row num', `${Theme.money(s.value)} ${CURRENCY} · ${share(s.value)}`);
                                        const sw = document.createElement('span');
                                        sw.className = 'chart-tip__swatch';
                                        sw.style.backgroundColor = s.color;   // kolor serii (dane)
                                        row.prepend(sw);
                                        s.members.forEach(m => tipLine(tip, 'chart-tip__member', `${m.label}: ${share(m.value)}`));
                                    })
                                }
                            }
                        }
                    });
                }

                const allocGroup = document.getElementById('alloc-btn-group');
                if (allocGroup) {
                    allocGroup.querySelectorAll('[data-mode]').forEach(btn => {
                        btn.addEventListener('click', function() {
                            allocGroup.querySelectorAll('[data-mode]').forEach(b => {
                                b.classList.toggle('is-active', b === this);
                                b.setAttribute('aria-pressed', String(b === this));
                            });
                            renderAllocChart(this.getAttribute('data-mode'));
                        });
                    });
                }

                renderAllocChart('asset');
            }

            // 6. Zysk wg aktywów: zielony = zysk, czerwony = strata, podpisy pod słupkami
            const ctxProfit = document.getElementById('profitChart');
            if (ctxProfit && data.chart_profit_labels && data.chart_profit_labels.length > 0) {
                new Chart(ctxProfit, {
                    type: 'bar',
                    data: {
                        labels: data.chart_profit_labels,
                        datasets: [{
                            label: 'Profit',
                            data: data.chart_profit_values,
                            backgroundColor: data.chart_profit_values.map(v => (v >= 0 ? NEON_GREEN : SOFT_RED)),
                            borderRadius: 4,
                            maxBarThickness: 36
                        }]
                    },
                    options: {
                        maintainAspectRatio: false,
                        scales: {
                            x: {
                                grid: { display: false },
                                border: { display: false },
                                ticks: { color: Theme.color('--muted'), font: { size: 11 }, autoSkip: false, maxRotation: 45,
                                         callback(value) { return String(this.getLabelForValue(value)).replace(/\.(PL|DE|US|UK)$/, ''); } }
                            },
                            y: {
                                position: 'right',
                                grid: { color: Theme.color('--line'), drawTicks: false },
                                border: { display: false },
                                ticks: { color: Theme.color('--muted'), font: { family: Theme.color('--font-num'), size: 11 }, padding: 8,
                                         callback: v => Theme.money(v, 0) }
                            }
                        },
                        plugins: {
                            legend: { display: false },
                            tooltip: { callbacks: { label: ctx => ` ${ctx.parsed.y > 0 ? '+' : ''}${Theme.money(ctx.parsed.y)} ${CURRENCY}` } }
                        }
                    }
                });
            }

            // 7. Wykres wartości (osobna karta, includes/value_chart.html). Styl: krok 5 z planu.
            const ctxTimeline = document.getElementById('timelineChart');
            if (ctxTimeline && data.timeline_dates && data.timeline_dates.length > 0) {
                let mainChartInstance = null;
                const currency = ctxTimeline.dataset.currency || 'PLN';
                const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
                const legendEl = document.getElementById('chart-legend');

                // Serie: klucz = klasa próbki w legendzie (pages/dashboard.css), kolor = token
                const SERIES = {
                    value: [
                        { key: 'portfolio', label: 'Portfolio value', data: data.timeline_total_value, main: true },
                        { key: 'invested', label: 'Invested capital', data: data.timeline_invested, color: '--chart-invested', dash: [5, 6] }
                    ],
                    percent: [
                        { key: 'portfolio', label: 'Portfolio', data: data.timeline_pct_user, main: true },
                        { key: 'sp500', label: 'S&P 500 (SPY)', data: data.timeline_pct_sp500, color: '--chart-sp500', dash: [5, 5] },
                        { key: 'acwi', label: 'Global (ACWI)', data: data.timeline_pct_acwi, color: '--chart-acwi', dash: [5, 5] },
                        { key: 'inflation', label: 'Inflation', data: data.timeline_pct_inflation, color: '--chart-inflation', dash: [2, 4] }
                    ]
                };
                // Dni wpłat: kropki na linii portfela (tylko w trybie kwot)
                const depositRadius = (data.timeline_deposit_points || []).map(v => (v ? 3.5 : 0));
                const hasDeposits = depositRadius.some(Boolean);

                const formatDate = iso => {
                    const d = new Date(iso + 'T00:00:00');
                    return isNaN(d) ? iso : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
                };
                const formatTick = iso => {
                    const d = new Date(iso + 'T00:00:00');
                    return isNaN(d) ? iso : d.toLocaleDateString('en-GB', { month: 'short', year: '2-digit' });
                };

                // Pionowa linia pod kursorem (jak na makiecie)
                const crosshair = {
                    id: 'crosshair',
                    afterDatasetsDraw(chart) {
                        const active = chart.tooltip && chart.tooltip.getActiveElements();
                        if (!active || !active.length) return;
                        const x = active[0].element.x;
                        const { top, bottom } = chart.chartArea;
                        const c = chart.ctx;
                        c.save();
                        c.strokeStyle = Theme.color('--line-strong');
                        c.lineWidth = 1;
                        c.beginPath();
                        c.moveTo(x, top);
                        c.lineTo(x, bottom);
                        c.stroke();
                        c.restore();
                    }
                };

                const gainGradient = context => {
                    const { chart } = context;
                    const area = chart.chartArea;
                    if (!area) return 'transparent';
                    const g = chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
                    g.addColorStop(0, Theme.rgba('--gain-rgb', 0.3));
                    g.addColorStop(1, Theme.rgba('--gain-rgb', 0));
                    return g;
                };

                function buildDatasets(mode) {
                    return SERIES[mode].map(s => {
                        const common = {
                            label: s.label,
                            data: s.data || [],
                            pointRadius: 0,
                            pointHoverRadius: 5,
                            pointHoverBorderWidth: 2.5,
                            pointHoverBackgroundColor: Theme.color('--bg'),
                            tension: 0.25
                        };
                        if (s.main) {
                            return {
                                ...common,
                                borderColor: Theme.color('--gain'),
                                pointHoverBorderColor: Theme.color('--gain'),
                                backgroundColor: gainGradient,
                                borderWidth: 2.5,
                                fill: true,
                                pointRadius: mode === 'value' ? depositRadius : 0,
                                pointBackgroundColor: Theme.color('--surface'),
                                pointBorderColor: Theme.color('--gain'),
                                pointBorderWidth: 2
                            };
                        }
                        return {
                            ...common,
                            borderColor: Theme.color(s.color),
                            pointHoverBorderColor: Theme.color(s.color),
                            borderWidth: 2,
                            borderDash: s.dash,
                            fill: false
                        };
                    });
                }

                function renderLegend(mode) {
                    if (!legendEl) return;
                    legendEl.innerHTML = '';
                    SERIES[mode].forEach((s, i) => {
                        const btn = document.createElement('button');
                        btn.type = 'button';
                        btn.className = 'chart-legend__item';
                        btn.setAttribute('aria-pressed', 'true');
                        btn.innerHTML = `<span class="chart-legend__swatch chart-legend__swatch--${s.key}" aria-hidden="true"></span><span class="chart-legend__label"></span>`;
                        btn.querySelector('.chart-legend__label').textContent = s.label;
                        btn.addEventListener('click', () => {
                            const visible = !mainChartInstance.isDatasetVisible(i);
                            mainChartInstance.setDatasetVisibility(i, visible);
                            mainChartInstance.update();
                            btn.setAttribute('aria-pressed', String(visible));
                        });
                        legendEl.appendChild(btn);
                    });
                    if (mode === 'value' && hasDeposits) {
                        const item = document.createElement('span');
                        item.className = 'chart-legend__item';
                        item.innerHTML = '<span class="chart-legend__dot" aria-hidden="true"></span>Deposit';
                        legendEl.appendChild(item);
                    }
                }

                function renderMainChart(mode) {
                    if (mainChartInstance) mainChartInstance.destroy();
                    const unit = mode === 'value' ? ' ' + currency : '%';
                    const fmtValue = v => formatMoney(v, { signed: mode === 'percent' }) + unit;

                    mainChartInstance = new Chart(ctxTimeline, {
                        type: 'line',
                        data: { labels: data.timeline_dates, datasets: buildDatasets(mode) },
                        plugins: [crosshair],
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            interaction: { mode: 'index', intersect: false },
                            animation: reduceMotion ? false : { duration: 900, easing: 'easeOutQuart' },
                            layout: { padding: { top: 6 } },
                            scales: {
                                x: {
                                    grid: { display: false },
                                    border: { display: false },
                                    ticks: {
                                        color: Theme.color('--muted'),
                                        font: { size: 11 },
                                        maxRotation: 0,
                                        autoSkip: true,
                                        maxTicksLimit: window.innerWidth < 768 ? 4 : 6,
                                        callback(value) { return formatTick(this.getLabelForValue(value)); }
                                    }
                                },
                                y: {
                                    position: 'right',
                                    grid: { color: Theme.color('--line'), drawTicks: false },
                                    border: { display: false },
                                    ticks: {
                                        color: Theme.color('--muted'),
                                        font: { family: Theme.color('--font-num'), size: 11 },
                                        padding: 10,
                                        maxTicksLimit: 5,
                                        callback: v => formatMoney(v, { decimals: 0 }) + (mode === 'percent' ? '%' : '')
                                    }
                                }
                            },
                            plugins: {
                                legend: { display: false },
                                tooltip: {
                                    ...ChartDefaults.tooltip,
                                    titleColor: Theme.color('--text-2'),
                                    titleFont: { size: 12, weight: '600' },
                                    bodyFont: { family: Theme.color('--font-num'), size: 12 },
                                    usePointStyle: true,
                                    callbacks: {
                                        title: items => (items.length ? formatDate(items[0].label) : ''),
                                        label: ctx => `${ctx.dataset.label}: ${fmtValue(ctx.parsed.y)}`,
                                        labelPointStyle: () => ({ pointStyle: 'line', rotation: 0 }),
                                        labelColor: ctx => ({ borderColor: ctx.dataset.borderColor, backgroundColor: ctx.dataset.borderColor, borderWidth: 2 })
                                    }
                                }
                            }
                        }
                    });
                    renderLegend(mode);
                }

                window.switchMainChart = function(mode) {
                    [['btn-val', 'value'], ['btn-pct', 'percent']].forEach(([id, m]) => {
                        const btn = document.getElementById(id);
                        if (!btn) return;
                        btn.classList.toggle('is-active', m === mode);
                        btn.setAttribute('aria-pressed', String(m === mode));
                    });
                    const titleEl = document.getElementById('chart-title');
                    if (titleEl) titleEl.textContent = mode === 'value' ? 'Portfolio value vs invested capital' : 'Return vs market benchmarks';
                    ctxTimeline.setAttribute('aria-label', mode === 'value'
                        ? 'Portfolio value compared with invested capital over the selected period'
                        : 'Portfolio return compared with market benchmarks and inflation over the selected period');
                    renderMainChart(mode);
                };

                renderMainChart('value');
            }

            // 8. Hide Skeleton Loaders & Reveal Real Content (with a beautiful fade-in)
            document.querySelectorAll('.skeleton-loader').forEach(loader => {
                loader.classList.add('d-none');
            });
            document.querySelectorAll('.chart-wrapper').forEach(wrapper => {
                wrapper.classList.remove('d-none');
                wrapper.classList.add('animate-fade-in');
            });
            const perfContent = document.getElementById('perf-content');
            if (perfContent && !perfContent.classList.contains('d-none')) {
                perfContent.classList.add('animate-fade-in');
            }
            const perfEmpty = document.getElementById('perf-empty');
            if (perfEmpty && !perfEmpty.classList.contains('d-none')) {
                perfEmpty.classList.add('animate-fade-in');
            }
        })
        .catch(err => {
            console.error('Error fetching dashboard API:', err);
        });

    function filterTx(type, btn) {
        document.querySelectorAll('#txFilters .segmented__item').forEach(b => {
            b.classList.toggle('is-active', b === btn);
            b.setAttribute('aria-pressed', String(b === btn));
        });
        const rows = document.querySelectorAll('#txTable tbody tr');
        rows.forEach(row => {
            const rowType = row.getAttribute('data-type');
            let show = (type === 'ALL') ? true :
                       (type === 'BUY' && (rowType.includes('BUY'))) ? true :
                       (type === 'SELL' && (rowType.includes('SELL') || rowType === 'CLOSE')) ? true :
                       (type === 'DIVIDEND' && rowType === 'DIVIDEND') ? true : false;
            row.style.display = show ? '' : 'none';
        });
    }
    window.filterTx = filterTx;

    // Admin force refresh cache & prices function
    window.forceRefreshCache = function() {
        const btn = document.getElementById('admin-force-refresh-btn');
        const spinner = document.getElementById('market-date-spinner');
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `<i class="fas fa-spinner fa-spin me-1"></i> Updating...`;
        }
        if (spinner) {
            spinner.className = 'spinner-grow text-info me-2';
        }

        fetch('/dashboard/api/force-refresh/', {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCookie('csrftoken'),
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                window.location.reload();
            } else {
                alert('Failed to refresh: ' + (data.error || 'Unknown error'));
                if (btn) {
                    btn.disabled = false;
                    btn.innerHTML = `<i class="fas fa-sync-alt me-1"></i> Force Update`;
                }
            }
        })
        .catch(err => {
            console.error('Error in forceRefreshCache:', err);
            alert('Error updating prices. Please try again.');
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = `<i class="fas fa-sync-alt me-1"></i> Force Update`;
            }
        });
    };

    // Helper function to get CSRF token
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
});