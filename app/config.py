"""Settings from .env, and the few business constants."""
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")  # does not override variables that are already set

SLOTS = ["09-11", "11-13", "14-16", "16-18"]
MAX_RETRIES = 2  # extra tries after a wrong key or an unanswered call


def setting(name: str, default: str = "") -> str:
    return os.getenv(name) or default


def flag(name: str) -> bool:
    return setting(name).lower() in ("1", "true", "yes")


def tomorrow() -> date:
    # The business runs on India time, wherever this program runs.
    return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
