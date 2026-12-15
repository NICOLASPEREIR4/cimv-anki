"""Barra de formatação estilo Anki para campos tk.Text."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import colorchooser
from typing import Any

try:
    import customtkinter as ctk
except ImportError as exc:  # pragma: no cover
    raise SystemExit("customtkinter necessário") from exc

from cmiv_anki.gui import theme as T
from cmiv_anki.gui import richtext as rt

PRESET_COLORS = [
    "#000000",
    "#FFFFFF",
    "#E53935",
    "#FB8C00",
    "#FDD835",
    "#43A047",
    "#1E88E5",
    "#8E24AA",
    "#00ACC1",
    "#6D4C41",
    "#78909C",
    "#2DD4A8",
]


class FormatToolbar(ctk.CTkFrame):
    def __init__(
        self,
        master: Any,
        *,
        on_status: Callable[[str], None] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self._target: tk.Text | None = None
        self._on_status = on_status or (lambda _s: None)
        self._popup: ctk.CTkToplevel | None = None
        self._last_fg = "#E53935"
        self._last_bg = "#FDD835"

        self._build()

    def set_target(self, widget: tk.Text | None) -> None:
        self._target = widget

    def _build(self) -> None:
        # Altura compacta — evita faixa alta vazia em volta dos botões.
        self.configure(fg_color="transparent", height=34)
        self.pack_propagate(False)

        bar = ctk.CTkFrame(self, fg_color=T.PILL_BG, corner_radius=6, height=32)
        bar.pack(fill="x", pady=0)
        bar.pack_propagate(False)

        def btn(text: str, cmd: Callable, width: int = 28) -> ctk.CTkButton:
            b = ctk.CTkButton(
                bar,
                text=text,
                width=width,
                height=24,
                fg_color=T.BTN_SECONDARY,
                hover_color=T.BTN_SECONDARY_HOVER,
                text_color=T.TEXT,
                font=ctk.CTkFont(size=11, weight="bold"),
                command=cmd,
            )
            b.pack(side="left", padx=1, pady=4)
            return b

        btn("B", lambda: self._toggle("bold"))
        btn("I", lambda: self._toggle("italic"))
        btn("U", lambda: self._toggle("underline"))
        btn("x²", lambda: self._toggle("sup"))
        btn("x₂", lambda: self._toggle("sub"))

        ctk.CTkFrame(bar, width=1, height=18, fg_color=T.CARD_BORDER).pack(
            side="left", padx=3, pady=7
        )

        btn("A", lambda: self._apply_color("fg", self._last_fg), width=24)
        btn("▾", lambda: self._open_color_popup("fg"), width=18)
        btn("🖍", lambda: self._apply_color("bg", self._last_bg), width=24)
        btn("▾", lambda: self._open_color_popup("bg"), width=18)
        btn("⌫", self._clear_all, width=24)
        btn("▾", self._open_clear_popup, width=18)

        ctk.CTkFrame(bar, width=1, height=18, fg_color=T.CARD_BORDER).pack(
            side="left", padx=3, pady=7
        )

        btn("•", lambda: self._list("ul"), width=24)
        btn("1.", lambda: self._list("ol"), width=24)
        btn("≡", self._open_align_popup, width=24)

    def _need_target(self) -> tk.Text | None:
        if self._target is None:
            self._on_status("Clique em um campo de texto (EN / PT / Nota).")
            return None
        return self._target

    def _toggle(self, tag: str) -> None:
        text = self._need_target()
        if text is None:
            return
        if not rt.toggle_tag(text, tag):
            self._on_status("Selecione o texto para formatar.")
        else:
            self._on_status("")

    def _apply_color(self, kind: str, color: str) -> None:
        text = self._need_target()
        if text is None:
            return
        if not rt.apply_color(text, kind, color):
            self._on_status("Selecione o texto para colorir.")
        else:
            if kind == "fg":
                self._last_fg = color
            else:
                self._last_bg = color
            self._on_status("")

    def _list(self, kind: str) -> None:
        text = self._need_target()
        if text is None:
            return
        rt.toggle_list(text, kind)
        self._on_status("")

    def _clear_all(self) -> None:
        text = self._need_target()
        if text is None:
            return
        if not rt.clear_formats(text, None):
            self._on_status("Selecione o texto para limpar a formatação.")
        else:
            self._on_status("Formatação removida.")

    def _close_popup(self) -> None:
        if self._popup is not None:
            try:
                self._popup.destroy()
            except tk.TclError:
                pass
            self._popup = None

    def _open_color_popup(self, kind: str) -> None:
        self._close_popup()
        pop = ctk.CTkToplevel(self)
        self._popup = pop
        pop.title("Cor" if kind == "fg" else "Destaque")
        pop.geometry("280x200")
        pop.configure(fg_color=T.CARD)
        pop.transient(self.winfo_toplevel())
        pop.attributes("-topmost", True)

        ctk.CTkLabel(
            pop,
            text="Cor do texto" if kind == "fg" else "Cor de destaque",
            text_color=T.TEXT,
        ).pack(pady=(12, 8))

        grid = ctk.CTkFrame(pop, fg_color="transparent")
        grid.pack(padx=12, pady=4)

        def pick(c: str) -> None:
            self._apply_color(kind, c)
            self._close_popup()

        for i, c in enumerate(PRESET_COLORS):
            b = ctk.CTkButton(
                grid,
                text="",
                width=28,
                height=28,
                fg_color=c,
                hover_color=c,
                border_width=1,
                border_color=T.CARD_BORDER,
                command=lambda col=c: pick(col),
            )
            b.grid(row=i // 6, column=i % 6, padx=3, pady=3)

        def more() -> None:
            initial = self._last_fg if kind == "fg" else self._last_bg
            result = colorchooser.askcolor(color=initial, title="Escolher cor")
            if result and result[1]:
                pick(result[1])
            else:
                self._close_popup()

        ctk.CTkButton(
            pop,
            text="Mais cores…",
            fg_color=T.BTN_SECONDARY,
            hover_color=T.BTN_SECONDARY_HOVER,
            command=more,
        ).pack(pady=12)

    def _open_clear_popup(self) -> None:
        self._close_popup()
        pop = ctk.CTkToplevel(self)
        self._popup = pop
        pop.title("Remover formatação")
        pop.geometry("280x360")
        pop.configure(fg_color=T.CARD)
        pop.transient(self.winfo_toplevel())
        pop.attributes("-topmost", True)

        ctk.CTkLabel(pop, text="Remover da seleção:", text_color=T.TEXT).pack(
            anchor="w", padx=14, pady=(12, 6)
        )

        opts = [
            ("bold", "Texto em negrito"),
            ("italic", "Texto em itálico"),
            ("underline", "Sublinhar texto"),
            ("sup", "Sobrescrito"),
            ("sub", "Subscrito"),
            ("fg", "Cor do texto"),
            ("bg", "Cor de destaque"),
            ("list", "Listas"),
            ("align", "Alinhamento"),
        ]
        vars_map: dict[str, tk.BooleanVar] = {}
        for key, label in opts:
            var = tk.BooleanVar(value=True)
            vars_map[key] = var
            ctk.CTkCheckBox(
                pop,
                text=label,
                variable=var,
                fg_color=T.ACCENT,
                hover_color=T.ACCENT_HOVER,
                text_color=T.TEXT_MUTED,
            ).pack(anchor="w", padx=16, pady=2)

        def apply() -> None:
            text = self._need_target()
            if text is None:
                return
            which = {k for k, v in vars_map.items() if v.get()}
            if not rt.clear_formats(text, which):
                self._on_status("Selecione o texto para limpar a formatação.")
            else:
                self._on_status("Formatação removida.")
            self._close_popup()

        ctk.CTkButton(
            pop,
            text="Aplicar",
            fg_color=T.ACCENT,
            hover_color=T.ACCENT_HOVER,
            text_color=T.ACCENT_TEXT,
            command=apply,
        ).pack(pady=14)

    def _open_align_popup(self) -> None:
        self._close_popup()
        pop = ctk.CTkToplevel(self)
        self._popup = pop
        pop.title("Alinhamento")
        pop.geometry("200x160")
        pop.configure(fg_color=T.CARD)
        pop.transient(self.winfo_toplevel())
        pop.attributes("-topmost", True)

        def set_align(a: str) -> None:
            text = self._need_target()
            if text is None:
                return
            rt.apply_align(text, a)
            self._on_status("")
            self._close_popup()

        for label, val in (("Esquerda", "left"), ("Centro", "center"), ("Direita", "right")):
            ctk.CTkButton(
                pop,
                text=label,
                fg_color=T.BTN_SECONDARY,
                hover_color=T.BTN_SECONDARY_HOVER,
                command=lambda v=val: set_align(v),
            ).pack(fill="x", padx=16, pady=6)
