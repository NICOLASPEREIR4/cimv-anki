from __future__ import annotations

import tkinter as tk

import pytest

from cmiv_anki.gui.edit_shortcuts import paste_plain, strip_to_plain_text


def test_strip_to_plain_text_removes_html() -> None:
    raw = "<b>Hello</b> &amp; <i>world</i><br>line2"
    assert strip_to_plain_text(raw) == "Hello & world\nline2"


def test_strip_to_plain_text_plain_unchanged() -> None:
    assert strip_to_plain_text("só texto") == "só texto"


def test_strip_to_plain_text_empty() -> None:
    assert strip_to_plain_text("") == ""


@pytest.fixture()
def text_widget():
    root = tk.Tk()
    root.withdraw()
    w = tk.Text(root, undo=True)
    yield w
    root.destroy()


def test_paste_plain_inserts_stripped_text(text_widget: tk.Text) -> None:
    text_widget.insert("1.0", "prefix ")
    text_widget.clipboard_clear()
    text_widget.clipboard_append("<b>colado</b>")
    text_widget.mark_set("insert", "end-1c")
    paste_plain(text_widget)
    assert text_widget.get("1.0", "end-1c") == "prefix colado"


def test_paste_plain_replaces_selection(text_widget: tk.Text) -> None:
    text_widget.insert("1.0", "abc")
    text_widget.tag_add("sel", "1.0", "1.3")
    text_widget.clipboard_clear()
    text_widget.clipboard_append("<p>novo</p>")
    paste_plain(text_widget)
    assert text_widget.get("1.0", "end-1c") == "novo"
