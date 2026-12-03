// Zgoda na cookies + Consent Mode (przeniesione z includes/cookie_banner.html).
(function() {
    var STORAGE_KEY = 'ike_cookie_consent_v1';

    function readConsent() {
        try {
            var raw = localStorage.getItem(STORAGE_KEY);
            if (raw) return JSON.parse(raw);
        } catch (e) {}
        try {
            var match = document.cookie.match(/(?:^|; )ike_cookie_consent_v1=([^;]*)/);
            if (match) return JSON.parse(decodeURIComponent(match[1]));
        } catch (e) {}
        return null;
    }

    function writeConsent(prefs) {
        var serialized = JSON.stringify(prefs);
        try {
            localStorage.setItem(STORAGE_KEY, serialized);
        } catch (e) {}
        try {
            var maxAge = 60 * 60 * 24 * 180; // 180 days
            var secureAttr = window.location.protocol === 'https:' ? '; Secure' : '';
            document.cookie = STORAGE_KEY + '=' + encodeURIComponent(serialized) + '; Path=/; Max-Age=' + maxAge + '; SameSite=Lax' + secureAttr;
        } catch (e) {}
    }

    function clearAnalyticsCookies() {
        var cookies = document.cookie ? document.cookie.split(';') : [];
        var hostParts = window.location.hostname.split('.');
        var domains = [window.location.hostname];
        if (hostParts.length >= 2) {
            domains.push('.' + hostParts.slice(-2).join('.'));
        }
        if (hostParts.length >= 3) {
            domains.push('.' + hostParts.join('.'));
        }
        cookies.forEach(function(cookie) {
            var eqPos = cookie.indexOf('=');
            var name = (eqPos > -1 ? cookie.substr(0, eqPos) : cookie).trim();
            if (/^(_ga|_gid|_gat|_gcl_)/.test(name)) {
                document.cookie = name + '=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT';
                domains.forEach(function(domain) {
                    document.cookie = name + '=; Path=/; Domain=' + domain + '; Expires=Thu, 01 Jan 1970 00:00:00 GMT';
                });
            }
        });
    }

    function applyConsent(analyticsGranted) {
        var prefs = {
            version: 1,
            necessary: true,
            analytics: !!analyticsGranted,
            updatedAt: new Date().toISOString()
        };
        writeConsent(prefs);

        window.dataLayer = window.dataLayer || [];
        if (typeof window.gtag !== 'function') {
            window.gtag = function() { window.dataLayer.push(arguments); };
        }
        window.gtag('consent', 'update', {
            'ad_storage': 'denied',
            'ad_user_data': 'denied',
            'ad_personalization': 'denied',
            'analytics_storage': prefs.analytics ? 'granted' : 'denied',
            'functionality_storage': 'granted',
            'security_storage': 'granted'
        });
        window.dataLayer.push({
            'event': 'cookie_consent_update',
            'consent_analytics': prefs.analytics
        });

        if (!prefs.analytics) {
            clearAnalyticsCookies();
        }

        var banner = document.getElementById('cookie-consent-banner');
        if (banner) banner.classList.add('d-none');

        var modalEl = document.getElementById('cookieSettingsModal');
        if (modalEl && window.bootstrap) {
            var modalInst = window.bootstrap.Modal.getInstance(modalEl);
            if (modalInst) modalInst.hide();
        }
    }

    window.openCookieSettings = function() {
        var current = readConsent();
        var toggle = document.getElementById('cookieAnalyticsToggle');
        if (toggle) {
            toggle.checked = !!(current && current.analytics === true);
        }
        var modalEl = document.getElementById('cookieSettingsModal');
        if (modalEl && window.bootstrap) {
            var modalInst = window.bootstrap.Modal.getOrCreateInstance(modalEl);
            modalInst.show();
        }
    };

    document.addEventListener('DOMContentLoaded', function() {
        var saved = readConsent();
        var banner = document.getElementById('cookie-consent-banner');
        if (!saved && banner) {
            banner.classList.remove('d-none');
        }

        var btnAccept = document.getElementById('cookie-btn-accept');
        var btnReject = document.getElementById('cookie-btn-reject');
        var btnCustomize = document.getElementById('cookie-btn-customize');
        var modalAccept = document.getElementById('cookie-modal-accept');
        var modalReject = document.getElementById('cookie-modal-reject');
        var modalSave = document.getElementById('cookie-modal-save');

        if (btnAccept) btnAccept.addEventListener('click', function() { applyConsent(true); });
        if (btnReject) btnReject.addEventListener('click', function() { applyConsent(false); });
        if (btnCustomize) btnCustomize.addEventListener('click', function() { window.openCookieSettings(); });
        if (modalAccept) modalAccept.addEventListener('click', function() { applyConsent(true); });
        if (modalReject) modalReject.addEventListener('click', function() { applyConsent(false); });
        if (modalSave) {
            modalSave.addEventListener('click', function() {
                var toggle = document.getElementById('cookieAnalyticsToggle');
                applyConsent(!!(toggle && toggle.checked));
            });
        }
    });
})();
