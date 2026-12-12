"""Exportação para arquivo tab-separated compatível com importação do Anki."""

from __future__ import annotations

from pathlib import Path

from cmiv_anki.models import CardPlan


def format_anki_txt(
    cards: list[CardPlan],
    *,
    deck: str,
    html: bool = True,
) -> str:
    """Gera conteúdo no formato de importação do Anki (Option A)."""
    lines = [
        "#separator:Tab",
        f"#html:{'true' if html else 'false'}",
        f"#deck:{deck}",
    ]
    for card in cards:
        if card.skipped:
            continue
        # Frente e verso separados por tab; sem tags por padrão.
        front = card.front.replace("\t", " ").replace("\n", "<br>")
        back = card.back.replace("\t", " ").replace("\n", "<br>")
        lines.append(f"{front}\t{back}")
    return "\n".join(lines) + "\n"


def write_anki_txt(path: Path, cards: list[CardPlan], *, deck: str) -> int:
    """Grava o arquivo e retorna quantas cartas foram exportadas."""
    content = format_anki_txt(cards, deck=deck)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return sum(1 for c in cards if not c.skipped)
