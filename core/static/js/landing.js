// Przewijana historia na stronie startowej (przeniesione z base_landing.html).
document.addEventListener('DOMContentLoaded', () => {
    // Configuration & State
    const canvases = document.querySelectorAll('.inline-scrub-canvas');
    const storySections = document.querySelectorAll('.story-section');
    
    // Image object caching for canvases
    const scrubData = {};

    // 1. Initialize Canvases (Hydration & Pre-loading of first frame)
    canvases.forEach(canvas => {
        const folder = canvas.getAttribute('data-folder');
        const totalFrames = parseInt(canvas.getAttribute('data-frames'));
        const ctx = canvas.getContext('2d');
        
        scrubData[canvas.id] = {
            ctx: ctx,
            totalFrames: totalFrames,
            folder: folder,
            images: [] // Array of preloaded Image objects
        };

        // Preload just the first frame to establish dimensions
        const img = new Image();
        img.src = `/static/img/story/${folder}/frame_0000.webp`;
        img.onload = () => {
            canvas.width = img.width;
            canvas.height = img.height;
            ctx.drawImage(img, 0, 0);
        };
        scrubData[canvas.id].images[0] = img;
    });

    // 2. Intersection Observer (Hydration & Text Fade)
    const observerOptions = {
        root: null,
        rootMargin: '100% 0px 100% 0px', // Trigger hydration earlier
        threshold: 0
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            const canvas = entry.target.querySelector('.inline-scrub-canvas');
            if(entry.isIntersecting) {
                // Text fade in
                const wrapper = entry.target.querySelector('.sticky-wrapper');
                if(wrapper) wrapper.classList.add('showcase-active-text');

                // Hydration triggered (Staggered Loading)
                if(canvas && scrubData[canvas.id] && !scrubData[canvas.id].loading) {
                    scrubData[canvas.id].loading = true;
                    let folder = scrubData[canvas.id].folder;
                    let frames = scrubData[canvas.id].totalFrames;
                    
                    // Load in small batches to prevent main-thread locking
                    let i = 1;
                    const loadBatch = () => {
                        let batchLimit = Math.min(i + 15, frames);
                        for(; i < batchLimit; i++) {
                            let preImg = new Image();
                            preImg.src = `/static/img/story/${folder}/frame_${i.toString().padStart(4, '0')}.webp`;
                            scrubData[canvas.id].images[i] = preImg;
                        }
                        if(i < frames) {
                            window.requestIdleCallback ? window.requestIdleCallback(loadBatch) : setTimeout(loadBatch, 10);
                        }
                    };
                    loadBatch();
                }
            }
        });
    }, observerOptions);

    storySections.forEach(section => observer.observe(section));

    // 3. Scroll Scrubbing Logic (Optimized with requestAnimationFrame ticking)
    let ticking = false;

    const updateCanvases = () => {
        storySections.forEach(section => {
            const canvas = section.querySelector('.inline-scrub-canvas');
            if(!canvas) return;

            const rect = section.getBoundingClientRect();
            
            // The sticky wrapper sticks when rect.top <= 0
            // It unsticks when rect.bottom <= window.innerHeight
            const distanceScrolled = -rect.top;
            const totalScrollable = rect.height - window.innerHeight;

            // Only process sections that are actively being scrolled through
            if (distanceScrolled > -window.innerHeight && distanceScrolled < totalScrollable + window.innerHeight) {
                let scrollFraction = distanceScrolled / totalScrollable;
                scrollFraction = Math.max(0, Math.min(1, scrollFraction));

                const data = scrubData[canvas.id];
                const frameIndex = Math.min(
                    data.totalFrames - 1,
                    Math.floor(scrollFraction * data.totalFrames)
                );

                // Draw the preloaded frame if available
                if(data.images[frameIndex] && data.images[frameIndex].complete) {
                    data.ctx.drawImage(data.images[frameIndex], 0, 0);
                }
            }
        });
        ticking = false;
    };

    window.addEventListener('scroll', () => {
        if (!ticking) {
            window.requestAnimationFrame(updateCanvases);
            ticking = true;
        }
    }, { passive: true }); // Passive listener for better scroll performance
});

// Zapobiega błędom 403 CSRF na telefonach (iOS Safari / Android Chrome)
// gdy karta była uśpiona w pamięci podręcznej (bfcache) i wznowiona ze starym tokenem
window.addEventListener('pageshow', function (event) {
    if (event.persisted) {
        window.location.reload();
    }
});
