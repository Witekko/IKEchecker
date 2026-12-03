document.addEventListener('DOMContentLoaded', function() {
    function getData(id) {
        try { return JSON.parse(document.getElementById(id).textContent); }
        catch (e) { return []; }
    }

    // Wszystko, co dotyczy dywidend, ma kolor --dividend (zasada z planu, sekcja 3.1)
    const DIVIDEND = Theme.color('--dividend');

    // 1. ROCZNY WYKRES (Bar)
    const ctxYear = document.getElementById('yearlyChart');
    if (ctxYear) {
        new Chart(ctxYear, {
            type: 'bar',
            data: {
                labels: getData('d-years-lbl'),
                datasets: [{
                    label: 'Net Dividends',
                    data: getData('d-years-val'),
                    backgroundColor: DIVIDEND,
                    borderRadius: 4,
                    barPercentage: 0.5
                }]
            },
            options: {
                responsive: true, maintainAspectRatio: false,
                scales: {
                    x: { grid: { display: false }, ticks: { color: Theme.color('--muted') } },
                    y: { grid: { color: Theme.color('--line'), borderDash: [4, 4] }, ticks: { color: Theme.color('--muted') } }
                },
                plugins: { legend: { display: false } }
            }
        });
    }

    // 2. MIESIĘCZNY WYKRES (Line)
    const ctxMonth = document.getElementById('monthlyChart');
    if (ctxMonth) {
        const monthLabels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
        let monthlyChart = new Chart(ctxMonth, {
            type: 'line',
            data: {
                labels: monthLabels,
                datasets: [{
                    label: 'Monthly',
                    data: getData('d-months-val'), // Domyślnie ostatni rok
                    borderColor: DIVIDEND,
                    backgroundColor: Theme.rgba('--dividend-rgb', 0.1),
                    borderWidth: 2,
                    fill: true,
                    tension: 0.3,
                    pointRadius: 4,
                    pointBackgroundColor: DIVIDEND
                }]
            },
            options: {
                responsive: true, maintainAspectRatio: false,
                scales: {
                    x: { grid: { display: false }, ticks: { color: Theme.color('--muted') } },
                    y: { grid: { display: false } }
                },
                plugins: { legend: { display: false } }
            }
        });

        // Obsługa zmiany roku
        const yearSelector = document.getElementById('yearSelector');
        if (yearSelector) {
            const allData = getData('d-all-months'); // Słownik {2024: [...], 2025: [...]}

            yearSelector.addEventListener('change', function() {
                const selectedYear = this.value;
                if (allData[selectedYear]) {
                    monthlyChart.data.datasets[0].data = allData[selectedYear];
                    monthlyChart.update();
                }
            });
        }
    }
});