"""Janela principal CMIV → Anki (CustomTkinter)."""

from __future__ import annotations

import json
import subprocess
import sys
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from cmiv_anki.models import PhrasePair
from cmiv_anki.pipeline import (
    DEFAULT_ANKI_URL,
    DEFAULT_BACK,
    DEFAULT_DECK,
    DEFAULT_FRONT,
    DEFAULT_MODEL,
    AnkiConnectError,
    PdfExtractError,
    PipelineConfig,
    PipelineResult,
    build_back,
    build_front,
    build_plan,
    create_in_anki,
    export_plans,
    list_decks,
    summarize,
)
from cmiv_anki.gui import theme as T
from cmiv_anki.gui.edit_shortcuts import bind_card_edit_shortcuts
from cmiv_anki.gui.format_toolbar import FormatToolbar
from cmiv_anki.gui.richtext import (
    configure_rich_tags,
    set_text_from_html,
    text_widget_to_html,
)
from cmiv_anki.gui.utils import play_audio_file, stop_audio, truncate
from cmiv_anki.gui.workers import run_in_thread

try:
    import customtkinter as ctk
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Dependência ausente: customtkinter.\n"
        "Instale com: pip install -e .   ou   pip install customtkinter"
    ) from exc

CONFIG_DIR = Path.home() / ".config" / "cmiv-anki"
UI_STATE_PATH = CONFIG_DIR / "ui.json"

_PLACEHOLDER_PDF = "Nenhum PDF selecionado"
_PLACEHOLDER_AUDIO = "Nenhuma pasta de áudios selecionada"
_EMPTY_PREVIEW = (
    "Nenhum cartão para exibir.\n"
    "Selecione os arquivos e clique em Pré-visualizar\n"
    "para conferir os cartões."
)


def _load_ui_state() -> dict[str, Any]:
    try:
        if UI_STATE_PATH.exists():
            return json.loads(UI_STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_ui_state(data: dict[str, Any]) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        UI_STATE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _path_display(raw: str, placeholder: str) -> str:
    raw = (raw or "").strip()
    if not raw or raw == ".":
        return placeholder
    return Path(raw).name


class CmivAnkiApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("CMIV → Anki")
        self.geometry("1100x720")
        self.minsize(960, 640)
        self.configure(fg_color=T.BG)

        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("dark-blue")

        self._result: PipelineResult | None = None
        self._busy = False
        self._selected_idx: int | None = None
        self._card_rows: list[ctk.CTkFrame] = []
        self._url_tooltip: ctk.CTkToplevel | None = None
        state = _load_ui_state()

        self.pdf_var = tk.StringVar(value=state.get("pdf", ""))
        self.audio_var = tk.StringVar(value=state.get("audio_dir", ""))
        self.deck_var = tk.StringVar(value=state.get("deck", DEFAULT_DECK))
        self.skip_var = tk.BooleanVar(value=bool(state.get("skip_unmatched", False)))
        self.status_var = tk.StringVar(value="Gere a prévia para habilitar a exportação e a criação.")
        self.anki_pill_var = tk.StringVar(value="○ AnkiConnect · verificando…")
        self.summary_var = tk.StringVar(value="")
        self.audio_label_detail_var = tk.StringVar(value="Áudio: —")
        self.pdf_label_var = tk.StringVar(value=_path_display(self.pdf_var.get(), _PLACEHOLDER_PDF))
        self.audio_label_var = tk.StringVar(
            value=_path_display(self.audio_var.get(), _PLACEHOLDER_AUDIO)
        )
        self._loading_card = False

        self.pdf_var.trace_add("write", lambda *_: self._sync_path_labels())
        self.audio_var.trace_add("write", lambda *_: self._sync_path_labels())

        self._build_layout()
        self.after(200, self._refresh_anki_status)

    # ── layout ──────────────────────────────────────────────────────────

    def _build_layout(self) -> None:
        root = ctk.CTkFrame(self, fg_color=T.BG, corner_radius=0)
        root.pack(fill="both", expand=True, padx=20, pady=16)
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(1, weight=1)

        self._build_header(root)
        self._build_body(root)
        self._build_footer(root)

    def _build_header(self, parent: ctk.CTkFrame) -> None:
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.grid_columnconfigure(0, weight=1)

        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="w")
        title_row = ctk.CTkFrame(brand, fg_color="transparent")
        title_row.pack(anchor="w")
        badge = ctk.CTkLabel(
            title_row,
            text="▣",
            text_color=T.ACCENT,
            font=ctk.CTkFont(size=22, weight="bold"),
        )
        badge.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            title_row,
            text="CMIV → Anki",
            text_color=T.TEXT,
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(side="left")
        ctk.CTkLabel(
            brand,
            text="Transforme PDFs e áudios em cartões de estudo.",
            text_color=T.TEXT_MUTED,
            font=ctk.CTkFont(size=13),
        ).pack(anchor="w", padx=(30, 0))

        actions = ctk.CTkFrame(header, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="e")

        self.anki_pill = ctk.CTkLabel(
            actions,
            textvariable=self.anki_pill_var,
            fg_color=T.PILL_BG,
            text_color=T.TEXT_MUTED,
            corner_radius=14,
            padx=12,
            pady=6,
            font=ctk.CTkFont(size=12),
            cursor="hand2",
        )
        self.anki_pill.pack(side="left", padx=(0, 8))
        self.anki_pill.bind("<Enter>", self._show_url_tooltip)
        self.anki_pill.bind("<Leave>", self._hide_url_tooltip)

        self.btn_open_anki = ctk.CTkButton(
            actions,
            text="↗  Ir para o Anki",
            width=140,
            height=32,
            fg_color=T.BTN_SECONDARY,
            hover_color=T.BTN_SECONDARY_HOVER,
            text_color=T.TEXT,
            command=self._open_anki_app,
        )
        self.btn_open_anki.pack(side="left")

    def _build_body(self, parent: ctk.CTkFrame) -> None:
        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=2, minsize=340)
        body.grid_columnconfigure(1, weight=3, minsize=420)
        body.grid_rowconfigure(0, weight=1)

        self._build_files_panel(body)
        self._build_preview_panel(body)

    def _section_title(self, parent: ctk.CTkFrame, number: str, title: str) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(14, 8))
        ctk.CTkLabel(
            row,
            text=number,
            text_color=T.ACCENT,
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            row,
            text=title,
            text_color=T.TEXT,
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(side="left")

    def _build_files_panel(self, parent: ctk.CTkFrame) -> None:
        panel = ctk.CTkFrame(parent, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.CARD_BORDER)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self._section_title(panel, "01", "Arquivos e baralho")

        form = ctk.CTkFrame(panel, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=16, pady=(4, 16))

        self._file_row(form, "PDF", self.pdf_label_var, self._browse_pdf, self._clear_pdf)
        self._file_row(form, "Áudios", self.audio_label_var, self._browse_audio, self._clear_audio)

        ctk.CTkButton(
            form,
            text="Limpar arquivos selecionados",
            height=32,
            fg_color=T.BTN_SECONDARY,
            hover_color=T.BTN_SECONDARY_HOVER,
            text_color=T.TEXT_MUTED,
            command=self._clear_all_files,
        ).pack(fill="x", pady=(12, 0))

        ctk.CTkLabel(form, text="Baralho de destino", text_color=T.TEXT_MUTED, anchor="w").pack(
            fill="x", pady=(12, 4)
        )
        initial_deck = self.deck_var.get().strip() or DEFAULT_DECK
        self.deck_combo = ctk.CTkComboBox(
            form,
            variable=self.deck_var,
            values=[initial_deck],
            fg_color=T.INPUT,
            border_color=T.CARD_BORDER,
            button_color=T.BTN_SECONDARY,
            button_hover_color=T.BTN_SECONDARY_HOVER,
            dropdown_fg_color=T.CARD,
            dropdown_hover_color=T.BTN_SECONDARY,
            text_color=T.TEXT,
            height=36,
        )
        self.deck_combo.pack(fill="x")

        ctk.CTkCheckBox(
            form,
            text="Pular cartas sem áudio correspondente",
            variable=self.skip_var,
            fg_color=T.ACCENT,
            hover_color=T.ACCENT_HOVER,
            text_color=T.TEXT_MUTED,
            border_color=T.CARD_BORDER,
        ).pack(anchor="w", pady=(16, 0))

    def _file_row(
        self,
        parent: ctk.CTkFrame,
        label: str,
        display_var: tk.StringVar,
        command: Callable[[], None],
        clear_command: Callable[[], None],
    ) -> None:
        ctk.CTkLabel(parent, text=label, text_color=T.TEXT_MUTED, anchor="w").pack(fill="x", pady=(8, 4))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure(0, weight=1)
        ctk.CTkEntry(
            row,
            textvariable=display_var,
            state="disabled",
            fg_color=T.INPUT,
            border_color=T.CARD_BORDER,
            text_color=T.TEXT,
            height=36,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        btn_label = "Selecionar PDF" if label == "PDF" else "Selecionar áudios"
        ctk.CTkButton(
            row,
            text=btn_label,
            width=130,
            height=36,
            fg_color=T.BTN_SECONDARY,
            hover_color=T.BTN_SECONDARY_HOVER,
            text_color=T.TEXT,
            command=command,
        ).grid(row=0, column=1, padx=(0, 6))
        ctk.CTkButton(
            row,
            text="✕",
            width=36,
            height=36,
            fg_color=T.BTN_SECONDARY,
            hover_color="#5a3030",
            text_color=T.TEXT_MUTED,
            command=clear_command,
        ).grid(row=0, column=2)

    def _build_preview_panel(self, parent: ctk.CTkFrame) -> None:
        panel = ctk.CTkFrame(parent, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.CARD_BORDER)
        panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        panel.grid_rowconfigure(1, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        self._section_title(panel, "02", "Pré-visualização")

        self.preview_stack = ctk.CTkFrame(panel, fg_color="transparent")
        self.preview_stack.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        self.empty_preview = ctk.CTkFrame(self.preview_stack, fg_color="transparent")
        self.empty_preview.pack(fill="both", expand=True)
        ctk.CTkLabel(
            self.empty_preview,
            text="◇",
            text_color=T.TEXT_DIM,
            font=ctk.CTkFont(size=36),
        ).pack(pady=(48, 8))
        ctk.CTkLabel(
            self.empty_preview,
            text=_EMPTY_PREVIEW,
            text_color=T.TEXT_MUTED,
            font=ctk.CTkFont(size=13),
            justify="center",
        ).pack()

        self.preview_content = ctk.CTkFrame(self.preview_stack, fg_color="transparent")
        self.preview_content.grid_columnconfigure(0, weight=1)
        self.preview_content.grid_rowconfigure(0, weight=1, minsize=120)
        self.preview_content.grid_rowconfigure(1, weight=2, minsize=200)

        self.card_list = ctk.CTkScrollableFrame(
            self.preview_content,
            fg_color=T.INPUT,
            corner_radius=8,
        )
        self.card_list.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        self._bind_mousewheel(self.card_list)

        # Painel de edição com rolagem própria (nota / campos não ficam cortados).
        detail = ctk.CTkScrollableFrame(
            self.preview_content,
            fg_color=T.BG_ELEVATED,
            corner_radius=8,
        )
        detail.grid(row=1, column=0, sticky="nsew", pady=(0, 4))
        self.detail_scroll = detail
        self._bind_mousewheel(detail)

        head = ctk.CTkFrame(detail, fg_color="transparent")
        head.pack(fill="x", padx=8, pady=(8, 4))
        ctk.CTkLabel(head, text="Carta selecionada", text_color=T.TEXT_MUTED, anchor="w").pack(
            side="left"
        )
        self.btn_delete_card = ctk.CTkButton(
            head,
            text="Excluir",
            width=80,
            height=28,
            fg_color=T.BTN_SECONDARY,
            hover_color="#5a3030",
            text_color=T.DANGER,
            state="disabled",
            command=self._on_delete_card,
        )
        self.btn_delete_card.pack(side="right")

        audio_row = ctk.CTkFrame(detail, fg_color="transparent")
        audio_row.pack(fill="x", padx=8, pady=(0, 6))
        ctk.CTkLabel(
            audio_row,
            textvariable=self.audio_label_detail_var,
            text_color=T.TEXT_MUTED,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)
        self.btn_play = ctk.CTkButton(
            audio_row,
            text="▶ Ouvir",
            width=90,
            height=28,
            fg_color=T.ACCENT,
            hover_color=T.ACCENT_HOVER,
            text_color=T.ACCENT_TEXT,
            state="disabled",
            command=self._on_play_audio,
        )
        self.btn_play.pack(side="right")

        self.format_toolbar = FormatToolbar(
            detail,
            on_status=lambda msg: self.status_var.set(msg) if msg else None,
        )
        self.format_toolbar.pack(fill="x", padx=8, pady=(2, 4))

        ctk.CTkLabel(detail, text="Inglês", text_color=T.TEXT_MUTED, anchor="w").pack(
            fill="x", padx=8, pady=(4, 2)
        )
        self.en_box = self._make_rich_text(detail, height=52, fg=T.TEXT, pady=(0, 0))

        ctk.CTkLabel(detail, text="Português", text_color=T.TEXT_MUTED, anchor="w").pack(
            fill="x", padx=8, pady=(6, 2)
        )
        self.pt_box = self._make_rich_text(detail, height=52, fg=T.ACCENT, pady=(0, 0))

        ctk.CTkLabel(detail, text="Nota (opcional)", text_color=T.TEXT_MUTED, anchor="w").pack(
            fill="x", padx=8, pady=(6, 2)
        )
        self.note_box = self._make_rich_text(detail, height=100, fg=T.TEXT, pady=(0, 16))
        self._set_detail_editable(False)

        ctk.CTkLabel(
            panel,
            textvariable=self.summary_var,
            text_color=T.TEXT_MUTED,
            anchor="w",
            font=ctk.CTkFont(size=12),
        ).pack(fill="x", padx=16, pady=(0, 12))

    def _build_footer(self, parent: ctk.CTkFrame) -> None:
        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        footer.grid_columnconfigure(0, weight=1)

        left = ctk.CTkFrame(footer, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(left, text="ⓘ", text_color=T.TEXT_MUTED).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(
            left,
            textvariable=self.status_var,
            text_color=T.TEXT_MUTED,
            font=ctk.CTkFont(size=12),
            anchor="w",
        ).pack(side="left")

        self.progress = ctk.CTkProgressBar(
            footer,
            mode="indeterminate",
            height=4,
            progress_color=T.ACCENT,
            fg_color=T.CARD_BORDER,
            width=120,
        )
        self.progress.grid(row=0, column=1, padx=12)
        self.progress.grid_remove()

        btns = ctk.CTkFrame(footer, fg_color="transparent")
        btns.grid(row=0, column=2, sticky="e")

        self.btn_export = ctk.CTkButton(
            btns,
            text="Exportar .txt",
            width=120,
            height=36,
            fg_color=T.BTN_SECONDARY,
            hover_color=T.BTN_SECONDARY_HOVER,
            text_color=T.TEXT,
            state="disabled",
            command=self._on_export,
        )
        self.btn_export.pack(side="left", padx=(0, 8))

        self.btn_create = ctk.CTkButton(
            btns,
            text="Criar no Anki",
            width=120,
            height=36,
            fg_color=T.BTN_SECONDARY,
            hover_color=T.BTN_SECONDARY_HOVER,
            text_color=T.TEXT,
            state="disabled",
            command=self._on_create,
        )
        self.btn_create.pack(side="left", padx=(0, 8))

        self.btn_preview = ctk.CTkButton(
            btns,
            text="◎  Pré-visualizar",
            width=150,
            height=36,
            fg_color=T.ACCENT,
            hover_color=T.ACCENT_HOVER,
            text_color=T.ACCENT_TEXT,
            font=ctk.CTkFont(weight="bold"),
            command=self._on_preview,
        )
        self.btn_preview.pack(side="left")

    # ── Anki app + tooltip ──────────────────────────────────────────────

    def _open_anki_app(self) -> None:
        try:
            if sys.platform == "darwin":
                subprocess.run(["open", "-a", "Anki"], check=True)
            elif sys.platform.startswith("win"):
                subprocess.run(["cmd", "/c", "start", "", "anki"], check=False, shell=False)
            else:
                subprocess.run(["anki"], check=True)
        except (OSError, subprocess.CalledProcessError):
            messagebox.showinfo(
                "Anki",
                "Não foi possível abrir o Anki automaticamente.\n"
                "Abra o aplicativo Anki manualmente.",
            )

    def _show_url_tooltip(self, _event: Any = None) -> None:
        self._hide_url_tooltip()
        tip = ctk.CTkToplevel(self)
        tip.wm_overrideredirect(True)
        tip.configure(fg_color=T.BG_ELEVATED)
        tip.attributes("-topmost", True)
        label = ctk.CTkLabel(
            tip,
            text=f"AnkiConnect: {DEFAULT_ANKI_URL}",
            text_color=T.TEXT,
            fg_color=T.BG_ELEVATED,
            corner_radius=6,
            padx=10,
            pady=6,
            font=ctk.CTkFont(size=12),
        )
        label.pack()
        tip.update_idletasks()
        x = self.anki_pill.winfo_rootx()
        y = self.anki_pill.winfo_rooty() + self.anki_pill.winfo_height() + 6
        tip.geometry(f"+{x}+{y}")
        self._url_tooltip = tip

    def _hide_url_tooltip(self, _event: Any = None) -> None:
        if self._url_tooltip is not None:
            try:
                self._url_tooltip.destroy()
            except tk.TclError:
                pass
            self._url_tooltip = None

    # ── helpers de UI ───────────────────────────────────────────────────

    def _sync_path_labels(self) -> None:
        self.pdf_label_var.set(_path_display(self.pdf_var.get(), _PLACEHOLDER_PDF))
        self.audio_label_var.set(_path_display(self.audio_var.get(), _PLACEHOLDER_AUDIO))

    def _browse_pdf(self) -> None:
        path = filedialog.askopenfilename(
            title="Selecione o PDF Texto linha a linha",
            filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")],
        )
        if path:
            self.pdf_var.set(path)
            self._persist_form()

    def _browse_audio(self) -> None:
        path = filedialog.askdirectory(title="Selecione a pasta com MP3s")
        if path:
            self.audio_var.set(path)
            self._persist_form()

    def _clear_pdf(self) -> None:
        self.pdf_var.set("")
        self._persist_form()

    def _clear_audio(self) -> None:
        self.audio_var.set("")
        self._persist_form()

    def _clear_all_files(self) -> None:
        self.pdf_var.set("")
        self.audio_var.set("")
        self._persist_form()
        self.status_var.set("Arquivos selecionados limpos.")

    def _bind_mousewheel(self, scrollable: ctk.CTkScrollableFrame) -> None:
        """Permite rolar com a roda do mouse em qualquer ponto do painel (não só na barra)."""
        canvas = getattr(scrollable, "_parent_canvas", None)
        if canvas is None:
            return

        def _on_mousewheel(event: Any) -> str:
            if sys.platform == "darwin":
                canvas.yview_scroll(int(-1 * event.delta), "units")
            else:
                delta = int(-1 * (event.delta / 120)) if event.delta else 0
                canvas.yview_scroll(delta or (-1 if getattr(event, "num", 0) == 4 else 1), "units")
            return "break"

        def _on_linux_up(_event: Any) -> str:
            canvas.yview_scroll(-1, "units")
            return "break"

        def _on_linux_down(_event: Any) -> str:
            canvas.yview_scroll(1, "units")
            return "break"

        def _walk(widget: Any) -> None:
            widget.bind("<MouseWheel>", _on_mousewheel, add="+")
            widget.bind("<Button-4>", _on_linux_up, add="+")
            widget.bind("<Button-5>", _on_linux_down, add="+")
            for child in widget.winfo_children():
                _walk(child)

        _walk(scrollable)

    def _config_from_form(self) -> PipelineConfig:
        return PipelineConfig(
            pdf=Path(self.pdf_var.get().strip()),
            audio_dir=Path(self.audio_var.get().strip()),
            deck=self.deck_var.get().strip() or DEFAULT_DECK,
            anki_url=DEFAULT_ANKI_URL,
            model=DEFAULT_MODEL,
            front_field=DEFAULT_FRONT,
            back_field=DEFAULT_BACK,
            tags=[],
            skip_unmatched=bool(self.skip_var.get()),
        )

    def _persist_form(self) -> None:
        _save_ui_state(
            {
                "pdf": self.pdf_var.get().strip(),
                "audio_dir": self.audio_var.get().strip(),
                "deck": self.deck_var.get().strip(),
                "skip_unmatched": bool(self.skip_var.get()),
            }
        )

    def _set_busy(self, busy: bool, status: str | None = None) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.btn_preview.configure(state=state)
        self.btn_open_anki.configure(state=state)
        export_state = "disabled" if busy or self._result is None else "normal"
        self.btn_export.configure(state=export_state)
        self.btn_create.configure(state=export_state)
        if busy:
            self.progress.grid()
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.grid_remove()
        if status is not None:
            self.status_var.set(status)

    def _ui(self, fn: Callable) -> None:
        self.after(0, fn)

    def _update_anki_pill(self, connected: bool, msg: str) -> None:
        if connected:
            # msg típico: "AnkiConnect conectado (versão 6)"
            version = msg
            if "versão" in msg:
                version = "versão " + msg.split("versão", 1)[1].strip(" )")
            self.anki_pill_var.set(f"● AnkiConnect · Conectado · {version}")
            self.anki_pill.configure(text_color=T.SUCCESS)
        else:
            short = truncate(msg, 42)
            self.anki_pill_var.set(f"○ AnkiConnect · {short}")
            self.anki_pill.configure(text_color=T.TEXT_MUTED)

    def _apply_deck_values(self, names: list[str]) -> None:
        current = self.deck_var.get().strip() or DEFAULT_DECK
        values = list(names)
        if current and current not in values:
            values = [current, *values]
        if not values:
            values = [DEFAULT_DECK]
        self.deck_combo.configure(values=values)
        self.deck_var.set(current if current else DEFAULT_DECK)

    def _refresh_anki_status(self) -> None:
        def work():
            return list_decks(DEFAULT_ANKI_URL)

        def ok(triple: tuple[bool, str, list[str]]) -> None:
            connected, msg, names = triple

            def apply() -> None:
                self._update_anki_pill(connected, msg)
                if connected:
                    self._apply_deck_values(names)

            self._ui(apply)

        def err(exc: BaseException) -> None:
            self._ui(lambda: self._update_anki_pill(False, str(exc)))

        run_in_thread(work, on_success=ok, on_error=err)

    # ── preview + edição ────────────────────────────────────────────────

    def _make_rich_text(
        self,
        parent: Any,
        *,
        height: int,
        fg: str,
        pady: tuple[int, int] = (0, 0),
    ) -> tk.Text:
        wrap = ctk.CTkFrame(
            parent,
            fg_color=T.INPUT,
            border_color=T.CARD_BORDER,
            border_width=1,
            corner_radius=6,
            height=height,
        )
        wrap.pack(fill="x", padx=8, pady=pady)
        wrap.pack_propagate(False)
        text = tk.Text(
            wrap,
            height=max(2, height // 18),
            wrap="word",
            bd=0,
            highlightthickness=0,
            background=T.INPUT,
            foreground=fg,
            insertbackground=T.TEXT,
            selectbackground=T.ACCENT_DIM,
            padx=8,
            pady=6,
        )
        text.pack(fill="both", expand=True, padx=2, pady=2)
        configure_rich_tags(text, fg=fg)
        bind_card_edit_shortcuts(text)
        text.bind("<FocusIn>", lambda _e, w=text: self.format_toolbar.set_target(w))
        text.bind("<FocusOut>", lambda _e: self._commit_card_edits())
        return text

    def _set_textbox(self, box: tk.Text, content: str) -> None:
        box.configure(state="normal")
        set_text_from_html(box, content)

    def _get_textbox(self, box: tk.Text) -> str:
        return text_widget_to_html(box)

    def _set_detail_editable(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for box in (self.en_box, self.pt_box, self.note_box):
            box.configure(state=state)
        self.btn_delete_card.configure(state=state)
        if not enabled:
            self.format_toolbar.set_target(None)
            self.btn_play.configure(state="disabled")
            self.audio_label_detail_var.set("Áudio: —")

    def _show_empty_preview(self) -> None:
        stop_audio()
        self.preview_content.pack_forget()
        self.empty_preview.pack(fill="both", expand=True)
        self._loading_card = True
        self._set_textbox(self.en_box, "")
        self._set_textbox(self.pt_box, "")
        self._set_textbox(self.note_box, "")
        self._loading_card = False
        self._set_detail_editable(False)
        self._selected_idx = None
        self.summary_var.set("")

    def _show_preview_content(self) -> None:
        self.empty_preview.pack_forget()
        self.preview_content.pack(fill="both", expand=True)

    def _clear_card_list(self) -> None:
        for row in self._card_rows:
            row.destroy()
        self._card_rows.clear()
        for child in self.card_list.winfo_children():
            child.destroy()

    def _row_label_text(self, plan) -> str:
        conf = plan.match.confidence
        audio = plan.match.path.name if plan.match.path else "—"
        note_mark = " · ✎" if (plan.note or "").strip() else ""
        line1 = f"{plan.pair.index:03d}  [{conf}]  {truncate(audio, 22)}"
        line2 = f"{truncate(plan.pair.english, 48)}{note_mark}"
        line3 = f"→ {truncate(plan.pair.portuguese, 48)}"
        return f"{line1}\n{line2}\n{line3}"

    def _update_row_label(self, idx: int) -> None:
        if self._result is None or idx < 0 or idx >= len(self._result.plans):
            return
        if idx >= len(self._card_rows):
            return
        text = self._row_label_text(self._result.plans[idx])
        for child in self._card_rows[idx].winfo_children():
            if isinstance(child, ctk.CTkLabel):
                child.configure(text=text)
                break

    def _refresh_summary(self) -> None:
        if self._result is None:
            self.summary_var.set("")
            return
        # Recalcula matched etc. a partir dos plans atuais (após exclusões).
        s = summarize(
            self._result.plans,
            created=self._result.summary.created,
            exported=self._result.summary.exported,
        )
        s.errors = list(self._result.summary.errors)
        self._result.summary = s
        notes_n = sum(1 for p in self._result.plans if (p.note or "").strip())
        self.summary_var.set(
            f"{s.pairs_found} frases · {s.matched} casados · {s.unmatched} sem áudio · "
            f"{s.low_confidence} confiança baixa · {s.skipped} puladas · "
            f"{notes_n} com nota · {s.exported} exportadas · {s.created} criadas"
        )

    def _render_preview(self, result: PipelineResult) -> None:
        self._clear_card_list()
        self._show_preview_content()
        self._selected_idx = None

        for i, plan in enumerate(result.plans):
            row = ctk.CTkFrame(self.card_list, fg_color=T.CARD, corner_radius=6)
            row.pack(fill="x", pady=3, padx=2)
            lbl = ctk.CTkLabel(
                row,
                text=self._row_label_text(plan),
                text_color=T.TEXT,
                font=ctk.CTkFont(family=T.FONT_MONO if sys.platform == "darwin" else "Courier", size=11),
                anchor="w",
                justify="left",
            )
            lbl.pack(fill="x", padx=10, pady=8)
            idx = i
            row.bind("<Button-1>", lambda _e, j=idx: self._select_card(j))
            lbl.bind("<Button-1>", lambda _e, j=idx: self._select_card(j))
            self._card_rows.append(row)

        # Novas linhas precisam do bind da roda do mouse.
        self._bind_mousewheel(self.card_list)
        self._bind_mousewheel(self.detail_scroll)

        self._refresh_summary()

        if result.plans:
            self._select_card(0)
        else:
            self._set_detail_editable(False)

    def _select_card(self, index: int) -> None:
        if self._result is None or index < 0 or index >= len(self._result.plans):
            return
        # Salva edições da carta anterior antes de trocar.
        if self._selected_idx is not None and self._selected_idx != index:
            self._commit_card_edits()

        self._selected_idx = index
        plan = self._result.plans[index]

        for i, row in enumerate(self._card_rows):
            row.configure(fg_color=T.ACCENT_DIM if i == index else T.CARD)

        self._loading_card = True
        self._set_textbox(self.en_box, plan.pair.english)
        self._set_textbox(self.pt_box, plan.pair.portuguese)
        self._set_textbox(self.note_box, plan.note or "")
        self._loading_card = False
        self._set_detail_editable(True)

        if plan.match.path and plan.match.path.is_file():
            self.audio_label_detail_var.set(f"Áudio: {plan.match.path.name}")
            self.btn_play.configure(state="normal")
        else:
            self.audio_label_detail_var.set("Áudio: — (sem arquivo)")
            self.btn_play.configure(state="disabled")

    def _commit_card_edits(self) -> None:
        if self._loading_card or self._busy:
            return
        if self._result is None or self._selected_idx is None:
            return
        idx = self._selected_idx
        if idx < 0 or idx >= len(self._result.plans):
            return

        plan = self._result.plans[idx]
        en = self._get_textbox(self.en_box).strip()
        pt = self._get_textbox(self.pt_box).strip()
        note = self._get_textbox(self.note_box)

        if not en:
            en = plan.pair.english
        if not pt:
            pt = plan.pair.portuguese

        audio_name = plan.match.path.name if plan.match.path else None
        plan.pair = PhrasePair(english=en, portuguese=pt, index=plan.pair.index)
        plan.note = note
        plan.front = build_front(en, audio_name)
        plan.back = build_back(pt, note)
        self._update_row_label(idx)
        self._refresh_summary()

    def _on_delete_card(self) -> None:
        if self._result is None or self._selected_idx is None:
            return
        idx = self._selected_idx
        plan = self._result.plans[idx]
        preview = truncate(plan.pair.english, 60)
        if not messagebox.askyesno("Excluir carta", f"Excluir a carta?\n\n{preview}"):
            return

        stop_audio()
        del self._result.plans[idx]
        for i, p in enumerate(self._result.plans):
            p.pair = PhrasePair(
                english=p.pair.english,
                portuguese=p.pair.portuguese,
                index=i + 1,
            )

        if not self._result.plans:
            self._result = None
            self._show_empty_preview()
            self.btn_export.configure(state="disabled")
            self.btn_create.configure(state="disabled")
            self.status_var.set("Todas as cartas foram excluídas.")
            return

        self._render_preview(self._result)
        new_idx = min(idx, len(self._result.plans) - 1)
        self._select_card(new_idx)
        self.status_var.set("Carta excluída.")

    def _on_play_audio(self) -> None:
        if self._result is None or self._selected_idx is None:
            return
        plan = self._result.plans[self._selected_idx]
        path = plan.match.path
        if path is None or not path.is_file():
            messagebox.showinfo("Áudio", "Esta carta não tem arquivo de áudio casado.")
            return

        def work() -> None:
            play_audio_file(path)

        def err(exc: BaseException) -> None:
            self._ui(lambda: messagebox.showerror("Áudio", str(exc)))

        run_in_thread(work, on_success=lambda _r: None, on_error=err)

    def _sync_all_backs(self) -> None:
        self._commit_card_edits()
        if self._result is None:
            return
        for plan in self._result.plans:
            plan.back = build_back(plan.pair.portuguese, plan.note or "")

    # ── ações ───────────────────────────────────────────────────────────

    def _on_preview(self) -> None:
        if self._busy:
            return
        try:
            config = self._config_from_form()
            if not str(config.pdf) or str(config.pdf) == ".":
                messagebox.showwarning("PDF", "Selecione o arquivo PDF.")
                return
            if not str(config.audio_dir) or str(config.audio_dir) == ".":
                messagebox.showwarning("Áudios", "Selecione a pasta de áudios.")
                return
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Erro", str(exc))
            return

        self._persist_form()
        self._set_busy(True, "Lendo PDF e casando áudios (offline)…")

        def work() -> PipelineResult:
            return build_plan(config)

        def ok(result: PipelineResult) -> None:
            def apply() -> None:
                self._result = result
                self._render_preview(result)
                self._set_busy(False, "Pré-visualização concluída. Pode adicionar notas e exportar.")

            self._ui(apply)

        def err(exc: BaseException) -> None:
            def apply() -> None:
                self._result = None
                self._show_empty_preview()
                self._set_busy(False, "Falha na pré-visualização.")
                if isinstance(exc, (PdfExtractError, FileNotFoundError)):
                    messagebox.showerror("Erro", str(exc))
                else:
                    messagebox.showerror("Erro", f"Falha inesperada: {exc}")

            self._ui(apply)

        run_in_thread(work, on_success=ok, on_error=err)

    def _on_export(self) -> None:
        if self._busy or self._result is None:
            return
        self._sync_all_backs()
        path = filedialog.asksaveasfilename(
            title="Salvar importação Anki (.txt)",
            defaultextension=".txt",
            filetypes=[("Texto Anki", "*.txt"), ("Todos", "*.*")],
        )
        if not path:
            return
        config = self._config_from_form()
        self._set_busy(True, "Exportando .txt…")

        def work() -> PipelineResult:
            return export_plans(self._result, Path(path), deck=config.deck)  # type: ignore[arg-type]

        def ok(result: PipelineResult) -> None:
            def apply() -> None:
                self._result = result
                self._render_preview(result)
                self._set_busy(False, f"Arquivo exportado: {path}")
                messagebox.showinfo("Exportação", f"Arquivo salvo:\n{path}")

            self._ui(apply)

        def err(exc: BaseException) -> None:
            def apply() -> None:
                self._set_busy(False, "Falha ao exportar.")
                messagebox.showerror("Erro", str(exc))

            self._ui(apply)

        run_in_thread(work, on_success=ok, on_error=err)

    def _on_create(self) -> None:
        if self._busy or self._result is None:
            return
        self._sync_all_backs()
        s = self._result.summary
        warn_bits = []
        if s.unmatched:
            warn_bits.append(f"{s.unmatched} sem áudio")
        if s.low_confidence:
            warn_bits.append(f"{s.low_confidence} com confiança baixa")
        msg = f"Criar cartas no deck «{self.deck_var.get().strip() or DEFAULT_DECK}»?"
        if warn_bits:
            msg += "\n\nAtenção: " + ", ".join(warn_bits) + "."
        if not messagebox.askyesno("Criar no Anki", msg):
            return

        config = self._config_from_form()
        self._persist_form()
        self._set_busy(True, "Enviando mídia e criando notas no Anki…")

        def work() -> PipelineResult:
            return create_in_anki(config, self._result)  # type: ignore[arg-type]

        def ok(result: PipelineResult) -> None:
            def apply() -> None:
                self._result = result
                self._render_preview(result)
                self._set_busy(
                    False,
                    f"Concluído: {result.summary.created} carta(s) criada(s).",
                )
                extra = ""
                if result.summary.errors:
                    extra = "\n\nErros:\n- " + "\n- ".join(result.summary.errors[:8])
                messagebox.showinfo(
                    "Anki",
                    f"Cartas criadas: {result.summary.created}{extra}",
                )

            self._ui(apply)

        def err(exc: BaseException) -> None:
            def apply() -> None:
                self._set_busy(False, "Falha ao criar no Anki.")
                if isinstance(exc, AnkiConnectError):
                    messagebox.showerror(
                        "AnkiConnect",
                        f"{exc}\n\nAbra o Anki com o add-on 2055492159 "
                        "ou use Exportar .txt.",
                    )
                else:
                    messagebox.showerror("Erro", str(exc))

            self._ui(apply)

        run_in_thread(work, on_success=ok, on_error=err)


def main(argv: list[str] | None = None) -> int:
    _ = argv
    app = CmivAnkiApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
