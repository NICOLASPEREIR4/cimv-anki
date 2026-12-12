from __future__ import annotations

from pathlib import Path

from cmiv_anki.audio_match import (
    ACCEPT_THRESHOLD,
    find_best_audio,
    normalize_text,
)


def test_normalize_strips_quotes_and_punct() -> None:
    assert normalize_text("“I'll give him!”") == "i'll give him"


def test_matches_course_style_filenames(tmp_path: Path) -> None:
    files = [
        tmp_path / "41 Ill give him.mp3",
        tmp_path / "42 hes a good man.mp3",
        tmp_path / "43 then she went.mp3",
    ]
    for f in files:
        f.write_bytes(b"")

    match = find_best_audio("“I'll give him anything he wants!”", files)
    assert match.path is not None
    assert match.path.name == "41 Ill give him.mp3"
    assert match.score >= ACCEPT_THRESHOLD
    assert match.confidence in {"high", "medium", "low"}


def test_avoids_reusing_same_file(tmp_path: Path) -> None:
    files = [
        tmp_path / "41 Ill give him.mp3",
        tmp_path / "50 as soon as.mp3",
    ]
    for f in files:
        f.write_bytes(b"")

    first = find_best_audio("I'll give him anything he wants!", files)
    assert first.path == files[0]
    second = find_best_audio(
        "I'll give him anything he wants!",
        files,
        used={files[0]},
    )
    # Sem outro candidato bom → unmatched
    assert second.path is None or second.path != files[0]


def test_unmatched_warns_clearly(tmp_path: Path) -> None:
    files = [tmp_path / "99 completely unrelated topic.mp3"]
    files[0].write_bytes(b"")
    match = find_best_audio("She handed everything over to the old soldier", files)
    assert match.path is None
    assert match.confidence == "none"
    assert match.warning is not None
    assert "confiança" in match.warning.lower() or "score" in match.warning.lower()


def test_empty_audio_list() -> None:
    match = find_best_audio("Hello there friend", [])
    assert match.path is None
    assert match.warning is not None
