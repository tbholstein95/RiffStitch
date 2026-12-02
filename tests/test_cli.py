from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from riffstitch.cli import main, run_menu
from riffstitch.db import TrackTagDB


@pytest.fixture
def db_file(tmp_path: Path) -> str:
    return str(tmp_path / "cli.db")


def cli(db_file: str, *args: str) -> int:
    return main(["--db", db_file, *args])


def test_tag_and_search(db_file: str, music_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    song = str(music_dir / "Neon Tide.mp3")
    assert cli(db_file, "tag", song, "Synthwave", "upbeat, neon") == 0
    assert "neon, synthwave, upbeat" in capsys.readouterr().out

    assert cli(db_file, "search", "synthwave", "neon") == 0
    assert "Neon Tide.mp3" in capsys.readouterr().out

    assert cli(db_file, "search", "synthwave", "polka") == 0
    assert "No tracks found" in capsys.readouterr().out

    assert cli(db_file, "search", "synthwave", "polka", "--any") == 0
    assert "Neon Tide.mp3" in capsys.readouterr().out


def test_windows_style_quoted_path_is_accepted(db_file: str, music_dir: Path) -> None:
    song = music_dir / "Neon Tide.mp3"
    cli(db_file, "tag", f'"{song}"', "x")
    with TrackTagDB(db_file) as db:
        assert db.get_track_tags(song) == ["x"]


def test_show_untag_remove(db_file: str, music_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    song = str(music_dir / "Neon Tide.mp3")
    cli(db_file, "tag", song, "a", "b")
    capsys.readouterr()

    assert cli(db_file, "untag", song, "a") == 0
    assert cli(db_file, "untag", song, "a") == 1
    assert cli(db_file, "show", song) == 0
    assert capsys.readouterr().out.strip() == "b"

    assert cli(db_file, "remove", song) == 0
    assert cli(db_file, "remove", song) == 1
    assert cli(db_file, "show", song) == 1


def test_tag_management(db_file: str, music_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cli(db_file, "tag", str(music_dir / "Neon Tide.mp3"), "drum", "synth")
    cli(db_file, "tag", str(music_dir / "Midnight Drive.mp3"), "drums")
    assert cli(db_file, "rename-tag", "drum", "drums") == 0
    assert cli(db_file, "rename-tag", "nope", "x") == 1
    assert cli(db_file, "delete-tag", "synth") == 0
    assert cli(db_file, "delete-tag", "synth") == 1
    capsys.readouterr()

    assert cli(db_file, "tags") == 0
    out = capsys.readouterr().out
    assert "drums" in out and "2 track(s)" in out
    assert "synth " not in out


def test_tracks_lists_everything(db_file: str, music_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cli(db_file, "tag", str(music_dir / "Neon Tide.mp3"), "a")
    cli(db_file, "tag", str(music_dir / "Glass Harbor.wav"), "b")
    capsys.readouterr()
    cli(db_file, "tracks")
    assert "2 track(s)" in capsys.readouterr().out


def scripted(*answers: str) -> Iterator[str]:
    return iter(answers)


def test_interactive_menu(tmp_path: Path, music_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    song = str(music_dir / "Neon Tide.mp3")
    answers = scripted(
        "1", song, "synthwave, upbeat",          # tag a track
        "2", "synthwave, upbeat", "all",         # search
        "5", song,                               # show tags
        "6", song, "upbeat",                     # remove a tag
        "8", "synthwave", "r", "synth",          # rename tag
        "9",                                     # invalid choice
        "0",                                     # exit
    )  # fmt: skip
    with TrackTagDB(tmp_path / "menu.db") as db:
        run_menu(db, ask=lambda _prompt: next(answers))
        assert db.get_track_tags(song) == ["synth"]
    out = capsys.readouterr().out
    assert "Tagged 'Neon Tide.mp3'" in out
    assert "1 track(s)." in out
    assert "Please choose a number" in out


def test_menu_exits_on_eof(tmp_path: Path) -> None:
    def ask(_prompt: str) -> str:
        raise EOFError

    with TrackTagDB(tmp_path / "menu.db") as db:
        run_menu(db, ask=ask)  # returns instead of crashing
