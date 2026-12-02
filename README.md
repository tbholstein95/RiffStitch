# RiffStitch

[![CI](https://github.com/tbholstein95/RiffStitch/actions/workflows/ci.yml/badge.svg)](https://github.com/tbholstein95/RiffStitch/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Tag the music on your computer, then find it again by tag.**

RiffStitch is a desktop app for organizing a local music library with free-form tags like
`chill`, `guitar` or `night drive`. A track can have any number of tags, and you can search
for tracks that have *all* or *any* of the tags you pick. Results show album art (or a
waveform when there's none), and one click plays the track in your usual music player.

Everything is stored in a single SQLite file, so you can also open your library in
[DB Browser for SQLite](https://sqlitebrowser.org/) and query it directly.

![Searching the library by tag](docs/screenshots/search.png)

## Features

- **Drag and drop tagging.** Drop one track to edit its tags, or several to tag them all at once.
- **Three ways to enter tags:** type with autocomplete, pick from a drop-down of existing tags, or tick quick-select checkboxes.
- **AND / OR search** across any number of tags, with a drop-down of existing tags.
- **Visual results:** embedded album art, or a waveform for tracks without art, rendered on background threads and cached on disk.
- **Play** any track in your default player (VLC, Windows Media Player, etc.).
- **Tag management:** rename tags, merge duplicates (`drum` → `drums`), delete tags, and clean up unused ones.
- **Missing-file detection:** tracks that were moved or deleted are flagged and can be removed from the library.
- **Command-line interface** with an interactive menu plus scriptable subcommands.
- Your audio files are **never modified**; RiffStitch only reads them.

## Quick start

Requires **Python 3.10+**. FFmpeg is optional (see below).

**Easiest:** run `run_riffstitch.py` (double-click it, or open it in PyCharm and press Run).
It installs the two required packages on first run and starts the app. Add `--cli` for the
terminal menu.

**As an installed package:**

```bash
git clone https://github.com/tbholstein95/RiffStitch.git
cd RiffStitch
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -e .
```

Then launch the app:

```bash
riffstitch            # or: python -m riffstitch
```

### Optional: FFmpeg for album art and waveforms

Without FFmpeg, every track shows a music-note placeholder. With it, RiffStitch pulls the album
art embedded in each file, or draws a waveform if there isn't any.

1. Download a build from <https://www.gyan.dev/ffmpeg/builds/> (Windows) or install with
   `brew install ffmpeg` (macOS) / `sudo apt install ffmpeg` (Linux).
2. Add FFmpeg's `bin` folder to your `PATH`, **or** set the `RIFFSTITCH_FFMPEG` environment
   variable to the full path of `ffmpeg.exe`.
3. Restart RiffStitch. The status bar shows "FFmpeg found" when it's detected.

### Try it with demo tracks

No music handy? This generates eight short synthetic tracks (some with album art) and tags them:

```bash
python scripts/make_demo_library.py
riffstitch --db demo-library/riffstitch-demo.db
```

## Using the app

| Tab | What it does |
| --- | --- |
| **1. Tag Tracks** | Drop files or click **Browse**. For one track, the field shows its current tags and **Save** replaces them. For several, **Save** adds the tags to all of them. |
| **2. Search by Tag** | Type or pick tags, choose **Match ALL** or **Match ANY**, and press **Search**. Each result has **Play**, **Edit** and **Remove** buttons. |
| **3. Library** | Every track, filterable by name or tag. Double-click a thumbnail to play it. |
| **4. Manage Tags** | See how often each tag is used. Rename (or merge), delete, or remove unused tags. |

Shortcuts: `Ctrl+O` adds tracks, `Ctrl+F` jumps to search.

| Tagging a track | Browsing the library |
| --- | --- |
| ![Tag tab](docs/screenshots/tag-tracks.png) | ![Library tab](docs/screenshots/library.png) |

## Command line

Run `riffstitch-cli` with no arguments for an interactive, numbered menu:

```
  1. Tag a track
  2. Search tracks by tag
  3. List all tags
  4. List all tracks
  5. Show a track's tags
  6. Remove a tag from a track
  7. Remove a track from the library
  8. Rename or delete a tag
  0. Exit
```

Or use subcommands for scripting:

```bash
riffstitch-cli tag "C:\Music\Midnight Drive.mp3" synthwave "night drive"
riffstitch-cli search synthwave chill          # tracks with BOTH tags
riffstitch-cli search synthwave chill --any    # tracks with EITHER tag
riffstitch-cli tags                            # every tag with usage counts
riffstitch-cli rename-tag drum drums           # merges if "drums" exists
riffstitch-cli --help                          # everything else
```

## Where your data lives

| OS | Default database location |
| --- | --- |
| Windows | `%APPDATA%\RiffStitch\riffstitch.db` |
| macOS | `~/Library/Application Support/RiffStitch/riffstitch.db` |
| Linux | `~/.local/share/riffstitch/riffstitch.db` |

Use `--db path/to/file.db` (GUI or CLI) or set the `RIFFSTITCH_DB` environment variable to use a
different file. **File → Open Database Folder** opens the location in your file manager.
Thumbnails are cached separately and can be cleared from the **File** menu.

## Database design

Tracks and tags have a many-to-many relationship, modeled with a junction table.
Foreign keys use `ON DELETE CASCADE`, so removing a track or tag cleans up its links automatically.

```mermaid
erDiagram
    tracks ||--o{ track_tags : has
    tags   ||--o{ track_tags : "applied to"
    tracks {
        INTEGER id PK
        TEXT file_path UK
        TEXT file_name
        TEXT added_at
    }
    tags {
        INTEGER id PK
        TEXT name UK
    }
    track_tags {
        INTEGER track_id FK
        INTEGER tag_id FK
    }
```

Tags are normalized before they're stored (lowercased, whitespace collapsed), so `Lo-Fi`,
`lo-fi` and ` LO-FI ` are the same tag. See [docs/sql-queries.md](docs/sql-queries.md) for
ready-to-run queries for DB Browser for SQLite.

## Project structure

```
RiffStitch/
├── src/riffstitch/
│   ├── db.py              # TrackTagDB: all SQLite access (schema, tagging, search)
│   ├── tags.py            # tag parsing and normalization
│   ├── thumbnails.py      # album art / waveform / placeholder images via FFmpeg + Pillow
│   ├── media.py           # audio file detection, open in default player
│   ├── paths.py           # per-OS data and cache folders
│   ├── cli.py             # interactive menu and subcommands
│   └── gui/
│       ├── app.py         # main window; wires the tabs together
│       ├── theme.py       # colors and ttk styles
│       ├── widgets.py     # track cards, grids, tag pickers, background thumbnail loader
│       └── tabs/          # one module per tab
├── tests/                 # pytest suite (database, CLI, thumbnails, GUI smoke tests)
├── scripts/make_demo_library.py
├── run_riffstitch.py      # one-click launcher (no install needed)
├── docs/
└── pyproject.toml
```

The GUI and CLI are thin layers over `TrackTagDB`, which has no UI dependencies and can be used
on its own:

```python
from riffstitch import TrackTagDB

with TrackTagDB("riffstitch.db") as db:
    db.tag_track("C:/Music/Neon Tide.mp3", ["synthwave", "upbeat"])
    for track in db.search(["synthwave"], match_all=True):
        print(track.name, track.tags)
```

## Development

```bash
pip install -e ".[dev]"
pytest              # runs the test suite (FFmpeg and GUI tests skip if unavailable)
ruff check .        # lint
ruff format .       # format
```

GitHub Actions runs lint and tests on Windows and Ubuntu with Python 3.10 and 3.12 for every push.

## License

[MIT](LICENSE)
