"""Tipos compartilhados do pipeline CMIV → Anki."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class PhrasePair:
    """Par frase em inglês + tradução em português."""

    english: str
    portuguese: str
    index: int = 0


@dataclass(frozen=True)
class AudioMatch:
    """Resultado do casamento frase ↔ arquivo MP3."""

    path: Path | None
    score: float
    confidence: str  # high | medium | low | none
    warning: str | None = None


@dataclass
class CardPlan:
    """Carta planejada (preview / dry-run / criação)."""

    pair: PhrasePair
    match: AudioMatch
    front: str
    back: str
    note: str = ""
    skipped: bool = False
    skip_reason: str | None = None


@dataclass
class RunSummary:
    """Resumo final da execução."""

    pairs_found: int = 0
    matched: int = 0
    unmatched: int = 0
    low_confidence: int = 0
    skipped: int = 0
    created: int = 0
    exported: int = 0
    errors: list[str] = field(default_factory=list)
