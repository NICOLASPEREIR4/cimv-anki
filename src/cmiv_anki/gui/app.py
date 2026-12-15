"""Janela principal CMIV → Anki (CustomTkinter)."""

from __future__ import annotations

import json
import sys
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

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
    build_plan,
    check_anki,
    create_in_anki,
    export_plans,
)
from cmiv_anki.gui.utils import parse_tags, truncate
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


class CmivAnkiApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("CMIV → Anki")
        self.geometry("980x720")
        self.minsize(820, 600)

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self._result: PipelineResult | None = None
        self._busy = False
        state = _load_ui_state()

        self.pdf_var = tk.StringVar(value=state.get("pdf", ""))
        self.audio_var = tk.StringVar(value=state.get("audio_dir", ""))
        self.deck_var = tk.StringVar(value=state.get("deck", DEFAULT_DECK))
        self.skip_var = tk.BooleanVar(value=bool(state.get("skip_unmatched", False)))
        self.anki_url_var = tk.StringVar(value=state.get("anki_url", DEFAULT_ANKI_URL))
        self.model_var = tk.StringVar(value=state.get("model", DEFAULT_MODEL))
        self.front_var = tk.StringVar(value=state.get("front_field", DEFAULT_FRONT))
        self.back_var = tk.StringVar(value=state.get("back_field", DEFAULT_BACK))
        self.tags_var = tk.StringVar(value=state.get("tags", ""))
        self.status_var = tk.StringVar(value="Pronto. Selecione PDF e pasta de áudios.")
        self.summary_var = tk.StringVar(value="Resumo: —")

        self._build_layout()
        self.after(200, self._refresh_anki_status)

    def _build_layout(self) -> None:
        pad = {"padx": 12, "pady": 6}
        root = ctk.CTkFrame(self)
        root.pack(fill="both", expand=True, padx=12, pady=12)

        title = ctk.CTkLabel(root, text="CMIV → Anki", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(anchor="w", **pad)

        form = ctk.CTkFrame(root)
        form.pack(fill="x", **pad)

        self._row_path(form, "PDF", self.pdf_var, self._browse_pdf, 0)
        self._row_path(form, "Áudios", self.audio_var, self._browse_audio, 1)

        ctk.CTkLabel(form, text="Deck").grid(row=2, column=0, sticky="w", padx=8, pady=6)
        ctk.CTkEntry(form, textvariable=self.deck_var, width=420).grid(
            row=2, column=1, sticky="ew", padx=8, pady=6
        )
        ctk.CTkCheckBox(
            form,
            text="Pular cartas sem áudio correspondente",
            variable=self.skip_var,
        ).grid(row=3, column=1, sticky="w", padx=8, pady=4)
        form.grid_columnconfigure(1, weight=1)

        advanced = ctk.CTkFrame(root)
        advanced.pack(fill="x", **pad)
        ctk.CTkLabel(advanced, text="Opções avançadas", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=8, pady=4
        )
        self._adv_field(advanced, "AnkiConnect URL", self.anki_url_var, 1, 0)
        self._adv_field(advanced, "Modelo", self.model_var, 1, 2)
        self._adv_field(advanced, "Campo frente", self.front_var, 2, 0)
        self._adv_field(advanced, "Campo verso", self.back_var, 2, 2)
        ctk.CTkLabel(advanced, text="Tags (opcional)").grid(row=3, column=0, sticky="w", padx=8, pady=4)
        ctk.CTkEntry(advanced, textvariable=self.tags_var, width=360, placeholder_text="vazias por padrão").grid(
            row=3, column=1, columnspan=3, sticky="ew", padx=8, pady=4
        )

        actions = ctk.CTkFrame(root)
        actions.pack(fill="x", **pad)
        self.btn_preview = ctk.CTkButton(actions, text="Pré-visualizar", command=self._on_preview)
        self.btn_preview.pack(side="left", padx=6, pady=6)
        self.btn_export = ctk.CTkButton(
            actions, text="Exportar .txt", command=self._on_export, state="disabled"
        )
        self.btn_export.pack(side="left", padx=6, pady=6)
        self.btn_create = ctk.CTkButton(
            actions, text="Criar no Anki", command=self._on_create, state="disabled"
        )
        self.btn_create.pack(side="left", padx=6, pady=6)
        self.btn_anki = ctk.CTkButton(
            actions, text="Verificar Anki", command=self._refresh_anki_status, width=120
        )
        self.btn_anki.pack(side="right", padx=6, pady=6)

        self.progress = ctk.CTkProgressBar(root, mode="indeterminate")
        self.progress.pack(fill="x", padx=12, pady=(0, 6))
        self.progress.stop()
        self.progress.set(0)

        ctk.CTkLabel(root, textvariable=self.status_var, anchor="w").pack(fill="x", padx=12)

        preview_frame = ctk.CTkFrame(root)
        preview_frame.pack(fill="both", expand=True, **pad)
        ctk.CTkLabel(preview_frame, text="Preview", font=ctk.CTkFont(weight="bold")).pack(
            anchor="w", padx=8, pady=4
        )

        mono = "Menlo" if sys.platform == "darwin" else "Courier"
        self.preview = ctk.CTkTextbox(preview_frame, font=ctk.CTkFont(family=mono, size=12))
        self.preview.pack(fill="both", expand=True, padx=8, pady=8)
        self.preview.insert("1.0", "Nenhuma pré-visualização ainda.\n")
        self.preview.configure(state="disabled")

        ctk.CTkLabel(root, textvariable=self.summary_var, anchor="w").pack(fill="x", padx=12, pady=(0, 8))

    def _row_path(self, parent: ctk.CTkFrame, label: str, var: tk.StringVar, cmd, row: int) -> None:
        ctk.CTkLabel(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=6)
        ctk.CTkEntry(parent, textvariable=var).grid(row=row, column=1, sticky="ew", padx=8, pady=6)
        ctk.CTkButton(parent, text="Procurar…", width=100, command=cmd).grid(
            row=row, column=2, padx=8, pady=6
        )

    def _adv_field(
        self, parent: ctk.CTkFrame, label: str, var: tk.StringVar, row: int, col: int
    ) -> None:
        ctk.CTkLabel(parent, text=label).grid(row=row, column=col, sticky="w", padx=8, pady=4)
        ctk.CTkEntry(parent, textvariable=var, width=200).grid(
            row=row, column=col + 1, sticky="ew", padx=8, pady=4
        )

    def _browse_pdf(self) -> None:
        path = filedialog.askopenfilename(
            title="Selecione o PDF Texto linha a linha",
            filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")],
        )
        if path:
            self.pdf_var.set(path)

    def _browse_audio(self) -> None:
        path = filedialog.askdirectory(title="Selecione a pasta com MP3s")
        if path:
            self.audio_var.set(path)

    def _config_from_form(self) -> PipelineConfig:
        return PipelineConfig(
            pdf=Path(self.pdf_var.get().strip()),
            audio_dir=Path(self.audio_var.get().strip()),
            deck=self.deck_var.get().strip() or DEFAULT_DECK,
            anki_url=self.anki_url_var.get().strip() or DEFAULT_ANKI_URL,
            model=self.model_var.get().strip() or DEFAULT_MODEL,
            front_field=self.front_var.get().strip() or DEFAULT_FRONT,
            back_field=self.back_var.get().strip() or DEFAULT_BACK,
            tags=parse_tags(self.tags_var.get()),
            skip_unmatched=bool(self.skip_var.get()),
        )

    def _persist_form(self) -> None:
        _save_ui_state(
            {
                "pdf": self.pdf_var.get().strip(),
                "audio_dir": self.audio_var.get().strip(),
                "deck": self.deck_var.get().strip(),
                "skip_unmatched": bool(self.skip_var.get()),
                "anki_url": self.anki_url_var.get().strip(),
                "model": self.model_var.get().strip(),
                "front_field": self.front_var.get().strip(),
                "back_field": self.back_var.get().strip(),
                "tags": self.tags_var.get().strip(),
            }
        )

    def _set_busy(self, busy: bool, status: str | None = None) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.btn_preview.configure(state=state)
        self.btn_anki.configure(state=state)
        export_state = "disabled" if busy or self._result is None else "normal"
        create_state = export_state
        self.btn_export.configure(state=export_state)
        self.btn_create.configure(state=create_state)
        if busy:
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.set(0)
        if status is not None:
            self.status_var.set(status)

    def _ui(self, fn: Callable) -> None:
        """Agenda callback na thread da UI."""
        self.after(0, fn)

    def _refresh_anki_status(self) -> None:
        url = self.anki_url_var.get().strip() or DEFAULT_ANKI_URL

        def work():
            return check_anki(url)

        def ok(pair: tuple[bool, str]) -> None:
            connected, msg = pair

            def apply() -> None:
                prefix = "● " if connected else "○ "
                self.status_var.set(prefix + msg)

            self._ui(apply)

        def err(exc: BaseException) -> None:
            self._ui(lambda: self.status_var.set(f"○ Falha ao verificar Anki: {exc}"))

        run_in_thread(work, on_success=ok, on_error=err)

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
                self._set_busy(False, "Pré-visualização concluída (sem efeitos no Anki).")

            self._ui(apply)

        def err(exc: BaseException) -> None:
            def apply() -> None:
                self._result = None
                self._set_busy(False, "Falha na pré-visualização.")
                if isinstance(exc, (PdfExtractError, FileNotFoundError)):
                    messagebox.showerror("Erro", str(exc))
                else:
                    messagebox.showerror("Erro", f"Falha inesperada: {exc}")

            self._ui(apply)

        run_in_thread(work, on_success=ok, on_error=err)

    def _render_preview(self, result: PipelineResult) -> None:
        lines = [
            f"{'#':>3}  {'Conf.':<6}  {'Áudio':<28}  Inglês / Português",
            "-" * 96,
        ]
        for plan in result.plans:
            conf = plan.match.confidence
            audio = plan.match.path.name if plan.match.path else "—"
            en = truncate(plan.pair.english, 42)
            pt = truncate(plan.pair.portuguese, 42)
            warn = f"  ⚠ {plan.match.warning}" if plan.match.warning else ""
            skip = f"  ↷ {plan.skip_reason}" if plan.skipped and plan.skip_reason else ""
            lines.append(f"{plan.pair.index:03d}  {conf:<6}  {truncate(audio, 28):<28}  {en}")
            lines.append(f"{'':>3}  {'':<6}  {'':<28}  → {pt}{warn}{skip}")

        text = "\n".join(lines) + "\n"
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", text)
        self.preview.configure(state="disabled")

        s = result.summary
        self.summary_var.set(
            "Resumo: "
            f"{s.pairs_found} frases · {s.matched} casados · {s.unmatched} sem áudio · "
            f"{s.low_confidence} confiança baixa · {s.skipped} puladas · "
            f"{s.exported} exportadas · {s.created} criadas"
        )

    def _on_export(self) -> None:
        if self._busy or self._result is None:
            return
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
    _ = argv  # CLI-compat; GUI ignora args por enquanto
    app = CmivAnkiApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
