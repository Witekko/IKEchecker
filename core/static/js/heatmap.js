/* Mapa cieplna pozycji (includes/heatmap.html).
 * Układ: squarified treemap (Bruls, Huizing, van Wijk 2000): pole kafelka = wartość pozycji.
 * Kolor: 5 stopni --heat-* według zmiany dzisiaj (d) albo zwrotu od początku (r).
 * Wywołanie: Heatmap.render(data.holdings_map) z charts_dashboard.js.
 */
(function () {
    'use strict';

    const MODES = {
        d: { flat: 0.25, strong: 2, low: '-2%', high: '+2%', label: 'today' },
        r: { flat: 1, strong: 15, low: '-15%', high: '+15%', label: 'total return' },
    };

    let items = [];
    let mode = 'd';
    let box = null;
    let lastWidth = 0;

    function heatClass(value, m) {
        const a = Math.abs(value);
        if (a < m.flat) return 'heat-0';
        return (value > 0 ? 'heat-up-' : 'heat-down-') + (a >= m.strong ? 2 : 1);
    }

    function formatPct(value) {
        const v = Math.round(value * 100) / 100;
        if (v === 0) return '0.00%';
        return (v > 0 ? '▲ +' : '▼ -') + Math.abs(v).toFixed(2) + '%';
    }

    // Najgorszy stosunek boków w rzędzie, gdy rząd leży wzdłuż krótszego boku `side`.
    function worst(row, side) {
        let sum = 0, max = 0, min = Infinity;
        for (const a of row) {
            sum += a;
            if (a > max) max = a;
            if (a < min) min = a;
        }
        const s2 = sum * sum, w2 = side * side;
        return Math.max((w2 * max) / s2, s2 / (w2 * min));
    }

    // Wartości posortowane malejąco -> prostokąty {x, y, w, h} w tej samej kolejności.
    function squarify(values, width, height) {
        const total = values.reduce((a, b) => a + b, 0);
        const areas = values.map(v => (v / total) * width * height);
        const rects = [];
        let x = 0, y = 0, w = width, h = height, row = [];

        const place = () => {
            const sum = row.reduce((a, b) => a + b, 0);
            if (w >= h) {
                const colW = sum / h;
                let cy = y;
                for (const a of row) { rects.push({ x, y: cy, w: colW, h: a / colW }); cy += a / colW; }
                x += colW; w -= colW;
            } else {
                const rowH = sum / w;
                let cx = x;
                for (const a of row) { rects.push({ x: cx, y, w: a / rowH, h: rowH }); cx += a / rowH; }
                y += rowH; h -= rowH;
            }
            row = [];
        };

        let i = 0;
        while (i < areas.length) {
            const side = Math.min(w, h);
            if (!row.length || worst([...row, areas[i]], side) <= worst(row, side)) {
                row.push(areas[i]);
                i++;
            } else {
                place();
            }
        }
        if (row.length) place();
        return rects;
    }

    function span(cls, text) {
        const el = document.createElement('span');
        el.className = cls;
        el.textContent = text;
        return el;
    }

    function draw() {
        if (!box || !items.length) return;
        const W = box.clientWidth, H = box.clientHeight;
        if (!W || !H) return;
        lastWidth = W;
        const m = MODES[mode];
        const rects = squarify(items.map(it => it.v), W, H);
        const pct = n => (n * 100).toFixed(4) + '%';

        box.replaceChildren(...items.map((it, k) => {
            const r = rects[k];
            const value = it[mode];
            const cell = document.createElement('div');
            cell.className = 'heatmap__cell';
            cell.setAttribute('role', 'listitem');
            cell.style.left = pct(r.x / W);
            cell.style.top = pct(r.y / H);
            cell.style.width = pct(r.w / W);
            cell.style.height = pct(r.h / H);

            const tile = document.createElement('a');
            tile.className = 'heatmap__tile ' + heatClass(value, m);
            tile.href = '/asset/' + encodeURIComponent(it.s) + '/';
            const desc = `${it.n} (${it.s}): ${formatPct(value)} ${m.label}, ${it.w.toFixed(1)}% of portfolio`;
            tile.title = desc;
            tile.setAttribute('aria-label', desc);

            // Tekst tylko tam, gdzie się mieści; pełny opis zawsze w title i aria-label.
            const large = r.w >= 150 && r.h >= 96;
            if (large) tile.classList.add('is-large');
            if (r.w >= 44 && r.h >= 30) tile.append(span('heatmap__sym', it.s.split('.')[0]));
            if (r.w >= 84 && r.h >= 48) tile.append(span('heatmap__pct num', formatPct(value)));
            if (large) tile.append(span('heatmap__name', it.n));
            cell.append(tile);
            return cell;
        }));
    }

    function setMode(next) {
        mode = next;
        document.querySelectorAll('#heatmap-mode .segmented__item').forEach(btn => {
            const on = btn.dataset.mode === mode;
            btn.classList.toggle('is-active', on);
            btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
        const m = MODES[mode];
        const low = document.querySelector('#heatmap-scale [data-end="low"]');
        const high = document.querySelector('#heatmap-scale [data-end="high"]');
        if (low) low.textContent = m.low;
        if (high) high.textContent = m.high;
        draw();
    }

    function render(data) {
        const card = document.getElementById('heatmap-card');
        box = document.getElementById('heatmap');
        if (!card || !box) return;
        items = (data || []).filter(it => it && it.v > 0);
        if (!items.length) return;  // bez otwartych pozycji karta zostaje ukryta

        card.classList.remove('d-none');
        document.querySelectorAll('#heatmap-mode .segmented__item').forEach(btn => {
            btn.addEventListener('click', () => setMode(btn.dataset.mode));
        });
        // Rynek stoi (weekend, święto): wszystko byłoby szare, więc startujemy od zwrotu.
        setMode(items.every(it => Math.abs(it.d) < 0.005) ? 'r' : 'd');

        if ('ResizeObserver' in window) {
            new ResizeObserver(() => { if (box.clientWidth !== lastWidth) draw(); }).observe(box);
        }
    }

    window.Heatmap = { render, squarify };
})();
