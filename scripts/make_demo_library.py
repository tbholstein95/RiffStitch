"""Create a small demo music library so you can try RiffStitch without your own files.

Generates a handful of short synthetic tracks (some with album art, some
without) using FFmpeg, then tags them in a fresh database.

Usage::

    python scripts/make_demo_library.py
    riffstitch --db demo-library/riffstitch-demo.db
"""

from __future__ import annotations

import argparse
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from riffstitch.db import TrackTagDB

# name, base frequency, pulse speed, cover colors (or None for no art), tags
DEMO_TRACKS = [
    ("Midnight Drive.mp3", 110, 1.5, ((20, 30, 70), (240, 90, 120)), ["synthwave", "night drive", "chill"]),
    ("Copper Canyon Blues.mp3", 196, 0.7, ((90, 40, 20), (250, 180, 120)), ["blues", "guitar", "slow burn"]),
    ("Neon Tide.mp3", 330, 2.5, ((60, 20, 80), (90, 200, 250)), ["synthwave", "upbeat"]),
    ("Forest Floor (Demo).mp3", 147, 0.4, None, ["acoustic", "chill", "demo"]),
    ("Glass Harbor.mp3", 262, 1.1, ((10, 60, 50), (250, 210, 90)), ["ambient", "chill", "piano"]),
    ("Static Bloom.mp3", 82, 3.0, ((15, 15, 20), (200, 200, 210)), ["lo-fi", "drums"]),
    ("Late Train Home.mp3", 220, 0.9, None, ["acoustic", "guitar", "night drive"]),
    ("Riverstone Sessions.mp3", 175, 1.8, ((30, 50, 40), (160, 220, 140)), ["live", "guitar"]),
]


def draw_cover(path: Path, dark: tuple[int, int, int], light: tuple[int, int, int], seed: int) -> None:
    rng = random.Random(seed)
    img = Image.new("RGB", (400, 400), dark)
    draw = ImageDraw.Draw(img)
    for radius in range(380, 0, -40):
        t = radius / 380
        color = tuple(int(dark[i] * t + light[i] * (1 - t)) for i in range(3))
        cx, cy = 200 + rng.randint(-50, 50), 200 + rng.randint(-50, 50)
        draw.ellipse([cx - radius / 2, cy - radius / 2, cx + radius / 2, cy + radius / 2], fill=color)
    img.save(path)


def make_track(ffmpeg: str, dest: Path, freq: int, pulse: float, cover: Path | None) -> None:
    audio = f"[0][1]amix=inputs=2,volume='0.4+0.6*abs(sin(t*{pulse}))':eval=frame[a]"  # pulsing tone + noise
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "anoisesrc=color=pink:duration=8:amplitude=0.5",
        "-f", "lavfi", "-i", f"sine=frequency={freq}:duration=8",
    ]  # fmt: skip
    if cover:
        cmd += ["-i", str(cover), "-filter_complex", audio, "-map", "[a]", "-map", "2"]
        cmd += ["-c:v", "png", "-disposition:v", "attached_pic", "-id3v2_version", "3"]
    else:
        cmd += ["-filter_complex", audio, "-map", "[a]"]
    subprocess.run([*cmd, str(dest)], check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="demo-library", help="folder for the demo tracks")
    parser.add_argument("--db", help="database file (default: <out>/riffstitch-demo.db)")
    args = parser.parse_args()

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("FFmpeg is needed to generate demo audio. See the README for setup.", file=sys.stderr)
        return 1

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    db_path = Path(args.db) if args.db else out / "riffstitch-demo.db"

    with tempfile.TemporaryDirectory() as tmp, TrackTagDB(db_path) as db:
        for i, (name, freq, pulse, colors, tags) in enumerate(DEMO_TRACKS):
            cover = None
            if colors:
                cover = Path(tmp) / f"cover{i}.png"
                draw_cover(cover, *colors, seed=i)
            make_track(ffmpeg, out / name, freq, pulse, cover)
            db.tag_track(out / name, tags)
            print(f"  {name:<28} {', '.join(tags)}")

    print(f'\nDemo library ready. Launch it with:\n  riffstitch --db "{db_path}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
