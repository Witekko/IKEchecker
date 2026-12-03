/* Wyszukiwarka tickera (includes/search_dialog.html).
 * Indeks spółek użytkownika pobierany raz, przy pierwszym otwarciu (/api/search/); szukanie po stronie przeglądarki.
 * Dywidendy wybranej spółki: /api/search/<symbol>/ (z Yahoo najwyżej raz na dobę, potem z bazy).
 * Gwiazdka: POST /api/watchlist/<symbol>/toggle/.
 */
(function () {
    'use strict';

    const dlg = document.getElementById('search-dialog');
    if (!dlg) return;
    const input = document.getElementById('search-input');
    const list = document.getElementById('search-results');
    const card = document.getElementById('search-card');
    const ICONS = dlg.dataset.icons;
    const csrf = (dlg.querySelector('[name=csrfmiddlewaretoken]') || {}).value || '';

    let index = null;
    let loading = null;
    let currency = 'PLN';
    let results = [];
    let active = -1;
    let briefTimer = null;
    const briefs = new Map();

    // --- formatowanie (jak w reszcie aplikacji: spacja jako separator tysięcy, kropka dziesiętna) ---
    const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const group = s => s.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
    const isZero = (n, d) => Math.round(Math.abs(n) * 10 ** d) === 0;
    const num = (n, d = 2) => {
        const [i, f] = Math.abs(n).toFixed(d).split('.');
        return (n < 0 && !isZero(n, d) ? '-' : '') + group(i) + (f ? '.' + f : '');
    };
    const signed = (n, d = 2) => (n > 0 && !isZero(n, d) ? '+' : '') + num(n, d);
    const tone = n => (isZero(n, 2) ? 'is-flat' : n > 0 ? 'is-up' : 'is-down');
    const arrow = n => (isZero(n, 2) ? '' : n > 0 ? '▲ ' : '▼ ');
    const fmtDate = iso => (iso ? new Date(iso + 'T00:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '–');
    const priceDigits = p => (p > 0 && p < 10 ? 4 : 2);
    const icon = name => `<svg class="icon" aria-hidden="true"><use href="${ICONS}#${name}"></use></svg>`;
    const message = text => { list.innerHTML = `<li class="search-msg" role="presentation">${esc(text)}</li>`; };

    // --- dane ---
    function loadIndex() {
        if (!loading) {
            loading = fetch('/api/search/', { headers: { Accept: 'application/json' } })
                .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
                .then(d => { index = d.items || []; currency = d.currency || 'PLN'; })
                .catch(err => { loading = null; throw err; });
        }
        return loading;
    }

    function loadBrief(symbol) {
        if (!briefs.has(symbol)) {
            const p = fetch('/api/search/' + encodeURIComponent(symbol) + '/', { headers: { Accept: 'application/json' } })
                .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
            p.catch(() => briefs.delete(symbol));
            briefs.set(symbol, p);
        }
        return briefs.get(symbol);
    }

    // Kolejność: dokładny ticker, początek tickera, początek nazwy, początek słowa w nazwie, dowolne miejsce.
    // Przy równym wyniku zostaje kolejność z serwera: najpierw posiadane, od największej pozycji.
    function search(query) {
        const q = query.trim().toLowerCase();
        if (!q) return index.slice(0, 50);
        const scored = [];
        index.forEach((it, order) => {
            const s = it.s.toLowerCase(), base = s.split('.')[0], n = it.n.toLowerCase();
            let score = -1;
            if (s === q || base === q) score = 0;
            else if (s.startsWith(q)) score = 1;
            else if (n.startsWith(q)) score = 2;
            else if (n.split(/[\s\-.]+/).some(w => w.startsWith(q))) score = 3;
            else if (s.includes(q) || n.includes(q)) score = 4;
            if (score >= 0) scored.push([score, order, it]);
        });
        scored.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
        return scored.slice(0, 50).map(x => x[2]);
    }

    // --- lista ---
    function renderList() {
        if (!index.length) { message('No assets yet. Import your XTB history and they will show up here.'); card.innerHTML = ''; return; }
        results = search(input.value);
        if (!results.length) { message(`No match for "${input.value.trim()}" in your assets.`); card.innerHTML = ''; active = -1; input.removeAttribute('aria-activedescendant'); return; }
        list.innerHTML = results.map((it, i) => {
            const side = it.pos
                ? `<span class="num">${num(it.pos.value)}</span>`
                : (it.watch ? `<span class="search-result__watch">${icon('star')}<span class="visually-hidden">On watchlist</span></span>` : '<span class="search-result__closed">Sold</span>');
            return `<li class="search-result" role="option" id="search-opt-${i}" data-i="${i}" aria-selected="false">
                <span class="search-result__main">
                    <span class="search-result__sym">${esc(it.s)}</span>
                    <span class="search-result__name">${esc(it.n)}</span>
                </span>
                <span class="search-result__side">${side}</span>
            </li>`;
        }).join('');
        setActive(0);
    }

    function setActive(i) {
        if (!results.length) return;
        active = Math.max(0, Math.min(i, results.length - 1));
        list.querySelectorAll('.search-result').forEach(li => {
            li.setAttribute('aria-selected', Number(li.dataset.i) === active ? 'true' : 'false');
        });
        const li = document.getElementById('search-opt-' + active);
        if (li) li.scrollIntoView({ block: 'nearest' });
        input.setAttribute('aria-activedescendant', 'search-opt-' + active);
        renderCard(results[active]);
    }

    // --- karta spółki ---
    function stat(label, value, cls = '') {
        return `<div><dt>${esc(label)}</dt><dd class="num ${cls}">${value}</dd></div>`;
    }

    function renderCard(it) {
        const p = it.pos;
        const price = it.price > 0 ? `${num(it.price, priceDigits(it.price))} <span class="search-card__cur">${esc(it.cur)}</span>` : '–';
        const position = p
            ? `<dl class="search-stats">
                   ${stat('Quantity', num(p.qty, 4))}
                   ${stat(`Average cost (${currency})`, num(p.avg))}
                   ${stat(`Value (${currency})`, num(p.value))}
                   ${stat('Share of portfolio', num(p.share) + '%')}
                   ${stat(`Return (${currency})`, `${arrow(p.gain)}${signed(p.gain)} · ${signed(p.gain_pct)}%`, 'delta ' + tone(p.gain))}
                   ${stat('First buy', fmtDate(p.first_buy))}
               </dl>`
            : `<p class="search-card__empty">Not in this portfolio${it.watch ? ', on your watchlist.' : '. Star it to keep it on your watchlist.'}</p>`;

        card.innerHTML = `
            <div class="search-card__head">
                <div class="search-card__id">
                    <div class="search-card__name">${esc(it.n)}</div>
                    <div class="search-card__meta">
                        <span class="num">${esc(it.s)}</span>
                        <span class="chip">${esc(it.type)}</span>
                        <span class="chip">${esc(it.sector)}</span>
                    </div>
                </div>
                <button type="button" class="search-star${it.watch ? ' is-on' : ''}" aria-pressed="${it.watch}"
                        aria-label="${it.watch ? 'Remove from watchlist' : 'Add to watchlist'}" title="Watchlist">${icon('star')}</button>
            </div>
            <div class="search-card__price">
                <span class="num">${price}</span>
                <span class="delta ${tone(it.d)} num">${arrow(it.d)}${signed(it.d)}% today</span>
            </div>
            <h3 class="search-card__title">Your position</h3>
            ${position}
            <h3 class="search-card__title search-card__title--div">Dividends</h3>
            <dl class="search-stats" id="search-div">
                ${['Yield, last 12 months', 'Last dividend', 'Next ex-dividend date', `Received (${currency})`]
                    .map(l => stat(l, '<span class="skeleton d-inline-block rounded search-skel"></span>')).join('')}
            </dl>
            <p class="search-card__note" id="search-div-note"></p>
            <div class="search-card__foot">
                <a class="btn btn-success btn-sm fw-semibold" href="/asset/${encodeURIComponent(it.s)}/">Open details <kbd>↵</kbd></a>
            </div>`;

        card.querySelector('.search-star').addEventListener('click', e => toggleWatch(it, e.currentTarget));

        // Przy szybkim przewijaniu strzałkami nie pytamy o każdą mijaną spółkę.
        clearTimeout(briefTimer);
        briefTimer = setTimeout(() => {
            loadBrief(it.s)
                .then(b => { if (results[active] === it) renderDividends(b, it); })
                .catch(() => { if (results[active] === it) renderDividends(null, it); });
        }, briefs.has(it.s) ? 0 : 150);
    }

    function renderDividends(b, it) {
        const box = document.getElementById('search-div');
        const note = document.getElementById('search-div-note');
        if (!box) return;
        const div = b && b.dividends;
        const cur = (div && div.currency) || it.cur;
        const yieldText = div && div.yield_pct !== null ? num(div.yield_pct) + '%' : '–';
        const last = div && div.last ? `${num(div.last.amount)} ${esc(cur)} · ${fmtDate(div.last.ex_date)}` : (div && div.checked ? 'None in 5 years' : '–');
        const next = div && div.next ? `${fmtDate(div.next.ex_date)} · ${num(div.next.amount)} ${esc(cur)}` : (div && div.checked ? 'Not announced' : '–');
        const received = b ? num(b.received) : '–';
        box.innerHTML = stat('Yield, last 12 months', yieldText, 'text-dividend')
            + stat('Last dividend', last)
            + stat('Next ex-dividend date', next)
            + stat(`Received (${currency})`, received, b && b.received > 0 ? 'text-dividend' : '');
        note.textContent = !b || !div || !div.checked
            ? 'Dividend data from Yahoo is unavailable right now.'
            : 'Per share, gross. Yield = dividends with an ex-date in the last 12 months / current price. Source: Yahoo.';
    }

    function toggleWatch(it, btn) {
        btn.disabled = true;
        fetch('/api/watchlist/' + encodeURIComponent(it.s) + '/toggle/', {
            method: 'POST', headers: { 'X-CSRFToken': csrf, Accept: 'application/json' },
        })
            .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
            .then(d => {
                it.watch = d.watched;
                btn.classList.toggle('is-on', it.watch);
                btn.setAttribute('aria-pressed', String(it.watch));
                btn.setAttribute('aria-label', it.watch ? 'Remove from watchlist' : 'Add to watchlist');
                const keep = active;
                renderList();
                setActive(keep);
            })
            .catch(() => {})
            .finally(() => { btn.disabled = false; });
    }

    // --- otwieranie, zamykanie, klawiatura ---
    function open() {
        if (!dlg.open) dlg.showModal();
        input.value = '';
        input.focus();
        if (index) { renderList(); return; }
        message('Loading your assets…');
        card.innerHTML = '';
        loadIndex().then(renderList).catch(() => message('Could not load your assets. Try again in a moment.'));
    }

    const isTyping = el => el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));

    document.addEventListener('keydown', e => {
        if (e.key === '/' && !dlg.open && !e.ctrlKey && !e.metaKey && !e.altKey && !isTyping(e.target)
            && !document.querySelector('.modal.show')) {
            e.preventDefault();
            open();
        }
    });
    document.querySelectorAll('[data-search-open]').forEach(btn => btn.addEventListener('click', open));
    dlg.querySelector('[data-search-close]').addEventListener('click', () => dlg.close());
    dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });  // klik w tło

    input.addEventListener('input', () => { if (index) renderList(); });
    input.addEventListener('keydown', e => {
        if (!results.length) return;
        if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
        else if (e.key === 'Enter' && active >= 0) {
            e.preventDefault();
            window.location.href = '/asset/' + encodeURIComponent(results[active].s) + '/';
        }
    });
    list.addEventListener('click', e => {
        const li = e.target.closest('.search-result');
        if (!li) return;
        const i = Number(li.dataset.i);
        if (i === active && window.matchMedia('(min-width: 768px)').matches) {
            window.location.href = '/asset/' + encodeURIComponent(results[i].s) + '/';  // drugi klik = szczegóły
            return;
        }
        setActive(i);
        if (!window.matchMedia('(min-width: 768px)').matches) card.scrollIntoView({ block: 'start', behavior: 'smooth' });
    });

    window.TickerSearch = { open };
})();
