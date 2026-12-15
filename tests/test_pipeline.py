from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from cmiv_anki.models import PhrasePair
from cmiv_anki.pipeline import (
    AnkiConnectError,
    PipelineConfig,
    build_plan,
    check_anki,
    create_in_anki,
    export_plans,
)


def test_build_plan_offline(tmp_path: Path) -> None:
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF")
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    (audio_dir / "41 Ill give him.mp3").write_bytes(b"")
    pairs = [PhrasePair("I'll give him anything!", "Eu vou dar!", 1)]

    with patch("cmiv_anki.pipeline.extract_pairs_from_pdf", return_value=pairs):
        result = build_plan(
            PipelineConfig(pdf=pdf, audio_dir=audio_dir)
        )

    assert result.summary.pairs_found == 1
    assert result.summary.matched == 1
    assert result.audio_count == 1


def test_export_plans(tmp_path: Path) -> None:
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF")
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    (audio_dir / "41 Ill give him.mp3").write_bytes(b"")
    pairs = [PhrasePair("I'll give him anything!", "Eu vou dar!", 1)]
    out = tmp_path / "out.txt"

    with patch("cmiv_anki.pipeline.extract_pairs_from_pdf", return_value=pairs):
        result = build_plan(PipelineConfig(pdf=pdf, audio_dir=audio_dir))
        result = export_plans(result, out, deck="CIMV 5.0::T")

    assert result.summary.exported == 1
    assert "#deck:CIMV 5.0::T" in out.read_text(encoding="utf-8")


def test_check_anki_ok() -> None:
    mock = MagicMock()
    mock.version.return_value = 6
    with patch("cmiv_anki.pipeline.AnkiClient", return_value=mock):
        ok, msg = check_anki("http://127.0.0.1:8765")
    assert ok is True
    assert "6" in msg


def test_check_anki_fail() -> None:
    mock = MagicMock()
    mock.version.side_effect = AnkiConnectError("offline")
    with patch("cmiv_anki.pipeline.AnkiClient", return_value=mock):
        ok, msg = check_anki("http://127.0.0.1:8765")
    assert ok is False
    assert "offline" in msg


def test_create_in_anki(tmp_path: Path) -> None:
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF")
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    mp3 = audio_dir / "41 Ill give him.mp3"
    mp3.write_bytes(b"x")
    pairs = [PhrasePair("I'll give him anything!", "Eu vou dar!", 1)]

    mock = MagicMock()
    mock.version.return_value = 6
    mock.ensure_deck.return_value = True
    mock.store_media_file.return_value = mp3.name
    mock.add_note.return_value = 1

    with (
        patch("cmiv_anki.pipeline.extract_pairs_from_pdf", return_value=pairs),
        patch("cmiv_anki.pipeline.AnkiClient", return_value=mock),
    ):
        config = PipelineConfig(pdf=pdf, audio_dir=audio_dir, deck="D")
        planned = build_plan(config)
        result = create_in_anki(config, planned)

    assert result.summary.created == 1
    mock.add_note.assert_called_once()


def test_gui_tag_parser() -> None:
    from cmiv_anki.gui.utils import parse_tags

    assert parse_tags("") == []
    assert parse_tags("a, b  c") == ["a", "b", "c"]


def test_missing_pdf(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        build_plan(
            PipelineConfig(pdf=tmp_path / "no.pdf", audio_dir=tmp_path)
        )
