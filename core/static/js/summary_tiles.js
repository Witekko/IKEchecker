// Przełączniki w kafelkach podsumowania (przeniesione z includes/summary_tiles.html).
// Widoczność wartości: atrybut `hidden`, a nie klasa, bo charts_dashboard.js
// nadpisuje className kontenerów #val-* po załadowaniu danych.

function setTileLabel(label, active) {
    label.classList.toggle('is-active', active);
    if (active) {
        label.classList.replace('text-muted', 'text-white');
    } else {
        label.classList.replace('text-white', 'text-muted');
    }
}

// TWR <-> MWR
function togglePerf() {
    const vTwr = document.getElementById('val-twr');
    const vMwr = document.getElementById('val-mwr');
    const showMwr = !vTwr.hidden;

    vTwr.hidden = showMwr;
    vMwr.hidden = !showMwr;
    setTileLabel(document.getElementById('lbl-twr'), !showMwr);
    setTileLabel(document.getElementById('lbl-mwr'), showMwr);
}

// Unrealized -> Realized -> Dividends
let profitBreakdownState = 0;
function toggleProfitBreakdown() {
    profitBreakdownState = (profitBreakdownState + 1) % 3;
    ['unrealized', 'realized', 'dividends'].forEach((id, i) => {
        const active = i === profitBreakdownState;
        document.getElementById('val-' + id).hidden = !active;
        setTileLabel(document.getElementById('lbl-' + id), active);
    });
}
