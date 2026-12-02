from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from riffstitch.thumbnails import THUMB_SIZE, ThumbnailMaker, draw_placeholder, find_ffmpeg
from tests.conftest import make_tone, requires_ffmpeg


@pytest.fixture
def no_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ThumbnailMaker:
    monkeypatch.setenv("PATH", "")
    monkeypatch.delenv("RIFFSTITCH_FFMPEG", raising=False)
    return ThumbnailMaker(cache_dir=tmp_path / "cache")


def test_draw_placeholder_size() -> None:
    assert draw_placeholder().size == THUMB_SIZE
    assert draw_placeholder((64, 48), missing=True).size == (64, 48)


def test_missing_file_gets_missing_placeholder(no_ffmpeg: ThumbnailMaker, tmp_path: Path) -> None:
    thumb = no_ffmpeg.thumbnail_for(tmp_path / "gone.mp3")
    assert "missing" in thumb.name
    assert Image.open(thumb).size == THUMB_SIZE


def test_without_ffmpeg_uses_placeholder(no_ffmpeg: ThumbnailMaker, music_dir: Path) -> None:
    assert not no_ffmpeg.has_ffmpeg
    thumb = no_ffmpeg.thumbnail_for(music_dir / "Neon Tide.mp3")
    assert thumb.name.startswith("placeholder-")


def test_env_var_points_at_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = tmp_path / "ffmpeg.exe"
    fake.write_bytes(b"")
    monkeypatch.setenv("RIFFSTITCH_FFMPEG", str(fake))
    assert find_ffmpeg() == str(fake)


@requires_ffmpeg
def test_embedded_cover_art_is_used(tmp_path: Path) -> None:
    cover = tmp_path / "cover.png"
    Image.new("RGB", (300, 200), (255, 0, 0)).save(cover)
    song = make_tone(tmp_path / "with-art.mp3", cover=cover)

    maker = ThumbnailMaker(cache_dir=tmp_path / "cache")
    thumb = maker.thumbnail_for(song)
    img = Image.open(thumb).convert("RGB")
    assert img.size == THUMB_SIZE
    r, g, b = img.getpixel((80, 80))
    assert r > 200 and g < 60 and b < 60  # it's the red cover, cropped to a square


@requires_ffmpeg
def test_waveform_when_no_cover_art(tmp_path: Path) -> None:
    song = make_tone(tmp_path / "plain.mp3")
    maker = ThumbnailMaker(cache_dir=tmp_path / "cache")
    thumb = maker.thumbnail_for(song)
    assert not thumb.name.startswith("placeholder")
    colors = Image.open(thumb).convert("RGB").getcolors(maxcolors=100_000)
    assert colors is not None and len(colors) > 1  # not a blank tile


@requires_ffmpeg
def test_thumbnails_are_cached(tmp_path: Path) -> None:
    song = make_tone(tmp_path / "plain.mp3")
    maker = ThumbnailMaker(cache_dir=tmp_path / "cache")
    first = maker.thumbnail_for(song)
    mtime = first.stat().st_mtime_ns
    assert maker.thumbnail_for(song) == first
    assert first.stat().st_mtime_ns == mtime

    maker.clear_cache()
    assert not first.exists()


@requires_ffmpeg
def test_unreadable_audio_falls_back_to_placeholder(tmp_path: Path) -> None:
    junk = tmp_path / "junk.mp3"
    junk.write_bytes(b"definitely not audio")
    maker = ThumbnailMaker(cache_dir=tmp_path / "cache")
    assert maker.thumbnail_for(junk).name.startswith("placeholder-")
