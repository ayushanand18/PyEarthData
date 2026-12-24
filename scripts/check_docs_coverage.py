#!/usr/bin/env python3
"""Fail if any public PyEarthData symbol lacks a Sphinx entry.

Every name in each module's ``__all__`` must appear in that
module's ``.rst`` file as ``autofunction``/``autoclass``/
``autodata``. Run in CI so new methods cannot ship undocumented.

Usage: python scripts/check_docs_coverage.py
Exit code 0 means full coverage; 1 lists the missing symbols.
"""
import importlib
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

MODULE_RST = {
    "pyearthdata.airs": "airs.rst",
    "pyearthdata.power": "power.rst",
    "pyearthdata.openmeteo": "openmeteo.rst",
    "pyearthdata.gibs": "gibs.rst",
    "pyearthdata.earthdata": "earthdata.rst",
    "pyearthdata.era5": "era5.rst",
    "pyearthdata.ocean": "ocean.rst",
    "pyearthdata.utils": "utils.rst",
}


def directive_for(obj):
    if inspect.isclass(obj):
        return "autoclass"
    if inspect.isfunction(obj) or inspect.isbuiltin(obj):
        return "autofunction"
    return "autodata"


def main():
    missing = []
    for mod_name, rst_name in MODULE_RST.items():
        module = importlib.import_module(mod_name)
        text = (DOCS / rst_name).read_text(encoding="utf-8")
        for name in getattr(module, "__all__", []):
            obj = getattr(module, name, None)
            directive = directive_for(obj)
            needle = f".. {directive}:: {name}"
            if needle not in text:
                missing.append(f"{mod_name}.{name} ({needle} "
                               f"missing from docs/{rst_name})")
    if missing:
        print("Undocumented public symbols:")
        for item in missing:
            print(f"  - {item}")
        return 1
    print("Docs coverage OK: every public symbol is documented.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
