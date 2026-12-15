"""Atalhos de teclado para campos tk.Text da edição de cartas."""

from __future__ import annotations

import html
import re
import sys
import tkinter as tk
from tkinter import simpledialog


def mod_prefix() -> str:
    return "Command" if sys.platform == "darwin" else "Control"


def strip_to_plain_text(raw: str) -> str:
    """Remove HTML/tags e devolve texto puro (para colar sem formatação)."""
    if not raw:
        return ""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</p\s*>", "\n", text)
    text = re.sub(r"(?i)</div\s*>", "\n", text)
    text = re.sub(r"(?i)</li\s*>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    # Evita excesso de linhas em branco vindas do HTML
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip("\n")


def paste_plain(text: tk.Text) -> None:
    """Cola o clipboard como texto puro, substituindo a seleção se houver."""
    try:
        raw = text.clipboard_get()
    except tk.TclError:
        return
    plain = strip_to_plain_text(str(raw))
    try:
        text.delete("sel.first", "sel.last")
    except tk.TclError:
        pass
    text.insert("insert", plain)
    text.edit_separator()


def _delete_prev_word(text: tk.Text) -> str:
    text.delete("insert-1c wordstart", "insert")
    return "break"


def _delete_next_word(text: tk.Text) -> str:
    text.delete("insert", "insert wordend")
    return "break"


def _safe_undo(text: tk.Text) -> str:
    try:
        text.edit_undo()
    except tk.TclError:
        pass
    return "break"


def _safe_redo(text: tk.Text) -> str:
    try:
        text.edit_redo()
    except tk.TclError:
        pass
    return "break"


def _find_in_text(text: tk.Text) -> None:
    needle = simpledialog.askstring("Localizar", "Procurar:", parent=text.winfo_toplevel())
    if not needle:
        return
    start = text.index("insert")
    pos = text.search(needle, start, stopindex="end", nocase=True)
    if not pos:
        pos = text.search(needle, "1.0", stopindex=start, nocase=True)
    if not pos:
        return
    end = f"{pos}+{len(needle)}c"
    text.tag_remove("sel", "1.0", "end")
    text.tag_add("sel", pos, end)
    text.mark_set("insert", end)
    text.see(pos)


def _replace_in_text(text: tk.Text) -> None:
    top = text.winfo_toplevel()
    needle = simpledialog.askstring("Substituir", "Localizar:", parent=top)
    if not needle:
        return
    replacement = simpledialog.askstring("Substituir", "Substituir por:", parent=top)
    if replacement is None:
        return

    content = text.get("1.0", "end-1c")
    # Substituição case-insensitive simples
    pattern = re.compile(re.escape(needle), re.IGNORECASE)
    new_content, n = pattern.subn(replacement, content)
    if n == 0:
        return
    text.delete("1.0", "end")
    text.insert("1.0", new_content)
    text.edit_separator()


def bind_card_edit_shortcuts(text: tk.Text) -> None:
    """Liga atalhos de edição/formatação no widget Text da carta."""
    from cmiv_anki.gui.richtext import toggle_tag

    text.configure(undo=True, autoseparators=True, maxundo=0)

    mod = mod_prefix()

    def on_bold(_event: tk.Event) -> str:
        toggle_tag(text, "bold")
        return "break"

    def on_italic(_event: tk.Event) -> str:
        toggle_tag(text, "italic")
        return "break"

    def on_underline(_event: tk.Event) -> str:
        toggle_tag(text, "underline")
        return "break"

    def on_paste_plain(_event: tk.Event) -> str:
        paste_plain(text)
        return "break"

    def on_undo(_event: tk.Event) -> str:
        return _safe_undo(text)

    def on_redo(_event: tk.Event) -> str:
        return _safe_redo(text)

    def on_find(_event: tk.Event) -> str:
        _find_in_text(text)
        return "break"

    def on_replace(_event: tk.Event) -> str:
        _replace_in_text(text)
        return "break"

    text.bind(f"<{mod}-b>", on_bold)
    text.bind(f"<{mod}-B>", on_bold)
    text.bind(f"<{mod}-i>", on_italic)
    text.bind(f"<{mod}-I>", on_italic)
    text.bind(f"<{mod}-u>", on_underline)
    text.bind(f"<{mod}-U>", on_underline)

    text.bind(f"<{mod}-Shift-v>", on_paste_plain)
    text.bind(f"<{mod}-Shift-V>", on_paste_plain)

    text.bind(f"<{mod}-z>", on_undo)
    text.bind(f"<{mod}-Z>", on_undo)
    text.bind(f"<{mod}-y>", on_redo)
    text.bind(f"<{mod}-Y>", on_redo)
    text.bind(f"<{mod}-Shift-z>", on_redo)
    text.bind(f"<{mod}-Shift-Z>", on_redo)

    text.bind(f"<{mod}-f>", on_find)
    text.bind(f"<{mod}-F>", on_find)
    text.bind(f"<{mod}-h>", on_replace)
    text.bind(f"<{mod}-H>", on_replace)

    # Windows / Linux: apagar palavra
    if sys.platform != "darwin":
        text.bind("<Control-BackSpace>", lambda e: _delete_prev_word(text))
        text.bind("<Control-Delete>", lambda e: _delete_next_word(text))
