import os

os.environ.setdefault("SECRET_KEY", "test-secret-key")

from .settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",
    }
}

ELASTIC_APM = {**ELASTIC_APM, "ENABLED": False}
