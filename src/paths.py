"""Where the game's assets are: next to src/ when run from the repo, or inside the
bundle when run as the packaged app (PyInstaller unpacks data into sys._MEIPASS)."""
import os
import sys

ROOT = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSETS = os.path.join(ROOT, "assets")
