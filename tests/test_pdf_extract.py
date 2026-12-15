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


def test_stops_at_texto_para_treinamento() -> None:
    lines = [
        "Texto linha a linha",
        "“I’ll give him anything he wants!”",
        "Eu vou dar a ele qualquer coisa que ele quiser!",
        "“as soon as I return to Heaven.”",
        "“assim que eu retornar ao céu”.",
        "Texto para treinamento:",
        "told the woman, “as soon as I return to Heaven.”",
        "=gjMxgDN2IzMxQjM",
    ]
    pairs = extract_pairs_from_lines(lines)
    assert len(pairs) == 2
    assert all("told the woman" not in p.english.lower() for p in pairs)
    assert all("=gjmx" not in p.portuguese.lower() for p in pairs)


def test_jack_hannaford_005_pdf_has_exactly_ten_pairs() -> None:
    pdf = FIXTURES / "PDF_Jack_Hannaford_005.pdf"
    pairs = extract_pairs_from_pdf(pdf)
    assert len(pairs) == 10
    assert pairs[0].index == 1
    assert pairs[-1].index == 10
    # Não deve haver o fragmento fantasma da seção “Texto para treinamento”.
    assert all(
        not p.english.lower().startswith("told the woman") for p in pairs
    )
    assert all("=gjmx" not in p.portuguese.lower() for p in pairs)
    assert "heaven" in pairs[-1].english.lower()
