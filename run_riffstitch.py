"""One-click launcher for RiffStitch.

Run this file directly (PyCharm's green Run button, or double-click it) to start
the app. No install step needed: it uses the code in ``src/`` and installs the
two required packages (Pillow and tkinterdnd2) the first time if they're missing.

    python run_riffstitch.py          # desktop app
    python run_riffstitch.py --cli    # numbered menu in the terminal
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REQUIRED = {"PIL": "Pillow", "tkinterdnd2": "tkinterdnd2"}


def ensure_packages() -> None:
    missing = [pkg for module, pkg in REQUIRED.items() if importlib.util.find_spec(module) is None]
    if missing:
        print(f"Installing {', '.join(missing)} (first run only)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    ensure_packages()

    if "--cli" in sys.argv[1:]:
        from riffstitch.cli import main as cli_main

        return cli_main([a for a in sys.argv[1:] if a != "--cli"])

    from riffstitch.gui.app import main as gui_main

    return gui_main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
