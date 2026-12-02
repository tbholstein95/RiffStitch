"""Tab 1: drop or browse for tracks and assign tags to them."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING

from PIL import ImageTk

from riffstitch.gui import theme
from riffstitch.gui.widgets import TagPicker
from riffstitch.media import AUDIO_FILETYPES, is_audio_file
from riffstitch.tags import format_tags

if TYPE_CHECKING:
    from riffstitch.gui.app import RiffStitchApp

DROP_TEXT = "Drop audio files here"
DROP_TEXT_NO_DND = "Drag and drop needs the tkinterdnd2 package. Use Browse instead."


class TagTab(ttk.Frame):
    """Load one or more tracks, then type or pick their tags and save."""

    def __init__(self, master: tk.Misc, app: RiffStitchApp) -> None:
        super().__init__(master, padding=16)
        self.app = app
        self.paths: list[str] = []
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self._build_drop_zone()
        self._build_selection()
        self._build_tags()
        self.show_selection()

    # -- layout -----------------------------------------------------------

    def _build_drop_zone(self) -> None:
        zone = tk.Frame(
            self, background=theme.ACCENT_SOFT, highlightthickness=2, highlightbackground=theme.ACCENT
        )
        zone.grid(row=0, column=0, sticky="ew")
        zone.columnconfigure(0, weight=1)
        self.drop_label = tk.Label(
            zone,
            text=DROP_TEXT if self.app.dnd_enabled else DROP_TEXT_NO_DND,
            background=theme.ACCENT_SOFT,
            foreground=theme.ACCENT_ACTIVE,
            font=theme.Fonts.heading,
            pady=18,
        )
        self.drop_label.grid(row=0, column=0, sticky="ew", padx=12)
        ttk.Button(zone, text="Browse…", command=self.browse).grid(row=0, column=1, padx=14)
        self.drop_zone = zone

        if self.app.dnd_enabled:
            from tkinterdnd2 import DND_FILES

            for widget in (zone, self.drop_label):
                widget.drop_target_register(DND_FILES)  # type: ignore[attr-defined]
                widget.dnd_bind("<<Drop>>", self._on_drop)  # type: ignore[attr-defined]
                widget.dnd_bind("<<DropEnter>>", lambda e: self._on_drag(e, True))  # type: ignore[attr-defined]
                widget.dnd_bind("<<DropLeave>>", lambda e: self._on_drag(e, False))  # type: ignore[attr-defined]

    def _build_selection(self) -> None:
        card = ttk.Frame(self, style="Card.TFrame", padding=12)
        card.grid(row=1, column=0, sticky="ew", pady=14)
        card.columnconfigure(1, weight=1)

        self.thumb = ttk.Label(card, image=self.app.thumbs.loading_image, style="Card.TLabel")
        self.thumb.grid(row=0, column=0, rowspan=4, sticky="nw", padx=(0, 14))
        self.title = ttk.Label(card, style="CardTitle.TLabel", font=theme.Fonts.heading)
        self.title.grid(row=0, column=1, sticky="w")
        self.subtitle = ttk.Label(card, style="CardMuted.TLabel", wraplength=640, justify="left")
        self.subtitle.grid(row=1, column=1, sticky="w", pady=(2, 6))
        self.current_tags = ttk.Label(card, style="Card.TLabel", wraplength=640, justify="left")
        self.current_tags.grid(row=2, column=1, sticky="w")

        buttons = ttk.Frame(card, style="Surface.TFrame")
        buttons.grid(row=3, column=1, sticky="sw", pady=(10, 0))
        self.play_button = ttk.Button(buttons, text="Play", command=self._play)
        self.play_button.grid(row=0, column=0)
        ttk.Button(buttons, text="Clear", command=self.clear).grid(row=0, column=1, padx=6)

    def _build_tags(self) -> None:
        frame = ttk.LabelFrame(self, text="Tags", padding=12)
        frame.grid(row=2, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        self.picker = TagPicker(frame, on_submit=self.save)
        self.picker.grid(row=0, column=0, sticky="nsew")

        actions = ttk.Frame(self)
        actions.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        actions.columnconfigure(0, weight=1)
        self.hint = ttk.Label(actions, style="Muted.TLabel")
        self.hint.grid(row=0, column=0, sticky="w")
        self.save_button = ttk.Button(actions, text="Save Tags", style="Accent.TButton", command=self.save)
        self.save_button.grid(row=0, column=1)

    # -- loading tracks ---------------------------------------------------

    def browse(self) -> None:
        files = filedialog.askopenfilenames(title="Choose tracks", filetypes=AUDIO_FILETYPES)
        if files:
            self.load_paths(list(files))

    def _on_drop(self, event: tk.Event) -> str:
        self._highlight(False)
        files = list(self.tk.splitlist(event.data))
        self.load_paths(files)
        return event.action  # type: ignore[attr-defined, no-any-return]

    def _on_drag(self, event: tk.Event, entering: bool) -> str:
        self._highlight(entering)
        return event.action  # type: ignore[attr-defined, no-any-return]

    def _highlight(self, on: bool) -> None:
        color = theme.ACCENT_ACTIVE if on else theme.ACCENT
        self.drop_zone.configure(highlightbackground=color, highlightthickness=3 if on else 2)

    def load_paths(self, paths: list[str], check_audio: bool = True) -> None:
        """Select tracks for tagging (from a drop, Browse, or an Edit button)."""
        if check_audio:
            audio = [p for p in paths if Path(p).is_file() and is_audio_file(p)]
            skipped = len(paths) - len(audio)
            if skipped:
                messagebox.showwarning(
                    "Some files skipped",
                    f"{skipped} item(s) weren't audio files and were skipped.\n\n"
                    "Supported: MP3, FLAC, WAV, M4A, AAC, OGG, OPUS, WMA, AIFF and more.",
                    parent=self,
                )
            paths = audio
        if not paths:
            return
        self.paths = paths
        self.show_selection()
        self.picker.entry.focus_set()

    def clear(self) -> None:
        self.paths = []
        self.show_selection()

    def show_selection(self) -> None:
        """Redraw the selected-track panel and pre-fill the tag field."""
        thumbs = self.app.thumbs
        self.thumb.configure(image=thumbs.loading_image)
        if not self.paths:
            self.title.configure(text="No track selected")
            self.subtitle.configure(text="Drop files above or click Browse. You can select several at once.")
            self.current_tags.configure(text="")
            self.play_button.state(["disabled"])
            self.save_button.state(["disabled"])
            self.hint.configure(text="")
            self.picker.clear()
            return

        self.save_button.state(["!disabled"])
        if len(self.paths) == 1:
            path = self.paths[0]
            track = self.app.db.get_track(path)
            self.title.configure(text=Path(path).name)
            status = f"In library since {track.added_at}" if track else "New track"
            self.subtitle.configure(text=f"{path}\n{status}")
            tags = list(track.tags) if track else []
            self.current_tags.configure(text=f"Current tags: {format_tags(tags) or '(none)'}")
            self.play_button.state(["!disabled"])
            self.hint.configure(text="Saving replaces this track's tags with the ones above.")
            self.picker.set_tags(tags)
            thumbs.request(path, self._set_thumb_for(path))
        else:
            names = ", ".join(Path(p).name for p in self.paths[:4])
            more = f" and {len(self.paths) - 4} more" if len(self.paths) > 4 else ""
            self.title.configure(text=f"{len(self.paths)} tracks selected")
            self.subtitle.configure(text=names + more)
            self.current_tags.configure(text="Existing tags on these tracks are kept.")
            self.play_button.state(["disabled"])
            self.hint.configure(text=f"Saving adds these tags to all {len(self.paths)} tracks.")
            self.picker.clear()

    def _set_thumb_for(self, path: str) -> Callable[[ImageTk.PhotoImage], None]:
        def apply(image: ImageTk.PhotoImage) -> None:
            if self.paths == [path]:  # ignore late results for an old selection
                self.thumb.configure(image=image)

        return apply

    # -- actions ----------------------------------------------------------

    def refresh_tags(self) -> None:
        self.picker.set_available(self.app.db.list_tags())

    def save(self) -> None:
        if not self.paths:
            return
        tags = self.picker.get_tags()
        db = self.app.db
        if len(self.paths) == 1:
            path = self.paths[0]
            existing = db.get_track(path)
            if not tags and existing is None:
                messagebox.showinfo("No tags", "Type or pick at least one tag first.", parent=self)
                return
            if (
                not tags
                and existing
                and existing.tags
                and not messagebox.askyesno(
                    "Remove all tags?",
                    f"Remove every tag from '{existing.name}'?\nThe track stays in your library.",
                    parent=self,
                )
            ):
                return
            track = db.set_track_tags(path, tags)
            message = f"Saved {len(track.tags)} tag(s) for {track.name}"
        else:
            if not tags:
                messagebox.showinfo("No tags", "Type or pick at least one tag first.", parent=self)
                return
            for path in self.paths:
                db.tag_track(path, tags)
            message = f"Added {format_tags(tags)} to {len(self.paths)} tracks"
        self.app.refresh_all()
        self.app.set_status(message)
        self.show_selection()

    def _play(self) -> None:
        if len(self.paths) == 1:
            self.app.play_path(self.paths[0])
