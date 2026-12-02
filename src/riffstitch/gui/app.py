"""The RiffStitch main window: a header, four tabs and a status bar."""

from __future__ import annotations

import argparse
import tkinter as tk
from collections.abc import Sequence
from pathlib import Path
from tkinter import messagebox, ttk

from riffstitch import __version__
from riffstitch.db import Track, TrackTagDB
from riffstitch.gui import theme
from riffstitch.gui.tabs import LibraryTab, ManageTagsTab, SearchTab, TagTab
from riffstitch.gui.widgets import ThumbnailLoader
from riffstitch.media import open_with_default_app
from riffstitch.paths import default_db_path
from riffstitch.thumbnails import ThumbnailMaker


class RiffStitchApp:
    """Owns the database and thumbnail loader, and coordinates the tabs."""

    def __init__(self, root: tk.Tk, db: TrackTagDB, maker: ThumbnailMaker, dnd_enabled: bool) -> None:
        self.root = root
        self.db = db
        self.dnd_enabled = dnd_enabled

        root.title("RiffStitch")
        root.geometry("1180x820")
        root.minsize(920, 640)
        theme.apply_theme(root)
        self.thumbs = ThumbnailLoader(root, maker)

        self._build_menu()
        self._build_header()
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)
        self.tag_tab = TagTab(self.notebook, self)
        self.search_tab = SearchTab(self.notebook, self)
        self.library_tab = LibraryTab(self.notebook, self)
        self.manage_tab = ManageTagsTab(self.notebook, self)
        self.notebook.add(self.tag_tab, text="  1. Tag Tracks  ")
        self.notebook.add(self.search_tab, text="  2. Search by Tag  ")
        self.notebook.add(self.library_tab, text="  3. Library  ")
        self.notebook.add(self.manage_tab, text="  4. Manage Tags  ")
        self._build_status_bar(maker)

        root.bind_all("<Control-o>", lambda _e: self.add_tracks())
        root.bind_all("<Control-f>", lambda _e: self.focus_search())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh_all()
        self.set_status("Ready")

    # -- layout -----------------------------------------------------------

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Add Tracks…", accelerator="Ctrl+O", command=self.add_tracks)
        file_menu.add_command(label="Open Database Folder", command=self.open_db_folder)
        file_menu.add_command(label="Clear Thumbnail Cache", command=self.clear_thumbnail_cache)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.close)
        menubar.add_cascade(label="File", menu=file_menu)
        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="About RiffStitch", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.root.configure(menu=menubar)

    def _build_header(self) -> None:
        header = ttk.Frame(self.root, style="Header.TFrame", padding=(18, 12))
        header.pack(fill="x")
        ttk.Label(header, text="Riff", style="HeaderAccent.TLabel").pack(side="left")
        ttk.Label(header, text="Stitch", style="HeaderTitle.TLabel").pack(side="left")
        ttk.Label(header, text="Tag, search and play your music library", style="HeaderSub.TLabel").pack(
            side="left", padx=(16, 0), pady=(8, 0)
        )

    def _build_status_bar(self, maker: ThumbnailMaker) -> None:
        bar = ttk.Frame(self.root, style="Status.TFrame")
        bar.pack(fill="x", side="bottom", before=self.notebook)
        self.status = ttk.Label(bar, style="Status.TLabel")
        self.status.pack(side="left")
        ffmpeg = "FFmpeg found" if maker.has_ffmpeg else "FFmpeg not found (no album art)"
        ttk.Label(bar, text=f"{ffmpeg}  ·  Database: {self.db.db_path}", style="Status.TLabel").pack(
            side="right"
        )

    # -- shared actions (called by the tabs) -------------------------------

    def refresh_all(self) -> None:
        self.tag_tab.refresh_tags()
        self.search_tab.refresh()
        self.library_tab.refresh()
        self.manage_tab.refresh()

    def set_status(self, message: str) -> None:
        self.status.configure(text=message)

    def add_tracks(self) -> None:
        self.notebook.select(self.tag_tab)
        self.tag_tab.browse()

    def focus_search(self) -> None:
        self.notebook.select(self.search_tab)
        self.search_tab.box.focus_set()

    def show_search(self, tags: Sequence[str]) -> None:
        self.notebook.select(self.search_tab)
        self.search_tab.search(list(tags))

    def play_track(self, track: Track) -> None:
        self.play_path(track.path)

    def play_path(self, path: str) -> None:
        try:
            open_with_default_app(path)
            self.set_status(f"Playing {Path(path).name}")
        except FileNotFoundError:
            track = self.db.get_track(path)
            if track and messagebox.askyesno(
                "Track not found",
                f"{path}\n\nThis file has been moved or deleted. Remove it from your RiffStitch library?",
                parent=self.root,
            ):
                self._remove(track)
        except OSError as exc:
            messagebox.showerror("Couldn't play track", str(exc), parent=self.root)

    def edit_track(self, track: Track) -> None:
        self.notebook.select(self.tag_tab)
        self.tag_tab.load_paths([track.path], check_audio=False)

    def remove_track(self, track: Track) -> None:
        if messagebox.askyesno(
            "Remove track?",
            f"Remove '{track.name}' from your library?\n\nThe audio file itself is not deleted.",
            parent=self.root,
        ):
            self._remove(track)

    def _remove(self, track: Track) -> None:
        self.db.remove_track(track.path)
        self.thumbs.forget(track.path)
        if track.path in self.tag_tab.paths:
            self.tag_tab.paths.remove(track.path)
            self.tag_tab.show_selection()
        self.refresh_all()
        self.set_status(f"Removed {track.name} from the library")

    def open_db_folder(self) -> None:
        try:
            open_with_default_app(Path(self.db.db_path).resolve().parent)
        except OSError as exc:
            messagebox.showerror("Couldn't open folder", str(exc), parent=self.root)

    def clear_thumbnail_cache(self) -> None:
        self.thumbs.maker.clear_cache()
        self.set_status("Thumbnail cache cleared. Thumbnails rebuild next time you restart.")

    def show_about(self) -> None:
        messagebox.showinfo(
            "About RiffStitch",
            f"RiffStitch {__version__}\n\n"
            "Tag the music on your computer and find it again by tag.\n\n"
            f"Database: {self.db.db_path}\n"
            f"FFmpeg: {self.thumbs.maker.ffmpeg or 'not found'}",
            parent=self.root,
        )

    def close(self) -> None:
        self.thumbs.shutdown()
        self.db.close()
        self.root.destroy()


def create_root() -> tuple[tk.Tk, bool]:
    """Create the Tk root window, with drag and drop if tkinterdnd2 works."""
    try:
        from tkinterdnd2 import TkinterDnD

        return TkinterDnD.Tk(), True
    except (ImportError, RuntimeError, tk.TclError):
        return tk.Tk(), False


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="riffstitch", description="RiffStitch music tagger")
    parser.add_argument("--db", help=f"database file (default: {default_db_path()})")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    root, dnd_enabled = create_root()
    db = TrackTagDB(args.db or default_db_path())
    RiffStitchApp(root, db, ThumbnailMaker(), dnd_enabled)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
