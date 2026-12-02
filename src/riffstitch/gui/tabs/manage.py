"""Tab 4: rename, merge and delete tags."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import TYPE_CHECKING

from riffstitch.tags import normalize_tag

if TYPE_CHECKING:
    from riffstitch.gui.app import RiffStitchApp


class ManageTagsTab(ttk.Frame):
    """Rename, merge, and delete tags across the whole library."""

    def __init__(self, master: tk.Misc, app: RiffStitchApp) -> None:
        super().__init__(master, padding=16)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        tree_frame = ttk.Frame(self)
        tree_frame.grid(row=0, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(tree_frame, columns=("tag", "count"), show="headings", selectmode="browse")
        self.tree.heading("tag", text="Tag")
        self.tree.heading("count", text="Tracks")
        self.tree.column("tag", width=320, anchor="w")
        self.tree.column("count", width=90, anchor="center", stretch=False)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.bind("<Double-Button-1>", lambda _e: self.rename())
        self.tree.bind("<Delete>", lambda _e: self.delete())

        side = ttk.Frame(self, padding=(16, 0, 0, 0))
        side.grid(row=0, column=1, sticky="ns")
        buttons = (
            ("Show Tracks", self.show_tracks),
            ("Rename / Merge…", self.rename),
            ("Delete Tag", self.delete),
            ("Delete Unused Tags", self.delete_unused),
        )
        for row, (label, command) in enumerate(buttons):
            ttk.Button(side, text=label, command=command).grid(row=row, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(
            side,
            text="Tip: rename a tag to the name of another tag to merge them, "
            "e.g. rename 'drum' to 'drums'.\n\nDeleting a tag removes it from every "
            "track. Your audio files are never changed.",
            style="Muted.TLabel",
            wraplength=220,
            justify="left",
        ).grid(row=len(buttons), column=0, sticky="nw", pady=(12, 0))

    def refresh(self) -> None:
        selected = self.selected()
        self.tree.delete(*self.tree.get_children())
        for tag in self.app.db.list_tags():
            self.tree.insert("", "end", iid=tag.name, values=(tag.name, tag.track_count))
        if selected and self.tree.exists(selected):
            self.tree.selection_set(selected)
            self.tree.see(selected)

    def selected(self) -> str | None:
        selection = self.tree.selection()
        return selection[0] if selection else None

    def _require_selection(self) -> str | None:
        name = self.selected()
        if name is None:
            messagebox.showinfo("Pick a tag", "Select a tag in the list first.", parent=self)
        return name

    def show_tracks(self) -> None:
        name = self._require_selection()
        if name:
            self.app.show_search([name])

    def rename(self) -> None:
        old = self._require_selection()
        if not old:
            return
        new = simpledialog.askstring("Rename tag", f"New name for '{old}':", initialvalue=old, parent=self)
        if new is None:
            return
        new = normalize_tag(new)
        if not new or new == old:
            return
        merging = new in self.app.db.tag_names()
        if merging and not messagebox.askyesno(
            "Merge tags?",
            f"'{new}' already exists. Merge '{old}' into it?\n\n"
            f"Every track tagged '{old}' will be tagged '{new}' instead.",
            parent=self,
        ):
            return
        self.app.db.rename_tag(old, new)
        self.app.refresh_all()
        if self.tree.exists(new):
            self.tree.selection_set(new)
        self.app.set_status(f"{'Merged' if merging else 'Renamed'} '{old}' → '{new}'")

    def delete(self) -> None:
        name = self._require_selection()
        if not name:
            return
        count = int(self.tree.set(name, "count"))
        if not messagebox.askyesno(
            "Delete tag?",
            f"Delete '{name}'? It will be removed from {count} track(s).\n\nThis can't be undone.",
            icon="warning",
            parent=self,
        ):
            return
        self.app.db.delete_tag(name)
        self.app.refresh_all()
        self.app.set_status(f"Deleted tag '{name}'")

    def delete_unused(self) -> None:
        removed = self.app.db.delete_unused_tags()
        self.app.refresh_all()
        self.app.set_status(f"Deleted {removed} unused tag(s)")
