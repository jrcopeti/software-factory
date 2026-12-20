"""Loads factory/lib/dashboard_server.py, or a copy of it at `path`, as a fresh module on each load()."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "factory" / "lib" / "dashboard_server.py"


def load(path=MODULE):
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("dashboard_server", str(path))
    spec = importlib.util.spec_from_loader("dashboard_server", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod
