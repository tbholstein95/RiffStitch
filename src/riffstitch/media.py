"""Audio file detection and opening tracks in the system's default player."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

AUDIO_EXTENSIONS = frozenset(
    {
        ".aac",
        ".aif",
        ".aiff",
        ".alac",
        ".ape",
        ".flac",
        ".m4a",
        ".mka",
        ".mp3",
        ".oga",
        ".ogg",
        ".opus",
        ".wav",
        ".wma",
        ".wv",
    }
)

AUDIO_FILETYPES = [
    ("Audio files", " ".join(f"*{ext}" for ext in sorted(AUDIO_EXTENSIONS))),
    ("All files", "*.*"),
]


def is_audio_file(path: str | os.PathLike[str]) -> bool:
    """True if the path has a known audio file extension."""
    return Path(path).suffix.lower() in AUDIO_EXTENSIONS


def open_with_default_app(path: str | os.PathLike[str]) -> None:
    """Open a track in whatever app the OS uses for that file type (VLC, etc.).

    Raises ``FileNotFoundError`` if the file no longer exists.
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Track not found: {target}")

    if sys.platform == "win32":
        os.startfile(target)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])
