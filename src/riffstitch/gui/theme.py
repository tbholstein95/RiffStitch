"""Colors, fonts and ttk styles shared by every RiffStitch window."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#f4f5fa"
SURFACE = "#ffffff"
BORDER = "#dcdfe8"
TEXT = "#1f2233"
MUTED = "#6b7085"
HEADER_BG = "#1f2233"
ACCENT = "#d97706"
ACCENT_ACTIVE = "#b45309"
ACCENT_SOFT = "#fdf3e1"
DANGER = "#b42318"


class Fonts:
    """Named fonts, created once the Tk root exists."""

    body: tkfont.Font
    small: tkfont.Font
    bold: tkfont.Font
    title: tkfont.Font
    heading: tkfont.Font


def apply_theme(root: tk.Misc) -> None:
    """Set up the 'clam' theme with RiffStitch colors so it looks the same on every OS."""
    base = tkfont.nametofont("TkDefaultFont")
    family = base.actual("family")
    size = abs(int(base.actual("size"))) or 10
    Fonts.body = base
    Fonts.small = tkfont.Font(root=root, family=family, size=max(size - 1, 8))
    Fonts.bold = tkfont.Font(root=root, family=family, size=size, weight="bold")
    Fonts.heading = tkfont.Font(root=root, family=family, size=size + 2, weight="bold")
    Fonts.title = tkfont.Font(root=root, family=family, size=size + 8, weight="bold")

    root.configure(background=BG)  # type: ignore[call-arg]
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(".", background=BG, foreground=TEXT, bordercolor=BORDER, focuscolor=ACCENT)
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", foreground=MUTED, font=Fonts.small)
    style.configure("Heading.TLabel", font=Fonts.heading)
    style.configure("Bold.TLabel", font=Fonts.bold)
    style.configure("TCheckbutton", background=SURFACE)
    style.map("TCheckbutton", background=[("active", ACCENT_SOFT)])
    style.configure("TRadiobutton", background=BG)
    style.configure("TLabelframe", background=BG, bordercolor=BORDER)
    style.configure("TLabelframe.Label", background=BG, foreground=TEXT, font=Fonts.bold)

    # Cards and other white panels.
    style.configure("Surface.TFrame", background=SURFACE)
    style.configure("Card.TFrame", background=SURFACE, relief="solid", borderwidth=1, bordercolor=BORDER)
    style.configure("Card.TLabel", background=SURFACE, foreground=TEXT)
    style.configure("CardTitle.TLabel", background=SURFACE, foreground=TEXT, font=Fonts.bold)
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED, font=Fonts.small)
    style.configure("CardMissing.TLabel", background=SURFACE, foreground=DANGER, font=Fonts.small)

    # Header bar.
    style.configure("Header.TFrame", background=HEADER_BG)
    style.configure("HeaderTitle.TLabel", background=HEADER_BG, foreground="#ffffff", font=Fonts.title)
    style.configure("HeaderAccent.TLabel", background=HEADER_BG, foreground=ACCENT, font=Fonts.title)
    style.configure("HeaderSub.TLabel", background=HEADER_BG, foreground="#b9bccb")

    # Buttons.
    style.configure("TButton", padding=(10, 4))
    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground="#ffffff",
        bordercolor=ACCENT_ACTIVE,
        font=Fonts.bold,
        padding=(14, 5),
    )
    style.map(
        "Accent.TButton",
        background=[("disabled", BORDER), ("pressed", ACCENT_ACTIVE), ("active", ACCENT_ACTIVE)],
        foreground=[("disabled", MUTED)],
    )
    style.configure("Small.TButton", padding=(4, 1), width=0, font=Fonts.small)

    style.configure("TNotebook", background=BG, tabmargins=(8, 6, 8, 0))
    style.configure("TNotebook.Tab", padding=(16, 6))
    style.map(
        "TNotebook.Tab",
        background=[("selected", SURFACE)],
        foreground=[("selected", ACCENT_ACTIVE)],
    )

    style.configure("Treeview", rowheight=max(24, Fonts.body.metrics("linespace") + 8))
    style.configure("Treeview.Heading", font=Fonts.bold)
    style.configure("Status.TLabel", background=SURFACE, foreground=MUTED, padding=(10, 4))
    style.configure("Status.TFrame", background=SURFACE)
