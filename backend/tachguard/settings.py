import os
from pathlib import Path

from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-vz5j-9fk-phj=_&8e$6pwt=ys6f4w1e7=#g3f7nsq6$jv6z0i)'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = []


# Application definition

INSTALLED_APPS = [
    'guard.admin_config.TachGuardAdminConfig',    # the admin site, with 2FA and the dashboard (guard/admin_site.py)
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Two-factor authentication for the admin (order matters: two_factor before its plugins)
    'django_otp',
    'django_otp.plugins.otp_static',     # backup codes
    'django_otp.plugins.otp_totp',       # authenticator apps such as Google Authenticator
    'two_factor',
    'two_factor.plugins.phonenumber',    # codes sent by text message
    'phonenumber_field',
    'rest_framework',
    'corsheaders',
    'guard',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django_otp.middleware.OTPMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'tachguard.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],   # our admin and sign-in page designs
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'tachguard.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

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


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = 'static/'


# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration

MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
}

CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
]

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODELS = [
    os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
    "openai/gpt-oss-20b",
]
# ── Admin two-factor authentication ─────────────────────────────────────────
LOGIN_URL = 'two_factor:login'
LOGIN_REDIRECT_URL = '/admin/'
TWO_FACTOR_PATCH_ADMIN = False                   # guard/admin_site.py already handles the admin login
TWO_FACTOR_SMS_GATEWAY = 'guard.sms.SmsGateway'  # enables the "text message" method
PHONENUMBER_DEFAULT_REGION = 'KE'                # lets you type 0712 345 678 as well as +254712345678

# Which service sends the text messages: "console" (development: the code is printed in the
# terminal running the server) or "africastalking".
SMS_PROVIDER = os.environ.get("SMS_PROVIDER", "console")
AFRICASTALKING_USERNAME = os.environ.get("AFRICASTALKING_USERNAME", "")
AFRICASTALKING_API_KEY = os.environ.get("AFRICASTALKING_API_KEY", "")
AFRICASTALKING_SENDER_ID = os.environ.get("AFRICASTALKING_SENDER_ID", "")   # optional
AFRICASTALKING_SANDBOX = os.environ.get("AFRICASTALKING_SANDBOX", "false").lower() == "true"

# Keep visitors (and their private scans) on the same session for a month
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30

# How long data is kept. The Privacy Policy page states these numbers, so if you change them
# here, change them there too. Enforced by:  python manage.py purge_old_data  (run daily)
ANON_SCAN_RETENTION_DAYS = 30        # scans made without an account, never claimed by one
DOWNLOAD_LOG_RETENTION_DAYS = 365    # the download log

CSRF_TRUSTED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

# Largest file (or zip) that can be scanned. Keep the same number in Scan.jsx (MAX_FILE_MB).
MAX_UPLOAD_MB = 100
# Keep uploads up to the limit in memory so nothing is written to disk
FILE_UPLOAD_MAX_MEMORY_SIZE = (MAX_UPLOAD_MB + 1) * 1024 * 1024