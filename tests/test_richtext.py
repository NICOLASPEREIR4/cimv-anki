from __future__ import annotations

import tkinter as tk

import pytest

from cmiv_anki.gui.richtext import (
    apply_color,
    configure_rich_tags,
    html_to_spans,
    looks_like_html,
    set_text_from_html,
    text_widget_to_html,
    toggle_tag,
)
from cmiv_anki.pipeline import build_back


@pytest.fixture()
def text_widget():
    root = tk.Tk()
    root.withdraw()
    w = tk.Text(root)
    configure_rich_tags(w)
    yield w
    root.destroy()


def test_looks_like_html() -> None:
    assert looks_like_html("<b>x</b>")
    assert not looks_like_html("texto simples")


def test_html_to_spans_bold() -> None:
    plain, spans = html_to_spans("<b>oi</b>")
    assert plain == "oi"
    assert any(t == "bold" and s == 0 and e == 2 for s, e, t, _ in spans)


def test_roundtrip_bold(text_widget: tk.Text) -> None:
    set_text_from_html(text_widget, "hello")
    text_widget.tag_add("sel", "1.0", "1.5")
    assert toggle_tag(text_widget, "bold")
    html = text_widget_to_html(text_widget)
    assert "<b>" in html
    assert "hello" in html


def test_roundtrip_color(text_widget: tk.Text) -> None:
    set_text_from_html(text_widget, "abc")
    text_widget.tag_add("sel", "1.0", "1.3")
    assert apply_color(text_widget, "fg", "#E53935")
    html = text_widget_to_html(text_widget)
    assert "color:#E53935" in html or "color:#e53935" in html.lower()


def test_build_back_plain_and_html() -> None:
    assert build_back("PT", "nota") == "PT<br><br>Nota:<br>nota"
    assert build_back("PT", "<b>nota</b>") == "PT<br><br>Nota:<br><b>nota</b>"
    assert build_back("PT", "a\nb") == "PT<br><br>Nota:<br>a<br>b"
