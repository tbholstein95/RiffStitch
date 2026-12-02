"""Allow ``python -m riffstitch`` to launch the desktop app."""

from riffstitch.gui.app import main

if __name__ == "__main__":
    raise SystemExit(main())
