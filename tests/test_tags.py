import pytest

from riffstitch.tags import format_tags, normalize_tag, parse_tags, unique_tags


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Chill", "chill"),
        ("  Big   Riff  ", "big riff"),
        ("LO-FI\tbeats", "lo-fi beats"),
        ("a,b", "a b"),
        ("   ", ""),
    ],
)
def test_normalize_tag(raw: str, expected: str) -> None:
    assert normalize_tag(raw) == expected


def test_parse_tags_splits_trims_and_dedupes() -> None:
    assert parse_tags(" Drums, chill ,, CHILL, lo-fi, ") == ["drums", "chill", "lo-fi"]


def test_parse_tags_empty() -> None:
    assert parse_tags("") == []
    assert parse_tags(" , , ") == []


def test_unique_tags_keeps_first_seen_order() -> None:
    assert unique_tags(["b", "A", "b", "a", "c"]) == ["b", "a", "c"]


def test_format_round_trips() -> None:
    tags = ["night drive", "synthwave"]
    assert parse_tags(format_tags(tags)) == tags
