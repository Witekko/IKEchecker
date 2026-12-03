/* Kalendarz dywidend (services/dividend_calendar.py, /api/dividends/calendar/).
 * Strona Dividends: sekcja #calendar (includes/dividend_calendar.html) - 12 miesięcy i lista wypłat.
 * Dashboard: linijka #div-next w kafelku Dividends - najbliższa wypłata.
 * Pierwsze wejście danego dnia może trwać kilka sekund (Yahoo, raz na dobę na spółkę), potem z bazy.
 */
(function () {
    'use strict';

    const section = document.getElementById('calendar');
    const nextLine = document.getElementById('div-next');
    if (!section && !nextLine) return;
    const API = (section || nextLine).dataset.api;

    // --- formatowanie (jak w reszcie aplikacji: spacja jako separator tysięcy, kropka dziesiętna) ---
    const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const group = s => s.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
    const num = (n, d = 2) => {
        const [i, f] = Math.abs(n).toFixed(d).split('.');
        return (n < 0 ? '-' : '') + group(i) + (f ? '.' + f : '');
    };
    const qtyText = q => String(Math.round(q * 10000) / 10000);
    // Stałe skróty miesięcy: en-GB w nowszych przeglądarkach daje "Sept", reszta ma trzy litery
    const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const MONTHS_LONG = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    const parts = iso => iso.split('-').map(Number);  // [rok, miesiąc, dzień]
    const dayMonth = iso => { const [, m, d] = parts(iso); return `${d} ${MONTHS[m - 1]}`; };
    const fullDate = iso => `${dayMonth(iso)} ${parts(iso)[0]}`;
    const monthName = (key, style) => (style === 'long' ? MONTHS_LONG : MONTHS)[parts(key)[1] - 1];

    const STATUS = {
        announced: { label: 'Announced', cls: 'tx-badge tx-badge--div', tip: 'The company has announced this dividend.' },
        pending: { label: 'Payout pending', cls: 'tx-badge tx-badge--div', tip: 'The ex-dividend date has passed; the payout is still ahead.' },
        expected: { label: 'Expected', cls: 'tx-badge', tip: 'Not announced yet: the same dividend as last year.' },
    };
    // Data, według której wypłata trafia do miesiąca (tak samo jak w services/dividend_calendar.py)
    const whenOf = e => (e.status === 'pending' && e.pay_date ? e.pay_date : e.ex_date);

    fetch(API, { headers: { Accept: 'application/json' } })
        .then(r => (r.ok ? r.json() : Promise.reject(r.status)))
        .then(data => {
            if (section) renderSection(data);
            if (nextLine) renderNext(data);
        })
        .catch(() => {
            if (section) renderError();
            if (nextLine) nextLine.textContent = '';
        });

    // --- Dashboard: najbliższa wypłata w kafelku Dividends ---
    function renderNext(data) {
        const e = data.events[0];
        if (!e) {
            nextLine.textContent = data.holdings ? 'No dividends expected in 12 months' : '';
            return;
        }
        const amount = data.tax === 'standard' ? e.net : e.amount;
        nextLine.textContent = `Next: ${e.s} · ${dayMonth(whenOf(e))} · ≈\u00a0${num(amount)}\u00a0${data.currency}`;  // twarde spacje: kwota w jednej linii
        nextLine.title = `${STATUS[e.status].label}. ${STATUS[e.status].tip} Open the dividend calendar.`;
    }

    // --- Strona Dividends: sekcja kalendarza ---
    function renderSection(data) {
        section.setAttribute('aria-busy', 'false');
        const cur = data.currency;
        const useNet = data.tax === 'standard';
        const total = useNet ? data.total_net : data.total;
        document.getElementById('cal-total').innerHTML =
            data.events.length ? `≈ ${num(total)} <span class="money-cur">${esc(cur)}</span>` : '<span class="text-muted">–</span>';

        renderMonths(data.months, cur);
        renderList(data, useNet);

        const tax = {
            standard: 'Amounts after 19% tax.',
            tax_free: 'Gross amounts. In IKE and IKZE Polish dividends are not taxed; foreign ones may have tax withheld at source.',
            mixed: 'Gross amounts, before any tax.',
        }[data.tax];
        document.getElementById('cal-note').textContent = data.events.length
            ? `${tax} "Expected" means the same dividend as last year, not announced yet. To receive a dividend you must hold the shares before the ex-dividend date. Source: Yahoo.`
            : '';
    }

    function renderMonths(months, cur) {
        const list = document.getElementById('cal-months');
        const max = Math.max(...months.map(m => m.amount), 0);
        list.innerHTML = months.map((m, i) => {
            const showYear = i === 0 || m.key.endsWith('-01');
            const label = `${monthName(m.key, 'long')} ${m.key.slice(0, 4)}: ` +
                (m.count ? `≈ ${num(m.amount)} ${cur}, ${m.count} ${m.count === 1 ? 'payout' : 'payouts'}` : 'no dividends');
            return `<li class="div-cal__month${m.count ? ' has-payout' : ''}" aria-label="${esc(label)}" title="${esc(label)}">
                <span class="div-cal__bar" aria-hidden="true"><span class="div-cal__fill" data-h="${m.count && max > 0 ? Math.max(6, m.amount / max * 100) : 0}"></span></span>
                <span class="div-cal__mon" aria-hidden="true">${esc(monthName(m.key, 'short'))}${showYear ? `<span class="div-cal__year">${m.key.slice(2, 4)}</span>` : ''}</span>
                <span class="div-cal__amt num" aria-hidden="true">${m.count ? num(m.amount, 0) : '–'}</span>
            </li>`;
        }).join('');
        list.querySelectorAll('.div-cal__fill').forEach(el => { el.style.height = el.dataset.h + '%'; });
    }

    function renderList(data, useNet) {
        const box = document.getElementById('cal-list');
        if (!data.events.length) {
            const text = !data.holdings
                ? 'There are no shares in this portfolio yet.'
                : !data.checked
                    ? 'Dividend data from Yahoo is unavailable right now. Try again later.'
                    : 'None of your holdings has announced a dividend or paid one in the last 12 months.';
            box.innerHTML = `<p class="div-cal__empty">${esc(text)}</p>`;
            return;
        }
        const rows = data.events.map(e => {
            const st = STATUS[e.status];
            const amount = useNet ? e.net : e.amount;
            const dateCell = (e.status === 'pending'
                ? `${fullDate(e.pay_date)}<div class="div-cal__sub">Ex-date ${dayMonth(e.ex_date)}</div>`
                : `${fullDate(e.ex_date)}${e.pay_date ? `<div class="div-cal__sub">Paid ${dayMonth(e.pay_date)}</div>` : ''}`)
                + `<div class="div-cal__sub d-md-none">${st.label}</div>`;  // na telefonie bez kolumny Status
            return `<tr>
                <td class="ps-4 num">${dateCell}</td>
                <td><a class="div-cal__asset" href="${esc(e.url)}">${esc(e.s)}</a><div class="div-cal__sub">${esc(e.n)}</div></td>
                <td class="d-none d-md-table-cell"><span class="${st.cls}" title="${esc(st.tip)}">${st.label}</span></td>
                <td class="text-end num d-none d-md-table-cell">${num(e.dps, e.dps < 1 ? 4 : 2)} <span class="money-cur">${esc(e.cur)}</span></td>
                <td class="text-end num d-none d-md-table-cell">${qtyText(e.qty)}</td>
                <td class="text-end pe-4 num text-dividend fw-bold">≈ ${num(amount)}</td>
            </tr>`;
        }).join('');
        box.innerHTML = `<div class="table-responsive"><table class="table align-middle mb-0 div-cal__table">
            <caption class="visually-hidden">Upcoming dividends, by date</caption>
            <thead><tr>
                <th class="ps-4" scope="col">Date</th>
                <th scope="col">Asset</th>
                <th class="d-none d-md-table-cell" scope="col">Status</th>
                <th class="text-end d-none d-md-table-cell" scope="col">Per share</th>
                <th class="text-end d-none d-md-table-cell" scope="col">Shares</th>
                <th class="text-end pe-4" scope="col">Amount (${esc(data.currency)})</th>
            </tr></thead>
            <tbody>${rows}</tbody></table></div>`;
    }

    function renderError() {
        section.setAttribute('aria-busy', 'false');
        document.getElementById('cal-total').innerHTML = '<span class="text-muted">–</span>';
        document.getElementById('cal-months').innerHTML = '';
        document.getElementById('cal-list').innerHTML =
            '<p class="div-cal__empty">The dividend calendar could not be loaded. Refresh the page to try again.</p>';
    }
})();
