"""Command-line interface for RiffStitch.

Run with no arguments for an interactive menu, or use a subcommand for
one-off tasks and scripting::

    riffstitch-cli                                  # interactive menu
    riffstitch-cli tag "C:/Music/song.mp3" chill "lo-fi"
    riffstitch-cli search chill drums               # tracks with BOTH tags
    riffstitch-cli search chill drums --any         # tracks with EITHER tag
    riffstitch-cli tags                             # every tag with counts
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence

from riffstitch import __version__
from riffstitch.db import Track, TrackTagDB
from riffstitch.media import is_audio_file
from riffstitch.paths import default_db_path
from riffstitch.tags import format_tags, parse_tags

InputFn = Callable[[str], str]


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def print_tracks(tracks: Sequence[Track]) -> None:
    if not tracks:
        print("No tracks found.")
        return
    for i, track in enumerate(tracks, start=1):
        missing = "" if track.exists else "  [file missing]"
        print(f"{i:>3}. {track.name}{missing}")
        print(f"     {track.path}")
        print(f"     tags: {format_tags(track.tags) or '(none)'}")
    print(f"\n{len(tracks)} track(s).")


def print_tag_counts(db: TrackTagDB) -> None:
    tags = db.list_tags()
    if not tags:
        print("No tags yet.")
        return
    width = max(len(tag.name) for tag in tags)
    for tag in tags:
        print(f"  {tag.name:<{width}}  {tag.track_count:>4} track(s)")


def _clean_path(raw: str) -> str:
    """Strip whitespace and the quotes Windows adds with "Copy as path"."""
    return raw.strip().strip('"').strip("'")


def _tags_from_args(values: Sequence[str]) -> list[str]:
    # Accept both `tag f.mp3 chill lo-fi` and `tag f.mp3 "chill, lo-fi"`.
    return parse_tags(",".join(values))


# ---------------------------------------------------------------------------
# Interactive menu
# ---------------------------------------------------------------------------

MENU = """
==============================
  RiffStitch - Music Tagger
==============================
  1. Tag a track
  2. Search tracks by tag
  3. List all tags
  4. List all tracks
  5. Show a track's tags
  6. Remove a tag from a track
  7. Remove a track from the library
  8. Rename or delete a tag
  0. Exit
"""


def _menu_tag_track(db: TrackTagDB, ask: InputFn) -> None:
    path = _clean_path(ask("Track file path: "))
    if not path:
        return
    if not is_audio_file(path):
        print("Warning: that doesn't look like an audio file. Tagging it anyway.")
    tags = parse_tags(ask("Tags (comma-separated): "))
    if not tags:
        print("No tags entered.")
        return
    track = db.tag_track(path, tags)
    print(f"Tagged '{track.name}': {format_tags(track.tags)}")


def _menu_search(db: TrackTagDB, ask: InputFn) -> None:
    tags = parse_tags(ask("Tags to search for (comma-separated): "))
    if not tags:
        return
    match_all = True
    if len(tags) > 1:
        mode = ask("Match ALL tags or ANY tag? [all/any] (all): ").strip().lower()
        match_all = mode not in {"any", "or"}
    print()
    print_tracks(db.search(tags, match_all=match_all))


def _menu_show_track(db: TrackTagDB, ask: InputFn) -> None:
    track = db.get_track(_clean_path(ask("Track file path: ")))
    if track is None:
        print("That track isn't in the library.")
        return
    print(f"{track.name}: {format_tags(track.tags) or '(no tags)'}")


def _menu_untag(db: TrackTagDB, ask: InputFn) -> None:
    path = _clean_path(ask("Track file path: "))
    tags = db.get_track_tags(path)
    if not tags:
        print("That track has no tags (or isn't in the library).")
        return
    print(f"Current tags: {format_tags(tags)}")
    tag = ask("Tag to remove: ")
    if db.untag_track(path, tag):
        print("Tag removed.")
    else:
        print("That track doesn't have that tag.")


def _menu_remove_track(db: TrackTagDB, ask: InputFn) -> None:
    path = _clean_path(ask("Track file path: "))
    if ask("Remove this track from the library? The file is NOT deleted. [y/N]: ").lower() != "y":
        return
    print("Track removed." if db.remove_track(path) else "That track isn't in the library.")


def _menu_manage_tag(db: TrackTagDB, ask: InputFn) -> None:
    print_tag_counts(db)
    name = ask("\nTag to change: ").strip()
    if not name:
        return
    action = ask("[r]ename/merge or [d]elete? ").strip().lower()
    if action.startswith("r"):
        new = ask("New name (an existing tag name merges the two): ")
        try:
            db.rename_tag(name, new)
            print("Tag renamed.")
        except (KeyError, ValueError) as exc:
            print(f"Couldn't rename: {exc}")
    elif action.startswith("d"):
        confirmed = ask(f"Delete '{name}' from every track? [y/N]: ").lower() == "y"
        if confirmed:
            print("Tag deleted." if db.delete_tag(name) else "No tag with that name.")


def run_menu(db: TrackTagDB, ask: InputFn = input) -> None:
    """Show the numbered menu until the user exits."""
    actions: dict[str, Callable[[], None]] = {
        "1": lambda: _menu_tag_track(db, ask),
        "2": lambda: _menu_search(db, ask),
        "3": lambda: print_tag_counts(db),
        "4": lambda: print_tracks(db.list_tracks()),
        "5": lambda: _menu_show_track(db, ask),
        "6": lambda: _menu_untag(db, ask),
        "7": lambda: _menu_remove_track(db, ask),
        "8": lambda: _menu_manage_tag(db, ask),
    }
    print(f"Database: {db.db_path}")
    while True:
        print(MENU)
        try:
            choice = ask("Choose an option: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if choice in {"0", "q", "quit", "exit"}:
            return
        action = actions.get(choice)
        if action is None:
            print("Please choose a number from the menu.")
            continue
        print()
        try:
            action()
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="riffstitch-cli",
        description="Tag and search the music on your computer. Run with no command for an interactive menu.",
    )
    parser.add_argument("--db", help=f"database file (default: {default_db_path()})")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    p = sub.add_parser("tag", help="add tags to a track")
    p.add_argument("file")
    p.add_argument("tags", nargs="+", help="tags (separate words or one comma-separated string)")

    p = sub.add_parser("untag", help="remove a tag from a track")
    p.add_argument("file")
    p.add_argument("tag")

    p = sub.add_parser("search", help="find tracks by tag")
    p.add_argument("tags", nargs="+")
    p.add_argument("--any", action="store_true", help="match ANY tag instead of ALL tags")

    p = sub.add_parser("show", help="show a track's tags")
    p.add_argument("file")

    sub.add_parser("tracks", help="list every track")
    sub.add_parser("tags", help="list every tag with usage counts")

    p = sub.add_parser("remove", help="remove a track from the library (the file is kept)")
    p.add_argument("file")

    p = sub.add_parser("rename-tag", help="rename a tag (merges if the new name exists)")
    p.add_argument("old")
    p.add_argument("new")

    p = sub.add_parser("delete-tag", help="delete a tag from every track")
    p.add_argument("name")

    sub.add_parser("prune-tags", help="delete tags that aren't on any track")
    return parser


def run_command(db: TrackTagDB, args: argparse.Namespace) -> int:
    cmd = args.command
    if cmd == "tag":
        track = db.tag_track(_clean_path(args.file), _tags_from_args(args.tags))
        print(f"{track.name}: {format_tags(track.tags)}")
    elif cmd == "untag":
        if not db.untag_track(_clean_path(args.file), args.tag):
            print("That track doesn't have that tag.", file=sys.stderr)
            return 1
    elif cmd == "search":
        print_tracks(db.search(_tags_from_args(args.tags), match_all=not args.any))
    elif cmd == "show":
        track = db.get_track(_clean_path(args.file))
        if track is None:
            print("That track isn't in the library.", file=sys.stderr)
            return 1
        print(format_tags(track.tags))
    elif cmd == "tracks":
        print_tracks(db.list_tracks())
    elif cmd == "tags":
        print_tag_counts(db)
    elif cmd == "remove":
        if not db.remove_track(_clean_path(args.file)):
            print("That track isn't in the library.", file=sys.stderr)
            return 1
    elif cmd == "rename-tag":
        try:
            db.rename_tag(args.old, args.new)
        except (KeyError, ValueError) as exc:
            print(exc, file=sys.stderr)
            return 1
    elif cmd == "delete-tag":
        if not db.delete_tag(args.name):
            print("No tag with that name.", file=sys.stderr)
            return 1
    elif cmd == "prune-tags":
        print(f"Deleted {db.delete_unused_tags()} unused tag(s).")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    with TrackTagDB(args.db or default_db_path()) as db:
        if args.command is None:
            run_menu(db)
            return 0
        return run_command(db, args)


if __name__ == "__main__":
    raise SystemExit(main())
