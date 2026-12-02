"""Thumbnail images for tracks.

For each track RiffStitch tries, in order:

1. the album art embedded in the file (extracted with FFmpeg),
2. a waveform picture of the audio (also FFmpeg),
3. a generated placeholder with a music-note icon (Pillow only).

Results are written as PNGs to a disk cache keyed on the file's path, size and
modification time, so each track is only processed once. FFmpeg is optional:
without it every track gets the placeholder.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from riffstitch.paths import user_cache_dir

FFMPEG_ENV_VAR = "RIFFSTITCH_FFMPEG"
THUMB_SIZE = (160, 160)
_CACHE_VERSION = "1"
_FFMPEG_TIMEOUT_SECONDS = 30
# Only read the first few minutes when drawing a waveform so long mixes stay fast.
_WAVEFORM_MAX_SECONDS = 300

BACKGROUND = (31, 34, 51)
ACCENT = (245, 158, 11)
MISSING = (120, 52, 60)


def find_ffmpeg(explicit: str | None = None) -> str | None:
    """Locate the ffmpeg executable.

    Checks, in order: ``explicit``, the ``RIFFSTITCH_FFMPEG`` environment
    variable (handy if FFmpeg isn't on your PATH), then the PATH itself.
    """
    for candidate in (explicit, os.environ.get(FFMPEG_ENV_VAR)):
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return shutil.which("ffmpeg")


class ThumbnailMaker:
    """Creates and caches thumbnail PNGs for audio files."""

    def __init__(
        self,
        cache_dir: str | os.PathLike[str] | None = None,
        ffmpeg: str | None = None,
        size: tuple[int, int] = THUMB_SIZE,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir else user_cache_dir() / "thumbnails"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ffmpeg = find_ffmpeg(ffmpeg)
        self.size = size

    @property
    def has_ffmpeg(self) -> bool:
        return self.ffmpeg is not None

    def thumbnail_for(self, audio_path: str | os.PathLike[str]) -> Path:
        """Return the path of a PNG thumbnail for the track, creating it if needed."""
        source = Path(audio_path)
        if not source.is_file():
            return self.placeholder(missing=True)

        dest = self.cache_dir / f"{self._cache_key(source)}.png"
        if dest.exists():
            return dest

        if self.ffmpeg and (self._extract_cover_art(source, dest) or self._draw_waveform(source, dest)):
            return dest
        return self.placeholder(missing=False)

    def clear_cache(self) -> None:
        for png in self.cache_dir.glob("*.png"):
            png.unlink(missing_ok=True)

    # -- strategies --------------------------------------------------------

    def _extract_cover_art(self, source: Path, dest: Path) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "cover.png"
            ok = self._run_ffmpeg(["-i", str(source), "-map", "0:v:0", "-frames:v", "1", str(raw)])
            if not ok or not raw.exists():
                return False
            try:
                with Image.open(raw) as img:
                    fitted = ImageOps.fit(img.convert("RGB"), self.size, Image.Resampling.LANCZOS)
            except OSError:
                return False
        _save_atomically(fitted, dest)
        return True

    def _draw_waveform(self, source: Path, dest: Path) -> bool:
        width, height = self.size
        wave_h = int(height * 0.6)
        color = "#{:02x}{:02x}{:02x}".format(*ACCENT)
        base_filter = f"aformat=channel_layouts=mono,showwavespic=s={width}x{wave_h}:colors={color}"
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "wave.png"
            # "draw=full:filter=peak" looks much better but needs FFmpeg 5+,
            # so fall back to the basic waveform on older builds.
            for extra in (":draw=full:filter=peak", ""):
                ok = self._run_ffmpeg(
                    [
                        "-t", str(_WAVEFORM_MAX_SECONDS),
                        "-i", str(source),
                        "-filter_complex", base_filter + extra,
                        "-frames:v", "1",
                        str(raw),
                    ]
                )  # fmt: skip
                if ok and raw.exists():
                    break
            else:
                return False
            try:
                with Image.open(raw) as wave:
                    wave = wave.convert("RGBA")
                    canvas = Image.new("RGBA", self.size, (*BACKGROUND, 255))
                    canvas.alpha_composite(wave, (0, (height - wave_h) // 2))
            except OSError:
                return False
        _save_atomically(canvas.convert("RGB"), dest)
        return True

    def placeholder(self, missing: bool = False) -> Path:
        name = "placeholder-missing" if missing else "placeholder"
        dest = self.cache_dir / f"{name}-{self.size[0]}x{self.size[1]}-v{_CACHE_VERSION}.png"
        if not dest.exists():
            _save_atomically(draw_placeholder(self.size, missing=missing), dest)
        return dest

    # -- helpers -----------------------------------------------------------

    def _cache_key(self, source: Path) -> str:
        stat = source.stat()
        raw = "|".join(
            [
                _CACHE_VERSION,
                str(source.resolve()),
                str(stat.st_size),
                str(stat.st_mtime_ns),
                f"{self.size[0]}x{self.size[1]}",
            ]
        )
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def _run_ffmpeg(self, args: list[str]) -> bool:
        assert self.ffmpeg
        cmd = [self.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args]
        kwargs: dict[str, object] = {}
        if sys.platform == "win32":
            # Stop a console window flashing up for every thumbnail.
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
        try:
            result = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=_FFMPEG_TIMEOUT_SECONDS,
                check=False,
                **kwargs,  # type: ignore[arg-type]
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        return result.returncode == 0


def _save_atomically(img: Image.Image, dest: Path) -> None:
    """Write to a temp file then rename, so other threads never read half a PNG."""
    fd, tmp_name = tempfile.mkstemp(suffix=".png", dir=dest.parent)
    os.close(fd)
    try:
        img.save(tmp_name, format="PNG")
        os.replace(tmp_name, dest)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def draw_placeholder(size: tuple[int, int] = THUMB_SIZE, missing: bool = False) -> Image.Image:
    """Draw a simple music-note tile. Uses shapes only, so no fonts are needed."""
    width, height = size
    img = Image.new("RGB", size, MISSING if missing else BACKGROUND)
    draw = ImageDraw.Draw(img)

    unit = min(width, height) / 10
    cx, cy = width / 2, height / 2
    head_w, head_h = unit * 1.6, unit * 1.2
    color = (235, 235, 240) if missing else ACCENT

    # Two beamed eighth notes.
    left_x, right_x = cx - unit * 1.9, cx + unit * 1.3
    base_y = cy + unit * 1.6
    for x in (left_x, right_x):
        draw.ellipse([x - head_w / 2, base_y - head_h / 2, x + head_w / 2, base_y + head_h / 2], fill=color)
        stem_x = x + head_w / 2 - unit * 0.12
        draw.rectangle([stem_x - unit * 0.28, base_y - unit * 3.6, stem_x, base_y], fill=color)
    beam_left = left_x + head_w / 2 - unit * 0.4
    beam_right = right_x + head_w / 2 - unit * 0.12
    draw.polygon(
        [
            (beam_left, base_y - unit * 3.6),
            (beam_right, base_y - unit * 3.9),
            (beam_right, base_y - unit * 3.1),
            (beam_left, base_y - unit * 2.8),
        ],
        fill=color,
    )

    if missing:
        # A diagonal strike-through to signal the file is gone.
        draw.line(
            [unit * 2, unit * 2, width - unit * 2, height - unit * 2],
            fill=color,
            width=max(2, int(unit * 0.4)),
        )
    return img
