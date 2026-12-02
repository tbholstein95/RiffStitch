from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from riffstitch.db import TagCount, TrackTagDB, normalize_path


def test_tag_track_adds_track_and_tags(db: TrackTagDB, music_dir: Path) -> None:
    path = music_dir / "Midnight Drive.mp3"
    track = db.tag_track(path, ["Synthwave", "night drive", "synthwave"])

    assert track.name == "Midnight Drive.mp3"
    assert track.path == normalize_path(path)
    assert track.tags == ("night drive", "synthwave")
    assert track.exists


def test_tag_track_is_additive(db: TrackTagDB, music_dir: Path) -> None:
    path = music_dir / "Neon Tide.mp3"
    db.tag_track(path, ["synthwave"])
    track = db.tag_track(path, ["upbeat", "synthwave"])
    assert track.tags == ("synthwave", "upbeat")
    assert len(db.list_tracks()) == 1


def test_same_file_via_different_path_spelling_is_one_track(db: TrackTagDB, music_dir: Path) -> None:
    db.tag_track(music_dir / "Neon Tide.mp3", ["a"])
    db.tag_track(music_dir / "sub" / ".." / "Neon Tide.mp3", ["b"])
    assert len(db.list_tracks()) == 1


def test_set_track_tags_replaces(db: TrackTagDB, music_dir: Path) -> None:
    path = music_dir / "Neon Tide.mp3"
    db.tag_track(path, ["synthwave", "upbeat"])
    track = db.set_track_tags(path, ["chill"])
    assert track.tags == ("chill",)


def test_set_track_tags_to_empty_keeps_track(db: TrackTagDB, music_dir: Path) -> None:
    path = music_dir / "Neon Tide.mp3"
    db.tag_track(path, ["synthwave"])
    assert db.set_track_tags(path, []).tags == ()
    assert db.get_track(path) is not None


def test_untag_track(db: TrackTagDB, music_dir: Path) -> None:
    path = music_dir / "Neon Tide.mp3"
    db.tag_track(path, ["synthwave", "upbeat"])
    assert db.untag_track(path, "UPBEAT")
    assert not db.untag_track(path, "upbeat")
    assert db.get_track_tags(path) == ["synthwave"]


def test_remove_track_cascades_links(db: TrackTagDB, music_dir: Path) -> None:
    path = music_dir / "Neon Tide.mp3"
    db.tag_track(path, ["synthwave"])
    assert db.remove_track(path)
    assert not db.remove_track(path)
    assert db.get_track(path) is None
    assert db.list_tags() == [TagCount("synthwave", 0)]


def test_get_track_unknown_returns_none(db: TrackTagDB, tmp_path: Path) -> None:
    assert db.get_track(tmp_path / "nope.mp3") is None
    assert db.get_track_tags(tmp_path / "nope.mp3") == []


@pytest.fixture
def library(db: TrackTagDB, music_dir: Path) -> TrackTagDB:
    db.tag_track(music_dir / "Midnight Drive.mp3", ["synthwave", "night drive", "chill"])
    db.tag_track(music_dir / "Neon Tide.mp3", ["synthwave", "upbeat"])
    db.tag_track(music_dir / "Copper Canyon.flac", ["blues", "guitar"])
    db.tag_track(music_dir / "Glass Harbor.wav", ["chill", "piano"])
    return db


def names(tracks: list) -> list[str]:
    return [t.name for t in tracks]


def test_search_match_all(library: TrackTagDB) -> None:
    assert names(library.search(["synthwave", "chill"])) == ["Midnight Drive.mp3"]


def test_search_match_any(library: TrackTagDB) -> None:
    result = library.search(["synthwave", "chill"], match_all=False)
    assert names(result) == ["Glass Harbor.wav", "Midnight Drive.mp3", "Neon Tide.mp3"]


def test_search_is_case_insensitive_and_returns_all_tags(library: TrackTagDB) -> None:
    [track] = library.search(["  BLUES "])
    assert track.tags == ("blues", "guitar")


def test_search_with_unknown_or_no_tags(library: TrackTagDB) -> None:
    assert library.search(["polka"]) == []
    assert library.search(["synthwave", "polka"]) == []
    assert library.search([]) == []


def test_list_tracks_sorted_by_name(library: TrackTagDB) -> None:
    assert names(library.list_tracks()) == [
        "Copper Canyon.flac",
        "Glass Harbor.wav",
        "Midnight Drive.mp3",
        "Neon Tide.mp3",
    ]


def test_list_tags_counts(library: TrackTagDB) -> None:
    counts = {t.name: t.track_count for t in library.list_tags()}
    assert counts["synthwave"] == 2
    assert counts["chill"] == 2
    assert counts["blues"] == 1
    assert library.tag_names() == sorted(counts)


def test_delete_tag(library: TrackTagDB, music_dir: Path) -> None:
    assert library.delete_tag("synthwave")
    assert not library.delete_tag("synthwave")
    assert library.get_track_tags(music_dir / "Neon Tide.mp3") == ["upbeat"]


def test_rename_tag(library: TrackTagDB) -> None:
    library.rename_tag("piano", "Keys")
    assert "keys" in library.tag_names()
    assert "piano" not in library.tag_names()
    assert names(library.search(["keys"])) == ["Glass Harbor.wav"]


def test_rename_tag_merges_into_existing(library: TrackTagDB) -> None:
    library.rename_tag("upbeat", "synthwave")  # Neon Tide already has both
    library.rename_tag("chill", "synthwave")
    tags = {t.name: t.track_count for t in library.list_tags()}
    assert "chill" not in tags and "upbeat" not in tags
    assert tags["synthwave"] == 3


def test_rename_tag_errors(library: TrackTagDB) -> None:
    with pytest.raises(KeyError):
        library.rename_tag("polka", "waltz")
    with pytest.raises(ValueError):
        library.rename_tag("chill", "   ")


def test_rename_tag_to_itself_is_noop(library: TrackTagDB) -> None:
    library.rename_tag("chill", "CHILL")
    assert {t.name: t.track_count for t in library.list_tags()}["chill"] == 2


def test_delete_unused_tags(library: TrackTagDB, music_dir: Path) -> None:
    library.remove_track(music_dir / "Copper Canyon.flac")
    assert library.delete_unused_tags() == 2
    assert "blues" not in library.tag_names()
    assert library.delete_unused_tags() == 0


def test_missing_file_is_reported(db: TrackTagDB, tmp_path: Path) -> None:
    track = db.tag_track(tmp_path / "moved.mp3", ["demo"])
    assert not track.exists


def test_data_persists_and_schema_is_versioned(tmp_path: Path, music_dir: Path) -> None:
    db_file = tmp_path / "nested" / "lib.db"
    with TrackTagDB(db_file) as first:
        first.tag_track(music_dir / "Neon Tide.mp3", ["synthwave"])
    with TrackTagDB(db_file) as second:
        assert second.get_track_tags(music_dir / "Neon Tide.mp3") == ["synthwave"]
    with closing(sqlite3.connect(db_file)) as raw:
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 1


def test_in_memory_database() -> None:
    with TrackTagDB(":memory:") as mem:
        mem.tag_track("song.mp3", ["x"])
        assert mem.tag_names() == ["x"]
