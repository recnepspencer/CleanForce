from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "development-only-secret-key")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [host for host in os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",") if host]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "backend_platform.apps.BackendPlatformConfig",
    "cleanforce_identity.apps.CleanForceIdentityConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "backend_platform.middleware.api_key_authentication.ApiKeyAuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": os.getenv("DJANGO_DB_ENGINE", "django.db.backends.sqlite3"),
        "NAME": os.getenv("DJANGO_DB_NAME", str(BASE_DIR / "platform.sqlite3")),
        "USER": os.getenv("DJANGO_DB_USER", ""),
        "PASSWORD": os.getenv("DJANGO_DB_PASSWORD", ""),
        "HOST": os.getenv("DJANGO_DB_HOST", ""),
        "PORT": os.getenv("DJANGO_DB_PORT", ""),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("TZ", "UTC")
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_NAME = os.getenv("DJANGO_SESSION_COOKIE_NAME", "platform_sessionid")
SESSION_COOKIE_AGE = int(os.getenv("DJANGO_SESSION_COOKIE_AGE", str(12 * 60 * 60)))

IDENTITY_PROVIDER_KEY = os.getenv("IDENTITY_PROVIDER_KEY", "")
IDENTITY_PROVIDER_PROTOCOL = os.getenv("IDENTITY_PROVIDER_PROTOCOL", "saml")
IDENTITY_PROVIDER_RUNTIME_MODE = os.getenv("IDENTITY_PROVIDER_RUNTIME_MODE", "disabled")
IDENTITY_PROVIDER_PUBLIC_BASE_URL = os.getenv("IDENTITY_PROVIDER_PUBLIC_BASE_URL", "")
IDENTITY_PROVIDER_BASE_URL = os.getenv("IDENTITY_PROVIDER_BASE_URL", "")
IDENTITY_PROVIDER_SERVICE_NAME = os.getenv(
    "IDENTITY_PROVIDER_SERVICE_NAME", "External identity provider"
)

IDENTITY_PROVIDER_SAML_PUBLIC_BASE_URL = os.getenv("IDENTITY_PROVIDER_SAML_PUBLIC_BASE_URL", "")
IDENTITY_PROVIDER_SAML_ENTITY_ID = os.getenv("IDENTITY_PROVIDER_SAML_ENTITY_ID", "")
IDENTITY_PROVIDER_SAML_ACS_PATH = os.getenv("IDENTITY_PROVIDER_SAML_ACS_PATH", "/api/auth/saml/acs")
IDENTITY_PROVIDER_SAML_SLS_PATH = os.getenv("IDENTITY_PROVIDER_SAML_SLS_PATH", "/api/auth/saml/sls")
IDENTITY_PROVIDER_SAML_METADATA_PATH = os.getenv(
    "IDENTITY_PROVIDER_SAML_METADATA_PATH", "/api/auth/saml/metadata"
)
IDENTITY_PROVIDER_SAML_IDP_ENTITY_ID = os.getenv("IDENTITY_PROVIDER_SAML_IDP_ENTITY_ID", "")
IDENTITY_PROVIDER_SAML_IDP_SSO_URL = os.getenv("IDENTITY_PROVIDER_SAML_IDP_SSO_URL", "")
IDENTITY_PROVIDER_SAML_IDP_SLO_URL = os.getenv("IDENTITY_PROVIDER_SAML_IDP_SLO_URL", "")
IDENTITY_PROVIDER_SAML_IDP_X509CERT = os.getenv("IDENTITY_PROVIDER_SAML_IDP_X509CERT", "")
IDENTITY_PROVIDER_SAML_SP_X509CERT = os.getenv("IDENTITY_PROVIDER_SAML_SP_X509CERT", "")
IDENTITY_PROVIDER_SAML_SP_PRIVATE_KEY = os.getenv("IDENTITY_PROVIDER_SAML_SP_PRIVATE_KEY", "")
IDENTITY_PROVIDER_SAML_ENABLE_SLO = os.getenv("IDENTITY_PROVIDER_SAML_ENABLE_SLO", "0") == "1"
IDENTITY_PROVIDER_SAML_EMAIL_ATTRIBUTE = os.getenv(
    "IDENTITY_PROVIDER_SAML_EMAIL_ATTRIBUTE", "email"
)
IDENTITY_PROVIDER_SAML_NAME_ATTRIBUTE = os.getenv("IDENTITY_PROVIDER_SAML_NAME_ATTRIBUTE", "name")
IDENTITY_PROVIDER_ADAPTER = os.getenv("IDENTITY_PROVIDER_ADAPTER", "")
IDENTITY_IMPERSONATION_AUTHORIZER = os.getenv("IDENTITY_IMPERSONATION_AUTHORIZER", "")

PLATFORM_ALLOWED_RETURN_ORIGINS = tuple(
    origin.strip()
    for origin in os.getenv("PLATFORM_ALLOWED_RETURN_ORIGINS", "").split(",")
    if origin.strip()
)
PLATFORM_DEFAULT_RETURN_URL = os.getenv("PLATFORM_DEFAULT_RETURN_URL", "/")
PLATFORM_DIRECT_HTTP_ROUTING = os.getenv("PLATFORM_DIRECT_HTTP_ROUTING", "0") == "1"
PLATFORM_PUBLIC_BASE_URL = os.getenv("PLATFORM_PUBLIC_BASE_URL", "")
PLATFORM_PASSWORD_RESET_URL = os.getenv("PLATFORM_PASSWORD_RESET_URL", "/reset-password")
PLATFORM_PASSWORD_RESET_TIMEOUT = int(os.getenv("PLATFORM_PASSWORD_RESET_TIMEOUT", str(60 * 60)))
PLATFORM_API_KEY_RESOLVER = os.getenv("PLATFORM_API_KEY_RESOLVER", "")
PLATFORM_HTTP_API_FACTORY = os.getenv("PLATFORM_HTTP_API_FACTORY", "")

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "no-reply@example.invalid")
