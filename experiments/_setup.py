"""Shared helper for experiment scripts: lets them import the game from src/
and run pygame without opening a window."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
RESULTS = os.path.join(ROOT, "experiments", "results")

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
os.makedirs(RESULTS, exist_ok=True)
