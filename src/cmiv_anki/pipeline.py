"""Orquestração compartilhada CLI / GUI (sem I/O de terminal)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from cmiv_anki.anki_client import AnkiClient, AnkiConnectError
from cmiv_anki.audio_match import find_best_audio, list_mp3_files
from cmiv_anki.export_txt import write_anki_txt
from cmiv_anki.models import CardPlan, PhrasePair, RunSummary
from cmiv_anki.pdf_extract import PdfExtractError, extract_pairs_from_pdf

DEFAULT_DECK = "CIMV 5.0"
DEFAULT_ANKI_URL = "http://127.0.0.1:8765"
DEFAULT_MODEL = "Básico"
DEFAULT_FRONT = "Frente"
DEFAULT_BACK = "Verso"


@dataclass
class PipelineConfig:
    """Configuração de uma execução CMIV → Anki."""

    pdf: Path
    audio_dir: Path
    deck: str = DEFAULT_DECK
    anki_url: str = DEFAULT_ANKI_URL
    model: str = DEFAULT_MODEL
    front_field: str = DEFAULT_FRONT
    back_field: str = DEFAULT_BACK
    tags: list[str] = field(default_factory=list)
    skip_unmatched: bool = False


@dataclass
class PipelineResult:
    """Resultado do planejamento (e opcionalmente da criação/export)."""

    plans: list[CardPlan]
    summary: RunSummary
    pairs: list[PhrasePair] = field(default_factory=list)
    audio_count: int = 0


def build_front(english: str, audio_name: str | None) -> str:
    if audio_name:
        return f"[sound:{audio_name}] {english}"
    return english


def build_back(portuguese: str, note: str = "") -> str:
    """Monta o verso: PT sozinho, ou PT + nota em linhas abaixo (HTML para o Anki)."""
    cleaned = (note or "").strip()
    if not cleaned:
        return portuguese
    # Nota já pode vir como HTML da toolbar; texto puro vira <br>.
    if re.search(r"</?[a-zA-Z][^>]*>", cleaned):
        note_html = cleaned
    else:
        note_html = cleaned.replace("\n", "<br>")
    return f"{portuguese}<br><br>Nota:<br>{note_html}"


def plan_cards(
    pairs: list[PhrasePair],
    audio_files: list[Path],
    *,
    skip_unmatched: bool = False,
) -> list[CardPlan]:
    used: set[Path] = set()
    plans: list[CardPlan] = []
    for pair in pairs:
        match = find_best_audio(pair.english, audio_files, used=used)
        if match.path is not None:
            used.add(match.path)
            audio_name = match.path.name
            skipped = False
            skip_reason = None
        else:
            audio_name = None
            skipped = skip_unmatched
            skip_reason = "sem áudio correspondente" if skip_unmatched else None

        plans.append(
            CardPlan(
                pair=pair,
                match=match,
                front=build_front(pair.english, audio_name),
                back=build_back(pair.portuguese),
                note="",
                skipped=skipped,
                skip_reason=skip_reason,
            )
        )
    return plans


def summarize(plans: list[CardPlan], *, created: int = 0, exported: int = 0) -> RunSummary:
    summary = RunSummary(pairs_found=len(plans), created=created, exported=exported)
    for plan in plans:
        if plan.match.path is not None:
            summary.matched += 1
            if plan.match.confidence == "low":
                summary.low_confidence += 1
        else:
            summary.unmatched += 1
        if plan.skipped:
            summary.skipped += 1
    return summary


def validate_inputs(config: PipelineConfig) -> None:
    if not config.pdf.exists():
        raise FileNotFoundError(f"PDF não encontrado: {config.pdf}")
    if not config.audio_dir.exists() or not config.audio_dir.is_dir():
        raise FileNotFoundError(f"Pasta de áudios não encontrada: {config.audio_dir}")


def build_plan(config: PipelineConfig) -> PipelineResult:
    """Extrai pares do PDF, casa áudios e monta o plano (offline)."""
    validate_inputs(config)
    pairs = extract_pairs_from_pdf(config.pdf)
    audio_files = list_mp3_files(config.audio_dir)
    plans = plan_cards(pairs, audio_files, skip_unmatched=config.skip_unmatched)
    return PipelineResult(
        plans=plans,
        summary=summarize(plans),
        pairs=pairs,
        audio_count=len(audio_files),
    )


def export_plans(result: PipelineResult, path: Path, *, deck: str) -> PipelineResult:
    exported = write_anki_txt(path, result.plans, deck=deck)
    summary = summarize(result.plans, created=result.summary.created, exported=exported)
    summary.errors = list(result.summary.errors)
    return PipelineResult(
        plans=result.plans,
        summary=summary,
        pairs=result.pairs,
        audio_count=result.audio_count,
    )


def create_notes(
    client: AnkiClient,
    plans: list[CardPlan],
    *,
    deck: str,
    model: str,
    front_field: str,
    back_field: str,
    tags: list[str],
) -> tuple[int, list[str]]:
    created = 0
    errors: list[str] = []
    for plan in plans:
        if plan.skipped:
            continue

        front = plan.front
        if plan.match.path is not None:
            try:
                media_name = client.store_media_file(plan.match.path)
                front = build_front(plan.pair.english, media_name)
            except AnkiConnectError as exc:
                errors.append(f"Áudio '{plan.match.path.name}': {exc}")
                front = plan.pair.english

        try:
            note_id = client.add_note(
                deck_name=deck,
                model_name=model,
                fields={front_field: front, back_field: plan.back},
                tags=tags,
            )
            if note_id:
                created += 1
            else:
                errors.append(f"Nota sem id retornado: {plan.pair.english[:40]}")
        except AnkiConnectError as exc:
            errors.append(f"Frase {plan.pair.index}: {exc}")
    return created, errors


def list_decks(url: str) -> tuple[bool, str, list[str]]:
    """Lista decks do Anki via AnkiConnect. Retorna (ok, mensagem, nomes)."""
    client = AnkiClient(url=url)
    try:
        names = sorted(client.deck_names(), key=str.casefold)
        version = client.version()
        return True, f"AnkiConnect conectado (versão {version})", names
    except AnkiConnectError as exc:
        return False, str(exc), []


def check_anki(url: str) -> tuple[bool, str]:
    """Retorna (ok, mensagem) ao consultar AnkiConnect."""
    ok, msg, _ = list_decks(url)
    return ok, msg


def detect_note_layout(client: AnkiClient) -> tuple[str, str, str]:
    """Detecta (modelo, campo_frente, campo_verso) a partir do AnkiConnect."""
    names = client.model_names()
    if not names:
        raise AnkiConnectError("Nenhum modelo de nota encontrado no Anki.")

    preferred = ("Básico", "Basic")
    model = next((n for n in preferred if n in names), names[0])
    fields = client.model_field_names(model)
    if len(fields) < 2:
        raise AnkiConnectError(
            f"Modelo «{model}» precisa de pelo menos 2 campos (frente e verso)."
        )

    front_aliases = {"frente", "front"}
    back_aliases = {"verso", "back"}
    front = next((f for f in fields if f.casefold() in front_aliases), None)
    back = next((f for f in fields if f.casefold() in back_aliases), None)
    if front is None or back is None:
        front, back = fields[0], fields[1]
    return model, front, back


def create_in_anki(config: PipelineConfig, result: PipelineResult) -> PipelineResult:
    """Cria deck/mídia/notas via AnkiConnect a partir de um plano existente."""
    client = AnkiClient(url=config.anki_url)
    try:
        client.version()
        client.ensure_deck(config.deck)
    except AnkiConnectError:
        raise

    use_defaults = (
        config.model == DEFAULT_MODEL
        and config.front_field == DEFAULT_FRONT
        and config.back_field == DEFAULT_BACK
    )
    if use_defaults:
        model, front_field, back_field = detect_note_layout(client)
    else:
        model, front_field, back_field = config.model, config.front_field, config.back_field

    created, errors = create_notes(
        client,
        result.plans,
        deck=config.deck,
        model=model,
        front_field=front_field,
        back_field=back_field,
        tags=list(config.tags or []),
    )
    summary = summarize(result.plans, created=created, exported=result.summary.exported)
    summary.errors.extend(errors)
    return PipelineResult(
        plans=result.plans,
        summary=summary,
        pairs=result.pairs,
        audio_count=result.audio_count,
    )


# Re-export para conveniência de tipagem/erros.
__all__ = [
    "DEFAULT_ANKI_URL",
    "DEFAULT_BACK",
    "DEFAULT_DECK",
    "DEFAULT_FRONT",
    "DEFAULT_MODEL",
    "PipelineConfig",
    "PipelineResult",
    "PdfExtractError",
    "AnkiConnectError",
    "build_front",
    "build_back",
    "build_plan",
    "check_anki",
    "list_decks",
    "detect_note_layout",
    "create_in_anki",
    "create_notes",
    "export_plans",
    "plan_cards",
    "summarize",
    "validate_inputs",
]
