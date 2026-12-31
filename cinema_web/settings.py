"""Settings of the web app. Secrets come from environment variables, never from the code."""
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent
GUI_DIR = WEB_DIR.parent / "cinema_gui"
if str(GUI_DIR) not in sys.path:
    sys.path.insert(0, str(GUI_DIR))        # makes the "cinema" package of the desktop app importable

PAKISTAN = timezone(timedelta(hours=5))     # a server usually runs on UTC
LOCAL_ADMIN_PASSWORD = "admin123"           # only for running on your own computer


def pakistan_now() -> datetime:
    """The local time of the cinema, in the plain form that the services use."""
    return datetime.now(PAKISTAN).replace(tzinfo=None)


def load_settings() -> dict:
    """Read the settings. On Render both secrets must be set, or the app refuses to start."""
    online = bool(os.environ.get("RENDER"))
    secret_key, admin_password = os.environ.get("SECRET_KEY"), os.environ.get("ADMIN_PASSWORD")
    if online and not (secret_key and admin_password):
        raise RuntimeError("Set SECRET_KEY and ADMIN_PASSWORD in the Render environment settings.")
    return {
        "SECRET_KEY": secret_key or secrets.token_hex(32),
        "ADMIN_PASSWORD": admin_password or LOCAL_ADMIN_PASSWORD,
        "DATABASE": os.environ.get("CINEMA_DB", str(WEB_DIR / "web.db")),
        "CLOCK": pakistan_now,
        "BEHIND_CLOUDFLARE": online,        # only then can its address header be trusted
        "SESSION_COOKIE_SECURE": online,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "MAX_CONTENT_LENGTH": 64 * 1024,
    }
