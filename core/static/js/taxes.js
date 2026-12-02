// Symulator wyjścia z IKE (przeniesione z taxes.html).
// Dane z atrybutów data-* na #sim-config (ustawiane w szablonie).
document.addEventListener('DOMContentLoaded', function() {
    const slider = document.getElementById('sim-slider');
    const input = document.getElementById('sim-input');
    const contribVal = document.getElementById('sim-contrib-val');
    const gainVal = document.getElementById('sim-gain-val');
    const taxVal = document.getElementById('sim-tax-val');
    const netVal = document.getElementById('sim-net-val');

    const config = document.getElementById('sim-config');
    const data = config ? config.dataset : {};
    const currentValue = parseFloat(data.currentValue || 0);
    const costBasis = parseFloat(data.costBasis || 0);
    const currency = data.currency || '';

    function updateSimulation(val) {
        val = Math.max(0, Math.min(currentValue, parseFloat(val) || 0));
        
        let contrib = 0;
        let gain = 0;
        let tax = 0;
        let net = 0;

        if (currentValue > 0 && val > 0) {
            // Proporcja wypłaty do całkowitej wartości portfela
            const ratio = val / currentValue;
            contrib = costBasis * ratio;
            gain = val - contrib;
            if (gain < 0) gain = 0;
            tax = gain * 0.19;
            net = val - tax;
        }

        contribVal.textContent = contrib.toLocaleString('pl-PL', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ' + currency;
        gainVal.textContent = gain.toLocaleString('pl-PL', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ' + currency;
        taxVal.textContent = '-' + tax.toLocaleString('pl-PL', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ' + currency;
        netVal.textContent = net.toLocaleString('pl-PL', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ' + currency;
    }

    if (slider && input) {
        slider.addEventListener('input', function() {
            input.value = slider.value;
            updateSimulation(slider.value);
        });

        input.addEventListener('input', function() {
            slider.value = input.value;
            updateSimulation(input.value);
        });

        // Uruchomienie początkowe
        updateSimulation(slider.value);
    }
});
