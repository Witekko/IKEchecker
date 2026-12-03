document.addEventListener('DOMContentLoaded', function() {
    // 1. LOADER LOGIC
    const loader = document.getElementById('page-loader');

    // Pokaż loader przy kliknięciu w linki (chyba że to kotwica lub JS)
    document.querySelectorAll('a').forEach(link => {
        link.addEventListener('click', function(e) {
            const href = this.getAttribute('href');
            const target = this.getAttribute('target');
            if (href && href !== '#' && !href.startsWith('#') && !href.includes('javascript') && target !== '_blank' && !href.includes('logout')) {
                if (loader) {
                    loader.style.display = 'flex';
                }
            }
        });
    });

    // Pokaż loader przy wysyłaniu formularzy
    document.querySelectorAll('form').forEach(form => {
        form.addEventListener('submit', () => {
            if (loader) {
                loader.style.display = 'flex';
            }
        });
    });

    // 3. TOOLTIPS INITIALIZATION
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    // Każdy atrybut title w treści strony (TWR, MWR, słupki kalendarza, kafelki mapy...) jako dymek
    // w stylu aplikacji zamiast systemowego. Delegacja: działa też dla elementów dorysowanych przez JS.
    // Pasek boczny i górny pasek na telefonie są poza .content-wrapper: tam zostają podpowiedzi przeglądarki.
    // Opcji "selector" Bootstrapa nie używamy: w 5.3.0 dymki z niej nie chowają się po zjechaniu myszą.
    // Zamiast tego dymek powstaje przy pierwszym najechaniu, dalej obsługuje go sam Bootstrap.
    var tipRoot = document.querySelector('.content-wrapper');
    if (tipRoot && window.bootstrap) {
        var TIP_TARGET = '[title]:not([data-bs-toggle])';
        var adoptTooltip = function (event) {
            var el = event.target.closest ? event.target.closest(TIP_TARGET) : null;
            if (!el || !el.getAttribute('title') || bootstrap.Tooltip.getInstance(el)) return;
            var tip = new bootstrap.Tooltip(el, { container: 'body', delay: { show: 150, hide: 0 } });
            // To pierwsze najechanie już minęło, zanim dymek powstał: pokazujemy go ręcznie
            setTimeout(function () {
                if (el.isConnected && (el.matches(':hover') || el === document.activeElement)) tip.show();
            }, 150);
        };
        tipRoot.addEventListener('mouseover', adoptTooltip);
        tipRoot.addEventListener('focusin', adoptTooltip);
    }

    // 4. FOOTER REVEAL ON SCROLL
    const footerEls = document.querySelectorAll('.footer-reveal');
    if (footerEls.length > 0) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('active');
                }
            });
        }, { threshold: 0.1 }); // Trigger when 10% visible
        
        footerEls.forEach(el => observer.observe(el));
    }

    // 5. BACKGROUND CHART ANIMATION (Aurora style)
    const canvas = document.getElementById('bg-chart-canvas');
    if (canvas) {
        const ctx = canvas.getContext('2d');
        let width, height;

        const resize = () => {
            width = canvas.width = window.innerWidth;
            height = canvas.height = window.innerHeight;
        };
        window.addEventListener('resize', resize);
        resize();

        // 3 moving lines mimicking stock charts (Green, White, Red)
        const lines = [
            { yBase: 0.65, amp: 120, freq: 0.0015, speed: 0.006, color: Theme.rgba('--gain-rgb', 0.12), offset: 0 },
            { yBase: 0.50, amp:  90, freq: 0.0025, speed: 0.008, color: 'rgba(255, 255, 255, 0.05)', offset: 50 },
            { yBase: 0.75, amp: 160, freq: 0.0010, speed: 0.004, color: Theme.rgba('--loss-rgb', 0.08), offset: 120 }
        ];

        let time = 0;
        function draw() {
            ctx.clearRect(0, 0, width, height);

            lines.forEach(line => {
                ctx.beginPath();
                
                // Construct the chart line using combined sine waves for randomness
                for (let x = 0; x <= width + 50; x += 30) {
                    let y = height * line.yBase;
                    y += Math.sin(x * line.freq + time * line.speed + line.offset) * line.amp;
                    y += Math.sin(x * (line.freq * 2.2) + time * (line.speed * 1.5)) * (line.amp * 0.3); // secondary noise
                    y += Math.sin(x * (line.freq * 5.5)) * (line.amp * 0.05); // micro volatility
                    
                    if (x === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }

                ctx.strokeStyle = line.color;
                ctx.lineWidth = 2;
                ctx.stroke();

                // Fill area under the line with extreme transparency for aurora glow
                ctx.lineTo(width, height);
                ctx.lineTo(0, height);
                ctx.fillStyle = line.color.replace(/[\d\.]+\)$/g, '0.015)'); 
                ctx.fill();
            });

            time++;
            if (!reduceMotion) requestAnimationFrame(draw);
        }
        // Przy "ogranicz ruch" w systemie: jedna nieruchoma klatka zamiast animacji
        const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        window.addEventListener('resize', () => { if (reduceMotion) draw(); });
        draw();
    }
});

// Ukryj loader po powrocie (cache przeglądarki)
window.addEventListener('pageshow', (e) => {
    if(e.persisted) document.getElementById('page-loader').style.display = 'none';
});

// Poświata pod kursorem na kartach (components.css: .has-glow). Tylko mysz, na dotyku nic się nie dzieje.
(function () {
    if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    const CARDS = '.card, .chart-card, .value-card, .stat-tile';
    let current = null, x = 0, y = 0, queued = false;

    function place() {
        queued = false;
        if (!current) return;
        const r = current.getBoundingClientRect();
        current.style.setProperty('--glow-x', (x - r.left) + 'px');
        current.style.setProperty('--glow-y', (y - r.top) + 'px');
    }
    function setCard(card) {
        if (card === current) return;
        if (current) current.classList.remove('has-glow');
        current = card;
        if (current) current.classList.add('has-glow');
    }
    document.addEventListener('pointermove', (e) => {
        if (e.pointerType !== 'mouse') return;
        setCard(e.target.closest ? e.target.closest(CARDS) : null);
        x = e.clientX; y = e.clientY;
        if (current && !queued) { queued = true; requestAnimationFrame(place); }
    }, { passive: true });
    document.documentElement.addEventListener('mouseleave', () => setCard(null));
})();
