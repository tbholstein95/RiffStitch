"""Helpers for turning user-typed text into clean, consistent tags.

Tags are stored lowercase with single spaces, so "Big  Riff", "big riff" and
" BIG RIFF " all end up as the same tag. Commas separate tags, so a tag can
never contain one.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

_WHITESPACE = re.compile(r"\s+")


def normalize_tag(raw: str) -> str:
    """Return the canonical form of a single tag (may be an empty string)."""
    return _WHITESPACE.sub(" ", raw.replace(",", " ")).strip().lower()


def unique_tags(tags: Iterable[str]) -> list[str]:
    """Normalize tags, dropping blanks and duplicates while keeping order."""
    seen: set[str] = set()
    result: list[str] = []
    for tag in tags:
        name = normalize_tag(tag)
        if name and name not in seen:
            seen.add(name)
            result.append(name)
    return result


def parse_tags(text: str) -> list[str]:
    """Split comma-separated text such as ``"drums, Lo-Fi ,chill"`` into tags."""
    return unique_tags(text.split(","))


def format_tags(tags: Iterable[str]) -> str:
    """Join tags back into the comma-separated form used in text fields."""
    return ", ".join(tags)
