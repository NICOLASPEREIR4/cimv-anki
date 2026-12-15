from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from cmiv_anki.cli import main
from cmiv_anki.models import PhrasePair
from cmiv_anki.pipeline import build_back, build_front, plan_cards, summarize


def test_build_front_with_and_without_audio() -> None:
    assert build_front("Hi", "01 hi.mp3") == "[sound:01 hi.mp3] Hi"
    assert build_front("Hi", None) == "Hi"


def test_build_back_with_and_without_note() -> None:
    assert build_back("Eu vou.") == "Eu vou."
    assert build_back("Eu vou.", "  ") == "Eu vou."
    assert build_back("Eu vou.", "uso informal") == "Eu vou.<br><br>Nota:<br>uso informal"
    assert build_back("Eu vou.", "linha1\nlinha2") == "Eu vou.<br><br>Nota:<br>linha1<br>linha2"


def test_plan_and_summary(tmp_path: Path) -> None:
    audio = tmp_path / "41 Ill give him.mp3"
    audio.write_bytes(b"")
    pairs = [
        PhrasePair("I'll give him anything he wants!", "Eu vou dar a ele...", 1),
        PhrasePair("Completely unrelated zebra quantum", "Frase sem áudio", 2),
    ]
    plans = plan_cards(pairs, [audio])
    summary = summarize(plans)
    assert summary.pairs_found == 2
    assert summary.matched == 1
    assert summary.unmatched == 1


def test_default_tags_empty() -> None:
    from cmiv_anki.cli import build_parser

    args = build_parser().parse_args(
        ["--pdf", "a.pdf", "--audio-dir", "audios"]
    )
    assert args.tags == []


def test_dry_run_never_touches_anki(tmp_path: Path, capsys) -> None:
    pdf = tmp_path / "dummy.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    (audio_dir / "41 Ill give him.mp3").write_bytes(b"")

    pairs = [PhrasePair("I'll give him anything!", "Eu vou dar!", 1)]

    with (
        patch("cmiv_anki.pipeline.extract_pairs_from_pdf", return_value=pairs),
        patch("cmiv_anki.pipeline.AnkiClient") as client_cls,
    ):
        code = main(
            [
                "--pdf",
                str(pdf),
                "--audio-dir",
                str(audio_dir),
                "--dry-run",
            ]
        )
        assert code == 0
        client_cls.assert_not_called()

    out = capsys.readouterr().out
    assert "dry-run" in out.lower()
    assert "Áudios casados" in out or "casados" in out.lower()


def test_dry_run_with_export(tmp_path: Path) -> None:
    pdf = tmp_path / "dummy.pdf"
    pdf.write_bytes(b"%PDF")
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    (audio_dir / "41 Ill give him.mp3").write_bytes(b"")
    export_path = tmp_path / "out.txt"
    pairs = [PhrasePair("I'll give him anything!", "Eu vou dar!", 1)]

    with patch("cmiv_anki.pipeline.extract_pairs_from_pdf", return_value=pairs):
        code = main(
            [
                "--pdf",
                str(pdf),
                "--audio-dir",
                str(audio_dir),
                "--dry-run",
                "--export-txt",
                str(export_path),
                "--deck",
                "CIMV 5.0::Test",
            ]
        )
    assert code == 0
    content = export_path.read_text(encoding="utf-8")
    assert "#separator:Tab" in content
    assert "[sound:41 Ill give him.mp3]" in content


def test_real_mode_uses_client(tmp_path: Path) -> None:
    pdf = tmp_path / "dummy.pdf"
    pdf.write_bytes(b"%PDF")
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    mp3 = audio_dir / "41 Ill give him.mp3"
    mp3.write_bytes(b"ID3")
    pairs = [PhrasePair("I'll give him anything!", "Eu vou dar!", 1)]

    mock_client = MagicMock()
    mock_client.version.return_value = 6
    mock_client.ensure_deck.return_value = False
    mock_client.model_names.return_value = ["Básico"]
    mock_client.model_field_names.return_value = ["Frente", "Verso"]
    mock_client.store_media_file.return_value = mp3.name
    mock_client.add_note.return_value = 12345

    with (
        patch("cmiv_anki.pipeline.extract_pairs_from_pdf", return_value=pairs),
        patch("cmiv_anki.pipeline.AnkiClient", return_value=mock_client),
    ):
        code = main(
            [
                "--pdf",
                str(pdf),
                "--audio-dir",
                str(audio_dir),
                "--deck",
                "CIMV 5.0",
            ]
        )

    assert code == 0
    mock_client.version.assert_called_once()
    mock_client.ensure_deck.assert_called_once_with("CIMV 5.0")
    mock_client.store_media_file.assert_called_once()
    mock_client.add_note.assert_called_once()
    note_kwargs = mock_client.add_note.call_args.kwargs
    assert note_kwargs["tags"] == []
    assert "Frente" in note_kwargs["fields"]
    assert "Verso" in note_kwargs["fields"]
