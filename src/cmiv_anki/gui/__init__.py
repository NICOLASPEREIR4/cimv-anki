"""Interface gráfica desktop (CustomTkinter)."""

from __future__ import annotations

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    from cmiv_anki.gui.app import main as _main

    return _main(argv)
