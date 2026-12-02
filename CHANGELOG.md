# Changelog

## 1.0.0

First release of RiffStitch.

- Tabbed desktop app: tag tracks, search by tag (AND/OR), browse the library, manage tags.
- Drag and drop (via `tkinterdnd2`), batch tagging, autocomplete, tag drop-downs and quick-select checkboxes.
- Album art and waveform thumbnails via FFmpeg, generated in the background and cached on disk.
- Tag rename/merge, delete, and unused-tag cleanup.
- `riffstitch-cli` with an interactive menu and scriptable subcommands.
- SQLite storage with a normalized many-to-many schema and cascading deletes.
