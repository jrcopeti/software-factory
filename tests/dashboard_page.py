"""Loads factory/bin/dashboard as a module."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "factory" / "bin" / "dashboard"
PAGE = Path(__file__).resolve().parents[1] / "factory" / "dashboard.html"
FILES = ["dashboard.css", "load.js", "board.js", "drawer.js", "markdown.js", "main.js"]


def load():
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("dashboard_script", str(SCRIPT))
    spec = importlib.util.spec_from_loader("dashboard_script", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def source():
    """The dashboard page followed by the six files under factory/dashboard/, as one string."""
    return "".join(f.read_text() for f in [PAGE] + [PAGE.parent / "dashboard" / n for n in FILES])
