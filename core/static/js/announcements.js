// Kolejka ogłoszeń z maskotką (przeniesione z base.html).
// Token CSRF: atrybut data-csrf-token na #announcement-mascot-wrapper.
(function() {
    const queue = document.getElementById('announcement-queue');
    const wrapper = document.getElementById('announcement-mascot-wrapper');
    const bubbleBody = document.getElementById('announcement-bubble-body');
    const dismissBtn = document.getElementById('announcement-dismiss-btn');
    if (!queue || !wrapper) return;
    const csrfToken = wrapper.dataset.csrfToken;

    let pending = Array.from(queue.children);
    let currentIndex = 0;

    function showNext() {
        if (currentIndex >= pending.length) {
            wrapper.remove();
            queue.remove();
            return;
        }

        const currentDiv = pending[currentIndex];
        const id = currentDiv.getAttribute('data-id');
        bubbleBody.innerHTML = currentDiv.innerHTML;

        dismissBtn.onclick = function() {
            dismissMascot(id);
        };

        // Trigger peep-in and pop-in by removing 'exiting' class
        wrapper.classList.remove('exiting');
    }

    function dismissMascot(id) {
        fetch(`/dashboard/api/announcement/${id}/dismiss/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken,
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                wrapper.classList.add('exiting');
                currentIndex++;
                // Wait for exit animation to complete before peeping back in
                setTimeout(showNext, 500);
            }
        });
    }

    // Initial Load
    if (pending.length > 0) {
        setTimeout(showNext, 400);
    }
})();
