from __future__ import annotations

import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from riffstitch.db import TrackTagDB


@pytest.fixture
def db(tmp_path: Path) -> Iterator[TrackTagDB]:
    with TrackTagDB(tmp_path / "test.db") as database:
        yield database


@pytest.fixture
def music_dir(tmp_path: Path) -> Path:
    """A folder of empty 'audio' files. The database never reads file contents."""
    folder = tmp_path / "music"
    folder.mkdir()
    for name in ("Midnight Drive.mp3", "Copper Canyon.flac", "Neon Tide.mp3", "Glass Harbor.wav"):
        (folder / name).write_bytes(b"")
    return folder


requires_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")


def make_tone(path: Path, seconds: float = 2.0, cover: Path | None = None) -> Path:
    """Use FFmpeg to write a short test tone, optionally with embedded album art."""
    tone = ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *tone]
    if cover is not None:
        cmd += ["-i", str(cover), "-map", "0", "-map", "1", "-c:v", "png", "-disposition:v", "attached_pic"]
        cmd += ["-id3v2_version", "3"]
    subprocess.run([*cmd, str(path)], check=True)
    return path
