from __future__ import annotations

from pathlib import Path

import pytest

from cmiv_anki.pdf_extract import (
    PdfExtractError,
    extract_pairs_from_lines,
    extract_pairs_from_pdf,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _sample_lines() -> list[str]:
    return [
        line.strip()
        for line in (FIXTURES / "sample_lines.txt").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_extract_pairs_from_sample_lines() -> None:
    pairs = extract_pairs_from_lines(_sample_lines())
    assert len(pairs) == 10
    assert "give him" in pairs[0].english.lower()
    assert "vou dar" in pairs[0].portuguese.lower()
    assert pairs[0].index == 1
    assert pairs[-1].index == 10


def test_headers_are_skipped() -> None:
    pairs = extract_pairs_from_lines(_sample_lines())
    joined_en = " ".join(p.english.lower() for p in pairs)
    assert "texto linha a linha" not in joined_en
    assert "cimv" not in joined_en


def test_empty_lines_fail_clearly(tmp_path: Path) -> None:
    # PDF mínimo inválido: arquivo inexistente
    with pytest.raises(PdfExtractError, match="não encontrado"):
        extract_pairs_from_pdf(tmp_path / "missing.pdf")


def test_headers_only_yield_no_pairs() -> None:
    pairs = extract_pairs_from_lines(["Texto linha a linha", "CIMV 5.0", "Página 1"])
    assert pairs == []


def test_rejects_en_followed_by_en() -> None:
    lines = [
        "He said he would return soon.",
        "She said she would wait for him.",
        "Ele disse que voltaria logo.",
    ]
    # A segunda linha é EN; o parser não deve casar EN+EN como par.
    pairs = extract_pairs_from_lines(lines)
    for pair in pairs:
        assert "she said she would" not in pair.portuguese.lower()
