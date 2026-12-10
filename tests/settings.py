"""Settings for the test suite: production settings with a throwaway secret."""

import os

os.environ.setdefault("SEEDSHELF_SECRET_KEY", "test-only-secret-key-not-for-production-use-0123456789")
os.environ.setdefault("SEEDSHELF_DEBUG", "0")

from seedshelf.settings import *  # noqa: F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
ALLOWED_HOSTS = ["testserver", "localhost"]
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
LOGGING = {"version": 1, "disable_existing_loggers": False}

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

STATIC_ROOT = Path(tempfile.mkdtemp(prefix="seedshelf-static-"))
