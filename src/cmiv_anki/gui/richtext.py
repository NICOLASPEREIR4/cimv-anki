"""Edição rich-text (tk.Text tags) ↔ HTML para campos Anki."""

from __future__ import annotations

import html
import re
import tkinter as tk
import tkinter.font as tkfont
from typing import Iterable

TOGGLE_TAGS = ("bold", "italic", "underline", "sup", "sub")
ALIGN_TAGS = ("align_left", "align_center", "align_right")
LIST_TAGS = ("list_ul", "list_ol")

_FORMAT_KINDS = {
    "bold",
    "italic",
    "underline",
    "sup",
    "sub",
    "fg",
    "bg",
    "list",
    "align",
}

_COLOR_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")


def _norm_hex(color: str) -> str:
    c = color.strip()
    if not c.startswith("#"):
        c = "#" + c
    return c.upper()


def configure_rich_tags(text: tk.Text, *, fg: str = "#e8eef4", size: int = 13) -> None:
    """Configura tags visuais no widget Text."""
    family = "Helvetica"
    base = tkfont.Font(font=(family, size))
    bold_f = tkfont.Font(font=(family, size, "bold"))
    italic_f = tkfont.Font(font=(family, size, "italic"))
    bold_italic_f = tkfont.Font(font=(family, size, "bold", "italic"))
    small = tkfont.Font(font=(family, max(9, size - 3)))

    text.configure(font=base, foreground=fg, insertbackground=fg)
    text.tag_configure("bold", font=bold_f)
    text.tag_configure("italic", font=italic_f)
    text.tag_configure("bold_italic", font=bold_italic_f)
    text.tag_configure("underline", underline=True)
    text.tag_configure("sup", offset=4, font=small)
    text.tag_configure("sub", offset=-3, font=small)
    text.tag_configure("align_left", justify="left")
    text.tag_configure("align_center", justify="center")
    text.tag_configure("align_right", justify="right")
    text.tag_configure("list_ul", lmargin1=16, lmargin2=16)
    text.tag_configure("list_ol", lmargin1=16, lmargin2=16)


def _selection_range(text: tk.Text) -> tuple[str, str] | None:
    try:
        return text.index("sel.first"), text.index("sel.last")
    except tk.TclError:
        return None


def selection_required(text: tk.Text | None) -> tuple[str, str] | None:
    if text is None:
        return None
    return _selection_range(text)


def toggle_tag(text: tk.Text, tag: str) -> bool:
    """Toggle tag na seleção. Retorna False se não houver seleção."""
    rng = _selection_range(text)
    if rng is None:
        return False
    start, end = rng
    ranges = text.tag_ranges(tag)
    fully = False
    # Se o início da seleção já tem a tag, remove; senão adiciona.
    if tag in text.tag_names(start):
        fully = True
    if fully:
        text.tag_remove(tag, start, end)
    else:
        text.tag_add(tag, start, end)
        if tag in ("bold", "italic"):
            _sync_bold_italic(text, start, end)
    return True


def _sync_bold_italic(text: tk.Text, start: str, end: str) -> None:
    """Aplica tag composta bold_italic onde ambos estão presentes."""
    text.tag_remove("bold_italic", start, end)
    idx = start
    while text.compare(idx, "<", end):
        nxt = text.index(f"{idx}+1c")
        names = set(text.tag_names(idx))
        if "bold" in names and "italic" in names:
            text.tag_add("bold_italic", idx, nxt)
        idx = nxt


def apply_color(text: tk.Text, kind: str, color: str) -> bool:
    """kind: 'fg' ou 'bg'. Retorna False sem seleção."""
    rng = _selection_range(text)
    if rng is None:
        return False
    start, end = rng
    hex_c = _norm_hex(color)
    prefix = "fg_" if kind == "fg" else "bg_"
    # Remove cores anteriores na seleção
    for name in text.tag_names():
        if name.startswith(prefix):
            text.tag_remove(name, start, end)
    tag = f"{prefix}{hex_c}"
    if kind == "fg":
        text.tag_configure(tag, foreground=hex_c)
    else:
        text.tag_configure(tag, background=hex_c)
    text.tag_add(tag, start, end)
    return True


def clear_formats(text: tk.Text, which: Iterable[str] | None = None) -> bool:
    """Remove formatações da seleção. which=None remove todas."""
    rng = _selection_range(text)
    if rng is None:
        return False
    start, end = rng
    kinds = set(which) if which is not None else set(_FORMAT_KINDS)

    if "bold" in kinds:
        text.tag_remove("bold", start, end)
        text.tag_remove("bold_italic", start, end)
    if "italic" in kinds:
        text.tag_remove("italic", start, end)
        text.tag_remove("bold_italic", start, end)
    if "underline" in kinds:
        text.tag_remove("underline", start, end)
    if "sup" in kinds:
        text.tag_remove("sup", start, end)
    if "sub" in kinds:
        text.tag_remove("sub", start, end)
    if "fg" in kinds:
        for name in list(text.tag_names()):
            if name.startswith("fg_"):
                text.tag_remove(name, start, end)
    if "bg" in kinds:
        for name in list(text.tag_names()):
            if name.startswith("bg_"):
                text.tag_remove(name, start, end)
    if "list" in kinds:
        for tag in LIST_TAGS:
            text.tag_remove(tag, start, end)
        _strip_list_prefixes(text, start, end)
    if "align" in kinds:
        for tag in ALIGN_TAGS:
            text.tag_remove(tag, start, end)
    return True


def _line_bounds(text: tk.Text, index: str) -> tuple[str, str]:
    line = text.index(f"{index} linestart")
    end = text.index(f"{index} lineend")
    return line, end


def _selected_lines(text: tk.Text) -> list[tuple[str, str]]:
    rng = _selection_range(text)
    if rng is None:
        # linha do cursor
        cur = text.index("insert")
        return [_line_bounds(text, cur)]
    start, end = rng
    lines: list[tuple[str, str]] = []
    idx = text.index(f"{start} linestart")
    last = text.index(f"{end} linestart")
    while True:
        lines.append(_line_bounds(text, idx))
        if text.compare(idx, ">=", last):
            break
        idx = text.index(f"{idx}+1line linestart")
    return lines


def _strip_list_prefixes(text: tk.Text, start: str, end: str) -> None:
    lines = []
    idx = text.index(f"{start} linestart")
    last = text.index(f"{end} linestart")
    while True:
        lines.append(_line_bounds(text, idx))
        if text.compare(idx, ">=", last):
            break
        idx = text.index(f"{idx}+1line linestart")
    # De trás para frente para índices estáveis
    for line_start, line_end in reversed(lines):
        content = text.get(line_start, line_end)
        new = re.sub(r"^(•\s+|\d+\.\s+)", "", content)
        if new != content:
            text.delete(line_start, line_end)
            text.insert(line_start, new)


def toggle_list(text: tk.Text, kind: str) -> None:
    """kind: 'ul' ou 'ol'. Alterna lista nas linhas selecionadas / cursor."""
    tag = "list_ul" if kind == "ul" else "list_ol"
    other = "list_ol" if kind == "ul" else "list_ul"
    lines = _selected_lines(text)
    if not lines:
        return
    # Se todas já têm a tag, remove; senão aplica
    all_have = all(tag in text.tag_names(ls) for ls, _ in lines)
    for line_start, line_end in reversed(lines):
        content = text.get(line_start, line_end)
        stripped = re.sub(r"^(•\s+|\d+\.\s+)", "", content)
        text.tag_remove("list_ul", line_start, f"{line_end}+1c")
        text.tag_remove("list_ol", line_start, f"{line_end}+1c")
        if all_have:
            if stripped != content:
                text.delete(line_start, line_end)
                text.insert(line_start, stripped)
        else:
            prefix = "• " if kind == "ul" else "1. "
            # renumerar ol depois
            text.delete(line_start, line_end)
            text.insert(line_start, prefix + stripped)
            new_end = text.index(f"{line_start} lineend")
            text.tag_add(tag, line_start, f"{new_end}+1c")
            text.tag_remove(other, line_start, f"{new_end}+1c")
    if not all_have and kind == "ol":
        _renumber_ol(text)


def _renumber_ol(text: tk.Text) -> None:
    end_idx = text.index("end-1c")
    line = "1.0"
    n = 1
    while text.compare(line, "<=", end_idx):
        line_end = text.index(f"{line} lineend")
        if "list_ol" in text.tag_names(line):
            content = text.get(line, line_end)
            stripped = re.sub(r"^(•\s+|\d+\.\s+)", "", content)
            new = f"{n}. {stripped}"
            text.delete(line, line_end)
            text.insert(line, new)
            text.tag_add("list_ol", line, f"{line} lineend+1c")
            n += 1
        else:
            n = 1
        next_line = text.index(f"{line}+1line linestart")
        if text.compare(next_line, "==", line):
            break
        line = next_line


def apply_align(text: tk.Text, align: str) -> None:
    """align: left|center|right"""
    tag = f"align_{align}"
    if tag not in ALIGN_TAGS:
        return
    lines = _selected_lines(text)
    for line_start, line_end in lines:
        for t in ALIGN_TAGS:
            text.tag_remove(t, line_start, f"{line_end}+1c")
        text.tag_add(tag, line_start, f"{line_end}+1c")


# ── HTML serialization ──────────────────────────────────────────────────


def _tags_at(text: tk.Text, index: str) -> set[str]:
    return set(text.tag_names(index))


def _normalize_style_tags(tags: set[str]) -> set[str]:
    out = set(tags)
    if "bold_italic" in out:
        out.add("bold")
        out.add("italic")
        out.discard("bold_italic")
    return out


def _style_open(tags: set[str]) -> list[str]:
    tags = _normalize_style_tags(tags)
    opens: list[str] = []
    if "bold" in tags:
        opens.append("<b>")
    if "italic" in tags:
        opens.append("<i>")
    if "underline" in tags:
        opens.append("<u>")
    if "sup" in tags:
        opens.append("<sup>")
    if "sub" in tags:
        opens.append("<sub>")
    for t in sorted(tags):
        if t.startswith("fg_"):
            opens.append(f'<span style="color:{t[3:]}">')
        elif t.startswith("bg_"):
            opens.append(f'<span style="background-color:{t[3:]}">')
    return opens


def _style_close(tags: set[str]) -> list[str]:
    opens = _style_open(tags)
    result: list[str] = []
    for o in reversed(opens):
        if o.startswith("<span"):
            result.append("</span>")
        elif o == "<b>":
            result.append("</b>")
        elif o == "<i>":
            result.append("</i>")
        elif o == "<u>":
            result.append("</u>")
        elif o == "<sup>":
            result.append("</sup>")
        elif o == "<sub>":
            result.append("</sub>")
    return result


def text_widget_to_html(text: tk.Text) -> str:
    """Serializa o conteúdo do Text (com tags) para HTML Anki."""
    content = text.get("1.0", "end-1c")
    if not content:
        return ""

    parts: list[dict] = []
    line_no = 1
    total_lines = int(text.index("end-1c").split(".")[0])
    for line_no in range(1, total_lines + 1):
        line = f"{line_no}.0"
        line_end = f"{line_no}.end"
        tags_line = _tags_at(text, line)
        align = next((a for a in ALIGN_TAGS if a in tags_line), None)
        is_ul = "list_ul" in tags_line
        is_ol = "list_ol" in tags_line
        inline = _line_to_html(text, line, line_end)
        if is_ul or is_ol:
            inline = re.sub(r"^(•\s+|\d+\.\s+)", "", inline)
        parts.append({"inline": inline, "align": align, "ul": is_ul, "ol": is_ol})

    return _assemble_blocks(parts)


def _line_to_html(text: tk.Text, start: str, end: str) -> str:
    if text.compare(start, ">=", end):
        return ""
    out: list[str] = []
    idx = start
    prev_tags: set[str] = set()
    while text.compare(idx, "<", end):
        ch = text.get(idx)
        tags = {t for t in _tags_at(text, idx) if t in TOGGLE_TAGS or t.startswith("fg_") or t.startswith("bg_") or t == "bold_italic"}
        # Normalize bold_italic into bold+italic for style
        if "bold_italic" in tags:
            tags.add("bold")
            tags.add("italic")

        if tags != prev_tags:
            out.extend(_style_close(prev_tags))
            out.extend(_style_open(tags))
            prev_tags = tags

        if ch == "\n":
            out.append("<br>")
        else:
            out.append(html.escape(ch))
        idx = text.index(f"{idx}+1c")

    out.extend(_style_close(prev_tags))
    return "".join(out)


def _assemble_blocks(parts: list[dict]) -> str:
    if not parts:
        return ""
    chunks: list[str] = []
    i = 0
    while i < len(parts):
        p = parts[i]
        if p["ul"] or p["ol"]:
            tag = "ul" if p["ul"] else "ol"
            items: list[str] = []
            while i < len(parts) and parts[i]["ul" if tag == "ul" else "ol"]:
                items.append(f"<li>{parts[i]['inline']}</li>")
                i += 1
            block = f"<{tag}>{''.join(items)}</{tag}>"
            # alinhamento no bloco de lista
            chunks.append(block)
            continue

        # Agrupar linhas plain consecutivas
        lines: list[str] = []
        align = p["align"]
        while i < len(parts) and not parts[i]["ul"] and not parts[i]["ol"] and parts[i]["align"] == align:
            lines.append(parts[i]["inline"])
            i += 1
        body = "<br>".join(lines)
        if align and align != "align_left":
            a = align.replace("align_", "")
            body = f'<div style="text-align:{a}">{body}</div>'
        chunks.append(body)
    return "".join(chunks) if len(chunks) == 1 else "<br>".join(
        # Evitar juntar ul/ol com br errado: se chunk é lista, concat direto
        # Melhor: concatenar sem br entre lista e texto, com br entre textos
        _join_chunks(chunks)
    ) if False else _join_chunks(chunks)


def _join_chunks(chunks: list[str]) -> str:
    if not chunks:
        return ""
    out = chunks[0]
    for c in chunks[1:]:
        if c.startswith("<ul") or c.startswith("<ol") or out.endswith("</ul>") or out.endswith("</ol>"):
            out += c
        else:
            out += "<br>" + c
    return out


# ── HTML → Text ─────────────────────────────────────────────────────────


_TAG_RE = re.compile(
    r"(?P<br><br\s*/?>)|"
    r"(?P<open></?(?:b|strong|i|em|u|sup|sub|span|ul|ol|li|div)(?:\s[^>]*)?>)",
    re.IGNORECASE,
)


def looks_like_html(s: str) -> bool:
    return bool(re.search(r"</?[a-zA-Z][^>]*>", s or ""))


def set_text_from_html(text: tk.Text, raw: str) -> None:
    """Carrega HTML (ou plain) no widget Text com tags."""
    text.delete("1.0", "end")
    if not raw:
        return
    if not looks_like_html(raw):
        text.insert("1.0", raw)
        return

    plain, spans = html_to_spans(raw)
    text.insert("1.0", plain)
    for start_off, end_off, tag, extra in spans:
        start = f"1.0+{start_off}c"
        end = f"1.0+{end_off}c"
        if tag.startswith("fg_"):
            text.tag_configure(tag, foreground=tag[3:])
        elif tag.startswith("bg_"):
            text.tag_configure(tag, background=tag[3:])
        text.tag_add(tag, start, end)
        if tag in ("bold", "italic"):
            _sync_bold_italic(text, start, end)


def html_to_spans(raw: str) -> tuple[str, list[tuple[int, int, str, dict]]]:
    """
    Converte HTML simples em texto plano + spans (start, end, tag, extra).
    """
    # Normaliza <br>
    s = re.sub(r"<br\s*/?>", "\n", raw, flags=re.I)
    # Lista: simplificar li
    s = re.sub(r"</?ul[^>]*>", "", s, flags=re.I)
    s = re.sub(r"</?ol[^>]*>", "", s, flags=re.I)
    s = re.sub(r"<li[^>]*>", "• ", s, flags=re.I)
    s = re.sub(r"</li>", "\n", s, flags=re.I)

    plain_chars: list[str] = []
    spans: list[tuple[int, int, str, dict]] = []
    stack: list[tuple[str, int, dict]] = []  # tag, start_offset, extra

    i = 0
    while i < len(s):
        if s[i] == "<":
            m = re.match(r"</?([a-zA-Z]+)([^>]*)>", s[i:])
            if not m:
                plain_chars.append(s[i])
                i += 1
                continue
            full = m.group(0)
            name = m.group(1).lower()
            attrs = m.group(2) or ""
            closing = full.startswith("</")
            i += len(full)

            if name in ("br",):
                plain_chars.append("\n")
                continue

            if name == "div":
                if closing:
                    # fechar align
                    for j in range(len(stack) - 1, -1, -1):
                        if stack[j][0].startswith("align_"):
                            tag, start, _ = stack.pop(j)
                            spans.append((start, len(plain_chars), tag, {}))
                            break
                else:
                    am = re.search(r"text-align\s*:\s*(left|center|right)", attrs, re.I)
                    if am:
                        stack.append((f"align_{am.group(1).lower()}", len(plain_chars), {}))
                continue

            if name == "span":
                if closing:
                    for j in range(len(stack) - 1, -1, -1):
                        if stack[j][0].startswith("fg_") or stack[j][0].startswith("bg_"):
                            tag, start, _ = stack.pop(j)
                            spans.append((start, len(plain_chars), tag, {}))
                            break
                else:
                    cm = re.search(r"color\s*:\s*(#[0-9a-fA-F]{6})", attrs, re.I)
                    bm = re.search(r"background-color\s*:\s*(#[0-9a-fA-F]{6})", attrs, re.I)
                    if bm:
                        stack.append((f"bg_{bm.group(1).upper()}", len(plain_chars), {}))
                    if cm:
                        stack.append((f"fg_{cm.group(1).upper()}", len(plain_chars), {}))
                continue

            tag_map = {
                "b": "bold",
                "strong": "bold",
                "i": "italic",
                "em": "italic",
                "u": "underline",
                "sup": "sup",
                "sub": "sub",
            }
            if name not in tag_map:
                continue
            mapped = tag_map[name]
            if closing:
                for j in range(len(stack) - 1, -1, -1):
                    if stack[j][0] == mapped:
                        tag, start, _ = stack.pop(j)
                        spans.append((start, len(plain_chars), tag, {}))
                        break
            else:
                stack.append((mapped, len(plain_chars), {}))
            continue

        # entity
        if s[i] == "&":
            em = re.match(r"&([a-z]+|#\d+|#x[0-9a-f]+);", s[i:], re.I)
            if em:
                plain_chars.append(html.unescape(em.group(0)))
                i += len(em.group(0))
                continue

        plain_chars.append(s[i])
        i += 1

    # Fecha stack restante
    while stack:
        tag, start, _ = stack.pop()
        spans.append((start, len(plain_chars), tag, {}))

    # Marcar linhas com • como list_ul
    plain = "".join(plain_chars)
    # limpar newlines duplos de </li>
    plain = re.sub(r"\n+$", "", plain)
    offset = 0
    for line in plain.split("\n"):
        line_len = len(line)
        if line.startswith("• "):
            spans.append((offset, offset + line_len, "list_ul", {}))
        offset += line_len + 1

    return plain, spans


def note_to_back_fragment(note: str) -> str:
    """Prepara o fragmento da nota para build_back (HTML ou plain→br)."""
    cleaned = (note or "").strip()
    if not cleaned:
        return ""
    if looks_like_html(cleaned):
        return cleaned
    return cleaned.replace("\n", "<br>")
