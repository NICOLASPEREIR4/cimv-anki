"""Utilitários da GUI sem dependência de Tk."""

from __future__ import annotations


def parse_tags(raw: str) -> list[str]:
    parts = raw.replace(",", " ").split()
    return [p for p in parts if p]


def truncate(text: str, limit: int = 48) -> str:
    text = text.replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"
