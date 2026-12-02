"""Reusable widgets: scrolling panels, track cards, and tag pickers."""

from __future__ import annotations

import contextlib
import queue
import sys
import tkinter as tk
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

from riffstitch.db import TagCount, Track
from riffstitch.gui import theme
from riffstitch.tags import format_tags, normalize_tag, parse_tags
from riffstitch.thumbnails import ThumbnailMaker

TrackAction = Callable[[Track], None]


# ---------------------------------------------------------------------------
# Thumbnails
# ---------------------------------------------------------------------------


class ThumbnailLoader:
    """Builds thumbnails on background threads and hands them back to Tk.

    FFmpeg can take a moment per track, so it runs off the UI thread. Finished
    images are passed back through a queue that the Tk event loop polls, since
    Tk widgets may only be touched from the main thread.
    """

    def __init__(self, widget: tk.Misc, maker: ThumbnailMaker, workers: int = 2) -> None:
        self._widget = widget
        self.maker = maker
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="riffstitch-thumbs")
        self._done: queue.Queue[tuple[str, Path]] = queue.Queue()
        self._images: dict[str, ImageTk.PhotoImage] = {}
        self._waiting: dict[str, list[Callable[[ImageTk.PhotoImage], None]]] = {}
        self._polling = False
        self.loading_image = self._load(maker.placeholder())

    def request(self, path: str, callback: Callable[[ImageTk.PhotoImage], None]) -> None:
        """Call ``callback(image)`` on the Tk thread once the thumbnail is ready."""
        if path in self._images:
            callback(self._images[path])
            return
        if path in self._waiting:
            self._waiting[path].append(callback)
            return
        self._waiting[path] = [callback]
        self._pool.submit(self._work, path)
        if not self._polling:
            self._polling = True
            self._widget.after(50, self._poll)

    def forget(self, path: str) -> None:
        self._images.pop(path, None)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    def _work(self, path: str) -> None:
        try:
            png = self.maker.thumbnail_for(path)
        except Exception:  # never let one bad file stop the queue
            png = self.maker.placeholder()
        self._done.put((path, png))

    def _poll(self) -> None:
        while True:
            try:
                path, png = self._done.get_nowait()
            except queue.Empty:
                break
            try:
                image = self._load(png)
            except OSError:
                image = self.loading_image
            self._images[path] = image
            for callback in self._waiting.pop(path, []):
                # TclError means the card was destroyed while we were working.
                with contextlib.suppress(tk.TclError):
                    callback(image)
        if self._waiting:
            self._widget.after(60, self._poll)
        else:
            self._polling = False

    @staticmethod
    def _load(png: Path) -> ImageTk.PhotoImage:
        with Image.open(png) as img:
            img.load()
            return ImageTk.PhotoImage(img)


# ---------------------------------------------------------------------------
# Scrolling
# ---------------------------------------------------------------------------


class ScrollableFrame(ttk.Frame):
    """A frame with a vertical scrollbar. Put child widgets in ``.inner``."""

    def __init__(self, master: tk.Misc, background: str = theme.BG, **kwargs: object) -> None:
        super().__init__(master, **kwargs)  # type: ignore[arg-type]
        self.canvas = tk.Canvas(self, highlightthickness=0, background=background, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        inner_style = "Surface.TFrame" if background == theme.SURFACE else "TFrame"
        self.inner = ttk.Frame(self.canvas, style=inner_style)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.bind("<Enter>", self._bind_wheel)
        self.bind("<Leave>", self._unbind_wheel)

    def scroll_to_top(self) -> None:
        self.canvas.yview_moveto(0)

    def _on_inner_configure(self, _event: tk.Event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._window, width=event.width)

    def _bind_wheel(self, _event: tk.Event) -> None:
        if sys.platform.startswith("linux"):
            self.bind_all("<Button-4>", self._on_wheel)
            self.bind_all("<Button-5>", self._on_wheel)
        else:
            self.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _event: tk.Event) -> None:
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.unbind_all(sequence)

    def _on_wheel(self, event: tk.Event) -> None:
        if self.canvas.yview() == (0.0, 1.0):
            return  # everything fits, nothing to scroll
        if getattr(event, "num", None) == 4:
            step = -1
        elif getattr(event, "num", None) == 5:
            step = 1
        elif sys.platform == "darwin":
            step = -int(event.delta)
        else:
            step = -int(event.delta / 120) or (-1 if event.delta > 0 else 1)
        self.canvas.yview_scroll(step, "units")


# ---------------------------------------------------------------------------
# Track cards
# ---------------------------------------------------------------------------


class TrackCard(ttk.Frame):
    """Thumbnail, name, tags and Play / Edit / Remove buttons for one track."""

    WIDTH = 184

    def __init__(
        self,
        master: tk.Misc,
        track: Track,
        thumbs: ThumbnailLoader,
        on_play: TrackAction,
        on_edit: TrackAction,
        on_remove: TrackAction,
    ) -> None:
        super().__init__(master, style="Card.TFrame", padding=8)
        self.track = track
        wrap = self.WIDTH - 16

        self.thumb = ttk.Label(self, image=thumbs.loading_image, style="Card.TLabel", cursor="hand2")
        self.thumb.grid(row=0, column=0, columnspan=3, pady=(0, 6))
        self.thumb.bind("<Double-Button-1>", lambda _e: on_play(track))
        thumbs.request(track.path, self._set_image)

        ttk.Label(self, text=track.name, style="CardTitle.TLabel", wraplength=wrap).grid(
            row=1, column=0, columnspan=3, sticky="w"
        )
        if not track.exists:
            ttk.Label(self, text="File not found", style="CardMissing.TLabel").grid(
                row=2, column=0, columnspan=3, sticky="w"
            )
        ttk.Label(
            self,
            text=format_tags(track.tags) or "no tags",
            style="CardMuted.TLabel",
            wraplength=wrap,
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 6))

        buttons = (("Play", on_play), ("Edit", on_edit), ("Remove", on_remove))
        for col, (label, action) in enumerate(buttons):
            ttk.Button(self, text=label, style="Small.TButton", command=lambda a=action: a(track)).grid(
                row=4, column=col, sticky="ew", padx=(0 if col == 0 else 3, 0)
            )
            self.columnconfigure(col, weight=1)

    def _set_image(self, image: ImageTk.PhotoImage) -> None:
        self.thumb.configure(image=image)


class TrackGrid(ScrollableFrame):
    """A scrolling, responsive grid of :class:`TrackCard` widgets.

    Cards are created a page at a time so large libraries stay snappy.
    """

    PAGE_SIZE = 60
    GAP = 10

    def __init__(
        self,
        master: tk.Misc,
        thumbs: ThumbnailLoader,
        on_play: TrackAction,
        on_edit: TrackAction,
        on_remove: TrackAction,
        empty_text: str = "No tracks to show.",
    ) -> None:
        super().__init__(master)
        self._thumbs = thumbs
        self._actions = (on_play, on_edit, on_remove)
        self._empty_text = empty_text
        self._tracks: list[Track] = []
        self._cards: list[TrackCard] = []
        self._columns = 0
        self._extra: ttk.Widget | None = None
        self.canvas.bind("<Configure>", self._on_resize, add="+")

    def set_tracks(self, tracks: Sequence[Track], empty_text: str | None = None) -> None:
        if empty_text is not None:
            self._empty_text = empty_text
        for card in self._cards:
            card.destroy()
        self._cards = []
        self._tracks = list(tracks)
        self._add_page()
        self.scroll_to_top()

    def _add_page(self) -> None:
        start = len(self._cards)
        for track in self._tracks[start : start + self.PAGE_SIZE]:
            self._cards.append(TrackCard(self.inner, track, self._thumbs, *self._actions))
        self._layout(force=True)

    def _column_count(self) -> int:
        width = self.canvas.winfo_width()
        if width <= 1:
            width = 900  # not drawn yet; relayout happens on the first resize
        card_width = TrackCard.WIDTH
        if self._cards:
            # Fonts differ between systems, so measure a real card.
            card_width = max(card_width, self._cards[0].winfo_reqwidth())
        return max(1, width // (card_width + self.GAP))

    def _on_resize(self, _event: tk.Event) -> None:
        if self._column_count() != self._columns:
            self._layout()

    def _layout(self, force: bool = False) -> None:
        columns = self._column_count()
        if not force and columns == self._columns:
            return
        self._columns = columns
        if self._extra is not None:
            self._extra.destroy()
            self._extra = None

        for i, card in enumerate(self._cards):
            card.grid(
                row=i // columns, column=i % columns, padx=(0, self.GAP), pady=(0, self.GAP), sticky="n"
            )
        for col in range(columns):
            self.inner.columnconfigure(col, minsize=TrackCard.WIDTH, weight=0)
        for col in range(columns, self.inner.grid_size()[0]):
            self.inner.columnconfigure(col, minsize=0)  # clear leftovers from a wider layout

        next_row = (len(self._cards) + columns - 1) // columns
        remaining = len(self._tracks) - len(self._cards)
        if not self._tracks:
            self._extra = ttk.Label(self.inner, text=self._empty_text, style="Muted.TLabel", padding=20)
        elif remaining > 0:
            self._extra = ttk.Button(self.inner, text=f"Show more ({remaining} left)", command=self._add_page)
        if self._extra is not None:
            self._extra.grid(row=next_row, column=0, columnspan=columns, sticky="w", pady=10)


# ---------------------------------------------------------------------------
# Tag input
# ---------------------------------------------------------------------------


def _replace_last_segment(text: str, tag: str) -> str:
    """Swap the half-typed tag after the last comma for ``tag``."""
    head, sep, _ = text.rpartition(",")
    tags = parse_tags(head) if sep else []
    if tag not in tags:
        tags.append(tag)
    return format_tags(tags) + ", "


def _current_segment(text: str) -> str:
    return normalize_tag(text.rpartition(",")[2])


class TagPicker(ttk.Frame):
    """Type tags, pick them from the drop-down, or tick them in a checkbox list.

    All three stay in sync: ticking a box adds the tag to the text field and
    typing a tag ticks its box. Suggestions appear under the field as you type.
    """

    CHECK_COLUMNS = 4

    def __init__(self, master: tk.Misc, on_submit: Callable[[], None] | None = None) -> None:
        super().__init__(master)
        self._on_submit = on_submit
        self._tags: list[TagCount] = []
        self._check_vars: dict[str, tk.BooleanVar] = {}
        self._syncing = False

        # The drop-down arrow on this box lists every existing tag.
        self.entry = TagSearchBox(self)
        self.entry.grid(row=0, column=0, sticky="ew", ipady=3)
        self.var = self.entry.var
        ttk.Label(
            self,
            text="Separate tags with commas. Start typing for suggestions, open the "
            "drop-down for the full list, or tick existing tags below. New tags are fine too.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))

        self.suggestions = tk.Listbox(
            self,
            height=5,
            activestyle="dotbox",
            exportselection=False,
            relief="solid",
            borderwidth=1,
            highlightthickness=0,
            selectbackground=theme.ACCENT,
        )
        self.suggestions.grid(row=2, column=0, sticky="ew")
        self.suggestions.grid_remove()

        ttk.Label(self, text="Quick select", style="Bold.TLabel").grid(
            row=3, column=0, sticky="w", pady=(10, 4)
        )
        self.checks = ScrollableFrame(self, background=theme.SURFACE, style="Card.TFrame", padding=1)
        self.checks.grid(row=4, column=0, sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

        self.var.trace_add("write", lambda *_: self._on_text_changed())
        self.entry.bind("<Down>", self._focus_suggestions)
        self.entry.bind("<Return>", self._on_entry_return)
        self.entry.bind("<Escape>", lambda _e: self._hide_suggestions())
        self.entry.bind("<FocusOut>", lambda _e: self.after(150, self._hide_if_unfocused))
        self.suggestions.bind("<Double-Button-1>", self._accept_suggestion)
        self.suggestions.bind("<Return>", self._accept_suggestion)
        self.suggestions.bind("<Escape>", lambda _e: (self._hide_suggestions(), self.entry.focus_set()))

    # -- public API -------------------------------------------------------

    def set_available(self, tags: Sequence[TagCount]) -> None:
        """Refresh the known tags (drop-down, suggestions and checkboxes)."""
        self._tags = list(tags)
        self.entry.set_tag_names([t.name for t in self._tags])
        for child in self.checks.inner.winfo_children():
            child.destroy()
        self._check_vars.clear()
        if not self._tags:
            ttk.Label(
                self.checks.inner,
                text="Tags you create will show up here.",
                style="CardMuted.TLabel",
                padding=8,
            ).grid(row=0, column=0, sticky="w")
            return
        current = set(self.get_tags())
        for i, tag in enumerate(self._tags):
            var = tk.BooleanVar(value=tag.name in current)
            self._check_vars[tag.name] = var
            ttk.Checkbutton(
                self.checks.inner,
                text=f"{tag.name} ({tag.track_count})",
                variable=var,
                command=lambda name=tag.name, v=var: self._on_check(name, v.get()),
            ).grid(row=i // self.CHECK_COLUMNS, column=i % self.CHECK_COLUMNS, sticky="w", padx=8, pady=2)
        for col in range(self.CHECK_COLUMNS):
            self.checks.inner.columnconfigure(col, weight=1, uniform="checks")

    def get_tags(self) -> list[str]:
        return parse_tags(self.var.get())

    def set_tags(self, tags: Iterable[str]) -> None:
        tags = list(tags)
        self.var.set(format_tags(tags) + (", " if tags else ""))
        self._hide_suggestions()

    def clear(self) -> None:
        self.set_tags([])

    # -- events -----------------------------------------------------------

    def _on_text_changed(self) -> None:
        current = set(self.get_tags())
        self._syncing = True
        for name, var in self._check_vars.items():
            var.set(name in current)
        self._syncing = False
        self._update_suggestions(current)

    def _on_check(self, name: str, checked: bool) -> None:
        if self._syncing:
            return
        tags = self.get_tags()
        if checked and name not in tags:
            tags.append(name)
        elif not checked and name in tags:
            tags.remove(name)
        self.set_tags(tags)

    def _update_suggestions(self, current: set[str]) -> None:
        partial = _current_segment(self.var.get())
        if not partial or self.focus_get() is not self.entry:
            self._hide_suggestions()
            return
        names = [t.name for t in self._tags if t.name not in current]
        starts = [n for n in names if n.startswith(partial)]
        contains = [n for n in names if partial in n and n not in starts]
        matches = (starts + contains)[:8]
        if not matches:
            self._hide_suggestions()
            return
        self.suggestions.delete(0, "end")
        for name in matches:
            self.suggestions.insert("end", name)
        self.suggestions.configure(height=len(matches))
        self.suggestions.grid()

    def _hide_suggestions(self) -> None:
        self.suggestions.grid_remove()

    def _hide_if_unfocused(self) -> None:
        if self.focus_get() not in (self.entry, self.suggestions):
            self._hide_suggestions()

    def _focus_suggestions(self, _event: tk.Event) -> str | None:
        if not self.suggestions.winfo_ismapped():
            return None
        self.suggestions.focus_set()
        self.suggestions.selection_clear(0, "end")
        self.suggestions.selection_set(0)
        self.suggestions.activate(0)
        return "break"

    def _accept_suggestion(self, _event: tk.Event | None = None) -> str:
        selection = self.suggestions.curselection()
        if selection:
            self.var.set(_replace_last_segment(self.var.get(), self.suggestions.get(selection[0])))
        self._hide_suggestions()
        self.entry.focus_set()
        self.entry.icursor("end")
        return "break"

    def _on_entry_return(self, _event: tk.Event) -> str:
        if self.suggestions.winfo_ismapped() and self.suggestions.size():
            self.suggestions.selection_clear(0, "end")
            self.suggestions.selection_set(0)
            return self._accept_suggestion()
        if self._on_submit:
            self._on_submit()
        return "break"


class TagSearchBox(ttk.Combobox):
    """A combobox for typing one or more comma-separated tags.

    Its drop-down lists existing tags, filtered by whatever you're typing
    after the last comma. Picking one adds it to the list instead of
    replacing everything you've typed. Used for searching and for tagging.
    """

    def __init__(self, master: tk.Misc, **kwargs: object) -> None:
        self.var = tk.StringVar()
        super().__init__(master, textvariable=self.var, postcommand=self._before_open, **kwargs)  # type: ignore[arg-type]
        self._all: list[str] = []
        self._text_before_pick = ""
        self.bind("<<ComboboxSelected>>", self._on_selected)
        self.bind("<KeyRelease>", self._on_key)

    def set_tag_names(self, names: Sequence[str]) -> None:
        self._all = list(names)
        self.configure(values=self._all)

    def get_tags(self) -> list[str]:
        return parse_tags(self.var.get())

    def add_tag(self, name: str) -> None:
        self._insert(name, self.var.get())

    def _insert(self, picked: str, before: str) -> None:
        """Add ``picked`` to the tags in ``before``.

        A half-typed tag that ``picked`` completes ("syn" -> "synthwave") is
        replaced; anything else after the last comma is kept as its own tag.
        """
        partial = _current_segment(before)
        if partial in self._all or partial not in picked:
            before += ","
        self.var.set(_replace_last_segment(before, picked))
        self.icursor("end")
        self.selection_clear()

    def _matches(self) -> list[str]:
        text = self.var.get()
        partial = _current_segment(text)
        chosen = set(parse_tags(text.rpartition(",")[0]))
        names = [n for n in self._all if n not in chosen]
        if partial and partial not in self._all:
            names = [n for n in names if partial in n]
        return names or self._all

    def _before_open(self) -> None:
        self._text_before_pick = self.var.get()
        self.configure(values=self._matches())

    def _on_key(self, event: tk.Event) -> None:
        if event.keysym not in {"Up", "Down", "Return", "Escape", "Tab"}:
            self.configure(values=self._matches())

    def _on_selected(self, _event: tk.Event) -> None:
        # The combobox has just overwritten the text with the picked value;
        # rebuild it from what was there before the list opened.
        self._insert(self.var.get(), self._text_before_pick)


def tag_menu(master: tk.Misc, tags: Sequence[TagCount], on_pick: Callable[[str], None]) -> tk.Menu:
    """A pop-up menu listing every tag with its track count."""
    menu = tk.Menu(master, tearoff=False)
    if not tags:
        menu.add_command(label="(no tags yet)", state="disabled")
    for tag in tags:
        menu.add_command(label=f"{tag.name}  ({tag.track_count})", command=lambda n=tag.name: on_pick(n))
    return menu
