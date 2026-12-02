// Kolory i fonty z tokenów CSS (css/tokens.css) dla wykresów i canvasów.
// Ładowany w <head> po arkuszach stylów. Wartości czytane przy każdym wywołaniu,
// więc zmiana palety w tokens.css nie wymaga zmian w JS.
window.Theme = (function () {
    function color(name) {
        return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }
    // Kwota jak w reszcie aplikacji: spacja jako separator tysięcy, kropka dziesiętna
    function money(n, decimals) {
        const d = decimals === undefined ? 2 : decimals;
        const [i, f] = Math.abs(Number(n) || 0).toFixed(d).split('.');
        const sign = Number(n) < 0 && Math.abs(Number(n)) >= Math.pow(10, -d) / 2 ? '-' : '';
        return sign + i.replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + (f === undefined ? '' : '.' + f);
    }
    return {
        color: color,
        money: money,
        // Kolor z przezroczystością z tokenu *-rgb, np. Theme.rgba('--gain-rgb', 0.2)
        rgba: function (name, alpha) {
            return 'rgba(' + color(name) + ', ' + alpha + ')';
        },
        // Paleta kategorii (alokacja): spokojne, rozróżnialne odcienie; zieleń i czerwień
        // zostają dla zysku/straty, bursztyn dla dywidend.
        categorical: function () {
            return ['--cat-1', '--cat-2', '--cat-3', '--cat-4'].map(color);
        }
    };
})();

// Domyślne ustawienia Chart.js (strony bez Chart.js pomijają ten blok)
if (window.Chart) {
    Chart.defaults.font.family = Theme.color('--font-ui');
    Chart.defaults.color = Theme.color('--muted');
    Chart.defaults.borderColor = Theme.color('--line');

    const tip = Chart.defaults.plugins.tooltip;
    tip.backgroundColor = Theme.color('--surface-2');
    tip.borderColor = Theme.color('--line-strong');
    tip.borderWidth = 1;
    tip.titleColor = Theme.color('--text-2');
    tip.bodyColor = Theme.color('--text');
    tip.titleFont = { size: 12, weight: '600' };
    tip.bodyFont = { family: Theme.color('--font-num'), size: 12 };
    tip.padding = 10;
    tip.cornerRadius = 8;
    tip.boxPadding = 6;
    tip.usePointStyle = true;

    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        Chart.defaults.animation = false;
    }
}
