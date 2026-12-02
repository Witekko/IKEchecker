// Kafelek „Today's movers” (includes/summary_tiles.html): najlepsza i najgorsza
// pozycja dnia widoczna w kafelku, pełne listy w tooltipie całego kafelka.
// Assets: dane z json_script w szablonie. Dashboard: charts_dashboard.js woła Movers.render().
window.Movers = (() => {
    const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[ch]));
    const pct = v => (v > 0 ? '+' : '') + Number(v).toFixed(2) + '%';

    const list = (title, items, tone) => items.length
        ? `<div class="movers-tip__title">${title}</div><ul class="movers-tip__list">` +
          items.map(i => `<li><span>${esc(i.symbol)}</span><span class="delta ${tone}">${pct(i.pct)}</span></li>`).join('') +
          '</ul>'
        : '';

    function render(gainers, losers) {
        gainers = gainers || [];
        losers = losers || [];
        const tile = document.getElementById('tile-movers');
        const top = document.getElementById('movers-top');
        if (!tile || !top) return;

        const parts = [];
        if (gainers.length) parts.push(`<span class="delta is-up">${esc(gainers[0].symbol)} ${pct(gainers[0].pct)}</span>`);
        if (losers.length) parts.push(`<span class="delta is-down">${esc(losers[0].symbol)} ${pct(losers[0].pct)}</span>`);
        top.innerHTML = parts.length ? parts.join(' · ') : 'No price changes today';
        if (!parts.length) return;

        tile.setAttribute('data-bs-title', list('Top gainers', gainers, 'is-up') + list('Top losers', losers, 'is-down'));
        const old = bootstrap.Tooltip.getInstance(tile);
        if (old) old.dispose();
        new bootstrap.Tooltip(tile, { html: true, placement: 'bottom', customClass: 'movers-tip' });
    }

    document.addEventListener('DOMContentLoaded', () => {
        const read = id => {
            const el = document.getElementById(id);
            return el ? JSON.parse(el.textContent) : null;
        };
        const gainers = read('movers-gainers');
        const losers = read('movers-losers');
        if (gainers || losers) render(gainers, losers);
    });

    return { render };
})();
