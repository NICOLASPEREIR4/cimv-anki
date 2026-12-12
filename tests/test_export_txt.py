from __future__ import annotations

from pathlib import Path

from cmiv_anki.export_txt import format_anki_txt, write_anki_txt
from cmiv_anki.models import AudioMatch, CardPlan, PhrasePair


def _card(en: str, pt: str, audio: str | None = None, skipped: bool = False) -> CardPlan:
    path = Path(audio) if audio else None
    match = AudioMatch(
        path=path,
        score=0.9 if path else 0.0,
        confidence="high" if path else "none",
    )
    front = f"[sound:{path.name}] {en}" if path else en
    return CardPlan(
        pair=PhrasePair(english=en, portuguese=pt, index=1),
        match=match,
        front=front,
        back=pt,
        skipped=skipped,
    )


def test_format_includes_anki_headers() -> None:
    cards = [
        _card("Hello", "Olá", "01 hello.mp3"),
        _card("World", "Mundo", "02 world.mp3"),
    ]
    text = format_anki_txt(cards, deck="CIMV 5.0::Test")
    assert text.startswith("#separator:Tab\n")
    assert "#html:true" in text
    assert "#deck:CIMV 5.0::Test" in text
    assert "[sound:01 hello.mp3] Hello\tOlá" in text
    assert "[sound:02 world.mp3] World\tMundo" in text


def test_skipped_cards_omitted() -> None:
    cards = [
        _card("Keep", "Manter", "01 keep.mp3"),
        _card("Skip", "Pular", skipped=True),
    ]
    text = format_anki_txt(cards, deck="Deck")
    assert "Keep" in text
    assert "Skip" not in text


def test_write_anki_txt(tmp_path: Path) -> None:
    out = tmp_path / "out" / "cards.txt"
    n = write_anki_txt(out, [_card("A", "B", "a.mp3")], deck="D")
    assert n == 1
    assert out.exists()
    assert "#deck:D" in out.read_text(encoding="utf-8")
