"""Loads factory/bin/dashboard as a module."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "factory" / "bin" / "dashboard"


def load():
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("dashboard_script", str(SCRIPT))
    spec = importlib.util.spec_from_loader("dashboard_script", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod
