"""Tab 3: browse every track in the library."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from riffstitch.gui.widgets import TrackGrid
from riffstitch.tags import normalize_tag

if TYPE_CHECKING:
    from riffstitch.gui.app import RiffStitchApp


class LibraryTab(ttk.Frame):
    """Every track in the library, filterable by name or tag."""

    def __init__(self, master: tk.Misc, app: RiffStitchApp) -> None:
        super().__init__(master, padding=16)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        bar.columnconfigure(1, weight=1)
        ttk.Label(bar, text="Filter:", style="Bold.TLabel").grid(row=0, column=0, padx=(0, 8))
        self.filter_var = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.filter_var)
        entry.grid(row=0, column=1, sticky="ew", ipady=3)
        self.filter_var.trace_add("write", lambda *_: self.refresh())
        self.count_label = ttk.Label(bar, style="Muted.TLabel")
        self.count_label.grid(row=0, column=2, padx=12)
        ttk.Button(bar, text="Refresh", command=self.refresh).grid(row=0, column=3)

        self.grid_view = TrackGrid(
            self,
            app.thumbs,
            on_play=app.play_track,
            on_edit=app.edit_track,
            on_remove=app.remove_track,
            empty_text="Your library is empty. Tag a track on the first tab to get started.",
        )
        self.grid_view.grid(row=1, column=0, sticky="nsew")

    def refresh(self) -> None:
        tracks = self.app.db.list_tracks()
        total = len(tracks)
        needle = normalize_tag(self.filter_var.get())
        if needle:
            tracks = [t for t in tracks if needle in t.name.lower() or any(needle in tag for tag in t.tags)]
            self.count_label.configure(text=f"{len(tracks)} of {total} tracks")
            self.grid_view.set_tracks(tracks, empty_text="No tracks match that filter.")
        else:
            self.count_label.configure(text=f"{total} track(s)")
            self.grid_view.set_tracks(tracks)
