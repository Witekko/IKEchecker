// Kolory i fonty z tokenów CSS (css/tokens.css) dla wykresów i canvasów.
// Ładowany w <head> po arkuszach stylów. Wartości czytane przy każdym wywołaniu,
// więc zmiana palety w tokens.css nie wymaga zmian w JS.
window.Theme = (function () {
    function color(name) {
        return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }
    return {
        color: color,
        // Kolor z przezroczystością z tokenu *-rgb, np. Theme.rgba('--gain-rgb', 0.2)
        rgba: function (name, alpha) {
            return 'rgba(' + color(name) + ', ' + alpha + ')';
        }
    };
})();

// Domyślny font i kolory Chart.js (strony bez Chart.js pomijają ten blok)
if (window.Chart) {
    Chart.defaults.font.family = Theme.color('--font-ui');
    Chart.defaults.color = Theme.color('--muted');
    Chart.defaults.borderColor = Theme.color('--line');
}
