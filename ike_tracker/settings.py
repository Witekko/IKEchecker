"""
Django settings for ike_tracker project.
Updated for Production (Render + Neon.tech)
"""

from pathlib import Path
import os
import dj_database_url
from dotenv import load_dotenv
from django.contrib.messages import constants as message_constants
from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

# Wczytaj zmienne z pliku .env
load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# --- SECURITY CONFIGURATION ---

# Debug: True tylko jeśli w .env jest wpisane 'True'
DEBUG = os.environ.get('DEBUG', 'False') == 'True'

# Klucz pobieramy z .env. Bez niego produkcja (DEBUG=False) się nie uruchomi;
# lokalnie (DEBUG=True) generujemy losowy klucz deweloperski na czas działania procesu.
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY environment variable is required when DEBUG is False.")
    SECRET_KEY = get_random_secret_key()

# Hosty: Rozdzielamy przecinkami z .env, domyślnie dodajemy domeny lokalne oraz produkcyjne
ALLOWED_HOSTS = os.environ.get(
    'ALLOWED_HOSTS', 
    'localhost,127.0.0.1,ike-tracker.onrender.com,ike-tracker.wkinfo.xyz'
).split(',')


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'django.contrib.sites',  # Wymagane przez django-allauth
    'core',
    
    # --- SSO OAUTH (GOOGLE) ---
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # <--- WAŻNE: Obsługa plików statycznych na produkcji
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',  # Wymagane przez django-allauth
]

ROOT_URLCONF = 'ike_tracker.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.active_announcement',
            ],
        },
    },
]

WSGI_APPLICATION = 'ike_tracker.wsgi.application'


# --- DATABASE CONFIGURATION ---
# Hybryda: Domyślnie SQLite, ale jeśli Render poda DATABASE_URL, przełączamy na PostgreSQL

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Nadpisz, jeśli zdefiniowano DATABASE_URL (np. z Neon.tech na Renderze)
database_url = os.environ.get('DATABASE_URL')
if database_url:
    DATABASES['default'] = dj_database_url.parse(database_url, conn_max_age=600, conn_health_checks=True)


# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# --- PASSWORD HASHING ---
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
]


# Internationalization

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# --- STATIC FILES (CSS, JavaScript, Images) ---
# Konfiguracja dla Whitenoise (niezbędna na Renderze)

STATIC_URL = 'static/'

# Gdzie szukać plików statycznych w projekcie (Twój folder static)
#STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]

# Gdzie zbierać pliki do publikacji (tworzone przez collectstatic)
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Produkcja: WhiteNoise kompresuje pliki i dodaje skrót treści do nazwy (długi cache w przeglądarce).
# Wymaga collectstatic; brakujący plik w {% static %} to wtedy błąd, dlatego pilnuje tego test.
# Lokalnie (DEBUG=True) zwykłe pliki, bez collectstatic.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage' if DEBUG
            else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}


# --- KOMUNIKATY ---
# Szablon składa klasę "alert-<tag>"; w Bootstrapie błąd nazywa się "danger".
MESSAGE_TAGS = {message_constants.ERROR: 'danger'}


# --- LOGIN / LOGOUT REDIRECTS ---
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'
LOGIN_URL = 'login'

# --- LOGGING CONFIGURATION ---
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
        # Na produkcji pliki logów często nie działają dobrze (system plików jest ulotny),
        # więc polegamy głównie na konsoli (stdout), którą Render przechwytuje.
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': True,
        },
        'core': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}

# --- DEFAULT CURRENCY RATES ---
DEFAULT_CURRENCY_RATES = {
    'EUR': 4.30,
    'USD': 4.00,
    'GBP': 5.20,
    'JPY': 2.60,
    'AUD': 2.60
}

# Proxy SSL header - Render terminates SSL at reverse proxy level.
# Setting this unconditionally ensures Django always knows when a request arrived via HTTPS,
# preventing CSRF 403 origin mismatches between HTTP and HTTPS.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Fix dla CSRF - pozwala na przesyłanie formularzy z domen onrender.com oraz wkinfo.xyz
csrf_env = os.environ.get('CSRF_TRUSTED_ORIGINS', '')
if csrf_env:
    CSRF_TRUSTED_ORIGINS = [orig.strip() for orig in csrf_env.split(',') if orig.strip()]
else:
    # Tylko własne domeny i tylko HTTPS. Bez wildcardów: '*.onrender.com' obejmowałby
    # aplikacje innych osób na Renderze. Localhost nie jest potrzebny (same-origin działa bez wpisu).
    CSRF_TRUSTED_ORIGINS = [
        'https://ike-tracker.onrender.com',
        'https://ike-tracker.wkinfo.xyz',
    ]

# --- SECURITY HEADERS & COOKIES (PRODUCTION) ---
if not DEBUG:
    SESSION_COOKIE_SECURE = True 
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_SSL_REDIRECT = True
    
    # HTTP Strict Transport Security (HSTS)
    SECURE_HSTS_SECONDS = 31536000 # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True


# --- ALLAUTH & SSO GOOGLE AUTHENTICATION ---
SITE_ID = 1

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'APP': {
            'client_id': os.environ.get('GOOGLE_CLIENT_ID', ''),
            'secret': os.environ.get('GOOGLE_CLIENT_SECRET', ''),
            'key': ''
        },
        'SCOPE': [
            'profile',
            'email',
        ],
        'AUTH_PARAMS': {
            'access_type': 'online',
        }
    }
}

ACCOUNT_LOGIN_METHODS = {'email'}
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*', 'password2*']
ACCOUNT_EMAIL_VERIFICATION = 'none'
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_LOGIN_ON_GET = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
# Łączenie konta Google z istniejącym kontem o tym samym e-mailu robi allauth (EMAIL_AUTHENTICATION).
# Jeśli e-mail lokalnego konta nie był zweryfikowany, allauth usuwa jego hasło (wipe_password),
# więc ktoś, kto założył konto na cudzy e-mail, traci do niego dostęp.
# Nie nadpisywać tego własnym pre_social_login, bo omija się to zabezpieczenie.

# --- SECURITY HARDENING (ALL ENVIRONMENTS) ---
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
# 'strict-origin-when-cross-origin' preserves Referer within HTTPS, preventing mobile 403 CSRF drops
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
X_FRAME_OPTIONS = 'DENY'

# --- SESSION SETTINGS ---
# Explicitly set to 14 days (Django default). Was previously implicit.
SESSION_COOKIE_AGE = 1209600  # 14 days in seconds
# Always save the session on every request to prevent stale-session 403s.
# This ensures the session expiry is refreshed on each visit.
SESSION_SAVE_EVERY_REQUEST = True