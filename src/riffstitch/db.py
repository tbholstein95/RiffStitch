"""SQLite storage for tracks and their tags.

Schema (a classic many-to-many relationship)::

    tracks (id, file_path, file_name, added_at)
    tags   (id, name)
    track_tags (track_id -> tracks.id, tag_id -> tags.id)

A track can have any number of tags and a tag can be on any number of tracks.
Deleting a track or a tag removes its links automatically (``ON DELETE CASCADE``).
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from riffstitch.tags import normalize_tag, unique_tags

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tracks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path  TEXT NOT NULL UNIQUE,
    file_name  TEXT NOT NULL,
    added_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS track_tags (
    track_id  INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    tag_id    INTEGER NOT NULL REFERENCES tags(id)   ON DELETE CASCADE,
    PRIMARY KEY (track_id, tag_id)
);

CREATE INDEX IF NOT EXISTS idx_track_tags_tag ON track_tags(tag_id);
"""

# Separator used with GROUP_CONCAT. Tags can't contain it (it's a control char).
_SEP = "\x1f"

_TRACK_SELECT = f"""
SELECT tr.id, tr.file_path, tr.file_name, tr.added_at,
       GROUP_CONCAT(tg.name, '{_SEP}') AS tag_list
FROM tracks tr
LEFT JOIN track_tags tt ON tt.track_id = tr.id
LEFT JOIN tags tg       ON tg.id = tt.tag_id
"""


@dataclass(frozen=True)
class Track:
    """A music file in the library, with its tags sorted alphabetically."""

    id: int
    path: str
    name: str
    added_at: str
    tags: tuple[str, ...] = ()

    @property
    def exists(self) -> bool:
        """Whether the file is still where it was when it was tagged."""
        return os.path.exists(self.path)


@dataclass(frozen=True)
class TagCount:
    """A tag and how many tracks use it."""

    name: str
    track_count: int


def normalize_path(path: str | os.PathLike[str]) -> str:
    """Absolute, normalized form of a file path, used as the track's identity."""
    return os.path.normpath(os.path.abspath(os.path.expanduser(os.fspath(path))))


class TrackTagDB:
    """Read and write the RiffStitch track/tag database.

    Use it as a context manager so the connection is always closed::

        with TrackTagDB("riffstitch.db") as db:
            db.tag_track("C:/Music/song.mp3", ["chill", "lo-fi"])
            for track in db.search(["chill"]):
                print(track.name, track.tags)
    """

    def __init__(self, db_path: str | os.PathLike[str]) -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        with self._conn:
            self._conn.executescript(_SCHEMA)
            self._conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    # -- lifecycle ---------------------------------------------------------

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> TrackTagDB:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # -- tracks ------------------------------------------------------------

    def add_track(self, path: str | os.PathLike[str]) -> Track:
        """Add a track to the library (no-op if it's already there)."""
        with self._conn:
            self._ensure_track(path)
        return self._require_track(path)

    def get_track(self, path: str | os.PathLike[str]) -> Track | None:
        tracks = self._fetch_tracks("WHERE tr.file_path = ?", (normalize_path(path),))
        return tracks[0] if tracks else None

    def list_tracks(self) -> list[Track]:
        """Every track in the library, sorted by file name."""
        return self._fetch_tracks()

    def remove_track(self, path: str | os.PathLike[str]) -> bool:
        """Remove a track (and its tag links) from the library.

        The audio file itself is never touched. Returns False if the track
        wasn't in the library.
        """
        with self._conn:
            cur = self._conn.execute("DELETE FROM tracks WHERE file_path = ?", (normalize_path(path),))
        return cur.rowcount > 0

    # -- tagging -----------------------------------------------------------

    def tag_track(self, path: str | os.PathLike[str], tags: Iterable[str]) -> Track:
        """Add tags to a track, adding the track to the library if needed.

        Tags the track already has are left alone.
        """
        names = unique_tags(tags)
        with self._conn:
            track_id = self._ensure_track(path)
            for name in names:
                self._link(track_id, self._ensure_tag(name))
        return self._require_track(path)

    def set_track_tags(self, path: str | os.PathLike[str], tags: Iterable[str]) -> Track:
        """Replace a track's tags with exactly ``tags``."""
        names = unique_tags(tags)
        with self._conn:
            track_id = self._ensure_track(path)
            self._conn.execute("DELETE FROM track_tags WHERE track_id = ?", (track_id,))
            for name in names:
                self._link(track_id, self._ensure_tag(name))
        return self._require_track(path)

    def untag_track(self, path: str | os.PathLike[str], tag: str) -> bool:
        """Remove one tag from one track. Returns False if it wasn't tagged."""
        with self._conn:
            cur = self._conn.execute(
                """
                DELETE FROM track_tags
                WHERE track_id = (SELECT id FROM tracks WHERE file_path = ?)
                  AND tag_id   = (SELECT id FROM tags   WHERE name = ?)
                """,
                (normalize_path(path), normalize_tag(tag)),
            )
        return cur.rowcount > 0

    def get_track_tags(self, path: str | os.PathLike[str]) -> list[str]:
        track = self.get_track(path)
        return list(track.tags) if track else []

    def search(self, tags: Iterable[str], match_all: bool = True) -> list[Track]:
        """Find tracks by tag.

        ``match_all=True`` returns tracks that have *every* tag (AND);
        ``match_all=False`` returns tracks that have *any* of them (OR).
        """
        names = unique_tags(tags)
        if not names:
            return []
        placeholders = ", ".join("?" for _ in names)
        having = "HAVING COUNT(DISTINCT tg.id) = ?" if match_all else ""
        params: list[object] = list(names)
        if match_all:
            params.append(len(names))
        where = f"""
            WHERE tr.id IN (
                SELECT tt.track_id
                FROM track_tags tt JOIN tags tg ON tg.id = tt.tag_id
                WHERE tg.name IN ({placeholders})
                GROUP BY tt.track_id
                {having}
            )
        """
        return self._fetch_tracks(where, params)

    # -- tags --------------------------------------------------------------

    def list_tags(self) -> list[TagCount]:
        """Every tag with its usage count, sorted by name (unused tags included)."""
        rows = self._conn.execute(
            """
            SELECT tg.name, COUNT(tt.track_id) AS track_count
            FROM tags tg
            LEFT JOIN track_tags tt ON tt.tag_id = tg.id
            GROUP BY tg.id
            ORDER BY tg.name
            """
        ).fetchall()
        return [TagCount(row["name"], row["track_count"]) for row in rows]

    def tag_names(self) -> list[str]:
        return [tag.name for tag in self.list_tags()]

    def delete_tag(self, name: str) -> bool:
        """Delete a tag everywhere. Tracks keep their other tags."""
        with self._conn:
            cur = self._conn.execute("DELETE FROM tags WHERE name = ?", (normalize_tag(name),))
        return cur.rowcount > 0

    def rename_tag(self, old_name: str, new_name: str) -> None:
        """Rename a tag on every track.

        If ``new_name`` already exists the two tags are merged, so renaming
        "drum" to "drums" leaves a single "drums" tag on all of those tracks.
        """
        old, new = normalize_tag(old_name), normalize_tag(new_name)
        if not new:
            raise ValueError("The new tag name can't be empty.")
        old_id = self._tag_id(old)
        if old_id is None:
            raise KeyError(f"No tag named {old!r}.")
        if old == new:
            return
        with self._conn:
            new_id = self._tag_id(new)
            if new_id is None:
                self._conn.execute("UPDATE tags SET name = ? WHERE id = ?", (new, old_id))
                return
            self._conn.execute(
                "INSERT OR IGNORE INTO track_tags (track_id, tag_id) "
                "SELECT track_id, ? FROM track_tags WHERE tag_id = ?",
                (new_id, old_id),
            )
            self._conn.execute("DELETE FROM tags WHERE id = ?", (old_id,))

    def delete_unused_tags(self) -> int:
        """Delete tags that aren't on any track. Returns how many were removed."""
        with self._conn:
            cur = self._conn.execute(
                "DELETE FROM tags WHERE id NOT IN (SELECT DISTINCT tag_id FROM track_tags)"
            )
        return cur.rowcount

    # -- internals ---------------------------------------------------------

    def _ensure_track(self, path: str | os.PathLike[str]) -> int:
        file_path = normalize_path(path)
        self._conn.execute(
            "INSERT OR IGNORE INTO tracks (file_path, file_name) VALUES (?, ?)",
            (file_path, os.path.basename(file_path)),
        )
        row = self._conn.execute("SELECT id FROM tracks WHERE file_path = ?", (file_path,)).fetchone()
        return int(row["id"])

    def _ensure_tag(self, name: str) -> int:
        self._conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
        tag_id = self._tag_id(name)
        assert tag_id is not None
        return tag_id

    def _tag_id(self, name: str) -> int | None:
        row = self._conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
        return int(row["id"]) if row else None

    def _link(self, track_id: int, tag_id: int) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO track_tags (track_id, tag_id) VALUES (?, ?)",
            (track_id, tag_id),
        )

    def _require_track(self, path: str | os.PathLike[str]) -> Track:
        track = self.get_track(path)
        assert track is not None
        return track

    def _fetch_tracks(self, where: str = "", params: Sequence[object] = ()) -> list[Track]:
        sql = f"{_TRACK_SELECT} {where} GROUP BY tr.id ORDER BY tr.file_name COLLATE NOCASE"
        tracks = []
        for row in self._conn.execute(sql, params):
            tag_list = row["tag_list"]
            tags = tuple(sorted(tag_list.split(_SEP))) if tag_list else ()
            tracks.append(
                Track(
                    id=row["id"],
                    path=row["file_path"],
                    name=row["file_name"],
                    added_at=row["added_at"],
                    tags=tags,
                )
            )
        return tracks
