"""Smoke tests for the Tk interface. Skipped automatically where Tk can't open a window."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

from riffstitch.db import TrackTagDB  # noqa: E402
from riffstitch.gui.app import RiffStitchApp  # noqa: E402
from riffstitch.gui.widgets import TagPicker, TagSearchBox, _replace_last_segment  # noqa: E402
from riffstitch.thumbnails import ThumbnailMaker  # noqa: E402


@pytest.fixture
def root() -> Iterator[tk.Tk]:
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display available: {exc}")
    window.withdraw()
    yield window
    window.destroy()


@pytest.mark.parametrize(
    ("text", "tag", "expected"),
    [
        ("", "chill", "chill, "),
        ("drums, ch", "chill", "drums, chill, "),
        ("drums, chill, ", "lo-fi", "drums, chill, lo-fi, "),
        ("drums, chill", "chill", "drums, chill, "),
    ],
)
def test_replace_last_segment(text: str, tag: str, expected: str) -> None:
    assert _replace_last_segment(text, tag) == expected


def test_search_box_insert_rules(root: tk.Tk) -> None:
    box = TagSearchBox(root)
    box.set_tag_names(["chill", "drums", "synthwave"])

    box._insert("synthwave", "drums, syn")  # completes the half-typed tag
    assert box.get_tags() == ["drums", "synthwave"]

    box._insert("chill", "drums")  # keeps a complete tag and appends
    assert box.get_tags() == ["drums", "chill"]

    box._insert("chill", "my new tag")  # keeps a brand-new tag the user typed
    assert box.get_tags() == ["my new tag", "chill"]


def test_tag_picker_keeps_checkboxes_and_text_in_sync(root: tk.Tk) -> None:
    from riffstitch.db import TagCount
    from riffstitch.gui import theme

    theme.apply_theme(root)
    picker = TagPicker(root)
    picker.set_available([TagCount("chill", 2), TagCount("drums", 1)])

    picker.var.set("drums, new one")
    assert picker._check_vars["drums"].get() is True
    assert picker._check_vars["chill"].get() is False

    picker._check_vars["chill"].set(True)
    picker._on_check("chill", True)
    assert picker.get_tags() == ["drums", "new one", "chill"]

    picker._on_check("drums", False)
    assert picker.get_tags() == ["new one", "chill"]


def test_app_builds_and_saves_tags(root: tk.Tk, tmp_path: Path, music_dir: Path) -> None:
    song = str(music_dir / "Neon Tide.mp3")
    db = TrackTagDB(tmp_path / "gui.db")
    db.tag_track(song, ["synthwave"])
    app = RiffStitchApp(root, db, ThumbnailMaker(cache_dir=tmp_path / "cache"), dnd_enabled=False)

    assert app.library_tab.count_label.cget("text") == "1 track(s)"
    assert app.manage_tab.tree.exists("synthwave")

    app.edit_track(db.get_track(song))
    assert app.tag_tab.picker.get_tags() == ["synthwave"]
    app.tag_tab.picker.set_tags(["synthwave", "neon"])
    app.tag_tab.save()
    assert db.get_track_tags(song) == ["neon", "synthwave"]

    app.show_search(["neon"])
    assert "1 track(s)" in app.search_tab.result_label.cget("text")

    app.thumbs.shutdown()
    db.close()
