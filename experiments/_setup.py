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


# one look for every graph in the report
COLORS = ["#2a6fdb", "#e07b39", "#3aa76d", "#c0392b", "#8e44ad", "#7f8c8d"]


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=11)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)


def save(fig, name):
    import os as _os
    fig.tight_layout()
    path = _os.path.join(RESULTS, name)
    fig.savefig(path, dpi=150)
    print("saved", path)


def wilson(successes, n, z=1.96):
    """95% Wilson score interval for a proportion: (low, high)."""
    if n == 0:
        return 0.0, 0.0
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return max(0.0, centre - half), min(1.0, centre + half)
