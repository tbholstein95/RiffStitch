"""Tab 2: find tracks by one or more tags."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from riffstitch.gui.widgets import TagSearchBox, TrackGrid, tag_menu
from riffstitch.tags import format_tags

if TYPE_CHECKING:
    from riffstitch.gui.app import RiffStitchApp


class SearchTab(ttk.Frame):
    """Find tracks that have all (or any) of the chosen tags."""

    def __init__(self, master: tk.Misc, app: RiffStitchApp) -> None:
        super().__init__(master, padding=16)
        self.app = app
        self._last_search: tuple[list[str], bool] | None = None
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew")
        bar.columnconfigure(1, weight=1)
        ttk.Label(bar, text="Tags:", style="Bold.TLabel").grid(row=0, column=0, padx=(0, 8))
        self.box = TagSearchBox(bar)
        self.box.grid(row=0, column=1, sticky="ew", ipady=3)
        self.box.bind("<Return>", lambda _e: self.search())
        self.all_tags_button = ttk.Button(bar, text="All Tags…", command=self._post_all_tags)
        self.all_tags_button.grid(row=0, column=2, padx=(6, 0))
        ttk.Button(bar, text="Search", style="Accent.TButton", command=self.search).grid(
            row=0, column=3, padx=(6, 0)
        )
        ttk.Button(bar, text="Clear", command=self.clear).grid(row=0, column=4, padx=(6, 0))

        options = ttk.Frame(self)
        options.grid(row=1, column=0, sticky="ew", pady=(8, 12))
        options.columnconfigure(2, weight=1)
        self.match_all = tk.BooleanVar(value=True)
        ttk.Radiobutton(options, text="Match ALL tags", variable=self.match_all, value=True).grid(
            row=0, column=0
        )
        ttk.Radiobutton(options, text="Match ANY tag", variable=self.match_all, value=False).grid(
            row=0, column=1, padx=(14, 0)
        )
        self.result_label = ttk.Label(options, style="Muted.TLabel")
        self.result_label.grid(row=0, column=2, sticky="e")

        self.grid_view = TrackGrid(
            self,
            app.thumbs,
            on_play=app.play_track,
            on_edit=app.edit_track,
            on_remove=app.remove_track,
            empty_text="Pick one or more tags and press Search.",
        )
        self.grid_view.grid(row=2, column=0, sticky="nsew")

    def refresh(self) -> None:
        """Reload tag names and re-run the last search so results stay current."""
        self.box.set_tag_names(self.app.db.tag_names())
        if self._last_search:
            tags, match_all = self._last_search
            self._show(tags, match_all)

    def search(self, tags: list[str] | None = None) -> None:
        if tags is not None:
            self.box.var.set(format_tags(tags) + ", ")
        tags = self.box.get_tags()
        if not tags:
            self.box.focus_set()
            return
        self._last_search = (tags, self.match_all.get())
        self._show(*self._last_search)

    def clear(self) -> None:
        self.box.var.set("")
        self._last_search = None
        self.result_label.configure(text="")
        self.grid_view.set_tracks([], empty_text="Pick one or more tags and press Search.")
        self.box.focus_set()

    def _show(self, tags: list[str], match_all: bool) -> None:
        tracks = self.app.db.search(tags, match_all=match_all)
        joiner = " AND " if match_all else " OR "
        query = joiner.join(f"'{t}'" for t in tags)
        self.result_label.configure(text=f"{len(tracks)} track(s) tagged {query}")
        self.grid_view.set_tracks(tracks, empty_text=f"No tracks tagged {query}.")
        self.app.set_status(f"Search: {query} - {len(tracks)} result(s)")

    def _post_all_tags(self) -> None:
        menu = tag_menu(self, self.app.db.list_tags(), self.box.add_tag)
        button = self.all_tags_button
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
