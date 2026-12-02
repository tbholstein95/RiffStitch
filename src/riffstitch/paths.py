"""Where RiffStitch keeps its database and thumbnail cache on each platform."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "RiffStitch"
DB_ENV_VAR = "RIFFSTITCH_DB"


def user_data_dir() -> Path:
    """Per-user folder for the database (e.g. ``%APPDATA%\\RiffStitch``)."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / APP_NAME.lower()


def user_cache_dir() -> Path:
    """Per-user folder for generated thumbnails, safe to delete at any time."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / APP_NAME / "Cache"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / APP_NAME
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / APP_NAME.lower()


def default_db_path() -> Path:
    """The database file to use when none is given on the command line.

    Set the ``RIFFSTITCH_DB`` environment variable to point somewhere else.
    """
    override = os.environ.get(DB_ENV_VAR)
    if override:
        return Path(override).expanduser()
    return user_data_dir() / "riffstitch.db"
