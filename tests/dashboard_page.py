"""Loads factory/lib/dashboard_server.py, or a copy of it at `path`, as a fresh module on each load()."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "factory" / "lib" / "dashboard_server.py"
PAGE = Path(__file__).resolve().parents[1] / "factory" / "dashboard.html"
FILES = ["dashboard.css", "load.js", "board.js", "drawer.js", "markdown.js", "main.js", "theme.js"]


def load(path=MODULE):
    sys.dont_write_bytecode = True
    if str(MODULE.parents[1]) not in sys.path:  # factory/, for its `from lib.board import board`
        sys.path.insert(0, str(MODULE.parents[1]))
    loader = importlib.machinery.SourceFileLoader("dashboard_server", str(path))
    spec = importlib.util.spec_from_loader("dashboard_server", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def source():
    """The dashboard page followed by the seven files under factory/dashboard/, as one string."""
    return "".join(f.read_text() for f in [PAGE] + [PAGE.parent / "dashboard" / n for n in FILES])
