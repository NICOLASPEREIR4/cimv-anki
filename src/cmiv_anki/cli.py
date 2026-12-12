"""Interface de linha de comando CMIV → Anki."""

from __future__ import annotations

import argparse
import sys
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cmiv-anki",
        description=(
            "Importa PDF “Texto linha a linha” + pasta de MP3s do CMIV 5.0 "
            "para cartas Anki (modelo Básico) via AnkiConnect."
        ),
    )
    parser.add_argument("--pdf", required=True, type=Path, help="Caminho do PDF (Texto linha a linha)")
    parser.add_argument(
        "--audio-dir",
        required=True,
        type=Path,
        help="Pasta contendo os arquivos .mp3 da aula",
    )
    parser.add_argument(
        "--deck",
        default=DEFAULT_DECK,
        help=f'Nome do deck no Anki (padrão: "{DEFAULT_DECK}")',
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Pré-visualiza o casamento offline; zero efeitos no AnkiConnect",
    )
    parser.add_argument(
        "--export-txt",
        type=Path,
        default=None,
        help="Exporta também (ou só, em dry-run) um .txt tab-separated para importar no Anki",
    )
    parser.add_argument(
        "--tags",
        nargs="*",
        default=[],
        help="Tags opcionais das notas (padrão: nenhuma)",
    )
    parser.add_argument(
        "--anki-url",
        default=DEFAULT_ANKI_URL,
        help=f"URL do AnkiConnect (padrão: {DEFAULT_ANKI_URL})",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f'Nome do modelo de nota (padrão: "{DEFAULT_MODEL}")',
    )
    parser.add_argument(
        "--front-field",
        default=DEFAULT_FRONT,
        help=f'Nome do campo da frente (padrão: "{DEFAULT_FRONT}")',
    )
    parser.add_argument(
        "--back-field",
        default=DEFAULT_BACK,
        help=f'Nome do campo do verso (padrão: "{DEFAULT_BACK}")',
    )
    parser.add_argument(
        "--skip-unmatched",
        action="store_true",
        help="Não cria carta quando não houver áudio casado",
    )
    return parser


def build_front(english: str, audio_name: str | None) -> str:
    if audio_name:
        return f"[sound:{audio_name}] {english}"
    return english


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

        front = build_front(pair.english, audio_name)
        back = pair.portuguese
        plans.append(
            CardPlan(
                pair=pair,
                match=match,
                front=front,
                back=back,
                skipped=skipped,
                skip_reason=skip_reason,
            )
        )
    return plans


def print_plan(plans: list[CardPlan]) -> None:
    print("\nCasando frases com áudios...\n")
    for plan in plans:
        en = plan.pair.english
        preview = en if len(en) <= 64 else en[:61] + "..."
        idx = plan.pair.index
        if plan.match.path:
            status = (
                f"OK {plan.match.path.name} "
                f"(score={plan.match.score:.2f}, confiança={plan.match.confidence})"
            )
        else:
            status = "SEM áudio correspondente"
        print(f"{idx:02d}. {preview}")
        print(f"    → {status}")
        if plan.match.warning:
            print(f"    ⚠ {plan.match.warning}")
        if plan.skipped and plan.skip_reason:
            print(f"    ↷ Pulada: {plan.skip_reason}")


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


def print_summary(summary: RunSummary, *, dry_run: bool) -> None:
    print("\n" + "=" * 50)
    print("Resumo:")
    print(f"  Frases encontradas : {summary.pairs_found}")
    print(f"  Áudios casados     : {summary.matched}")
    print(f"  Sem áudio          : {summary.unmatched}")
    print(f"  Confiança baixa    : {summary.low_confidence}")
    print(f"  Puladas            : {summary.skipped}")
    if summary.exported:
        print(f"  Exportadas (.txt)  : {summary.exported}")
    if dry_run:
        print("  Cartas criadas     : 0 (dry-run)")
    else:
        print(f"  Cartas criadas     : {summary.created}")
    if summary.errors:
        print(f"  Erros              : {len(summary.errors)}")
        for err in summary.errors:
            print(f"    - {err}")
    print("=" * 50)
    if dry_run:
        print("\n(Dry-run: nenhuma chamada de escrita ao AnkiConnect)")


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
        # Em modo real, reenvia a mídia e monta a frente com o nome confirmado.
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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    pdf_path: Path = args.pdf
    audio_dir: Path = args.audio_dir

    if not pdf_path.exists():
        print(f"Erro: PDF não encontrado: {pdf_path}", file=sys.stderr)
        return 1
    if not audio_dir.exists() or not audio_dir.is_dir():
        print(f"Erro: pasta de áudios não encontrada: {audio_dir}", file=sys.stderr)
        return 1

    print(f"Lendo PDF: {pdf_path.name}")
    try:
        pairs = extract_pairs_from_pdf(pdf_path)
    except PdfExtractError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print(f"  → {len(pairs)} pares EN→PT encontrados")

    audio_files = list_mp3_files(audio_dir)
    print(f"Áudios: {len(audio_files)} arquivo(s) .mp3 em {audio_dir}")

    plans = plan_cards(pairs, audio_files, skip_unmatched=args.skip_unmatched)
    print_plan(plans)

    exported = 0
    if args.export_txt is not None:
        exported = write_anki_txt(args.export_txt, plans, deck=args.deck)
        print(f"\nArquivo exportado: {args.export_txt} ({exported} cartas)")

    if args.dry_run:
        summary = summarize(plans, created=0, exported=exported)
        print_summary(summary, dry_run=True)
        return 0

    # Modo real: exige AnkiConnect; dry-run nunca chega aqui.
    print("\nVerificando AnkiConnect...")
    client = AnkiClient(url=args.anki_url)
    try:
        version = client.version()
        print(f"  AnkiConnect conectado (versão {version})")
        created_now = client.ensure_deck(args.deck)
        if created_now:
            print(f"  Deck criado: {args.deck}")
        else:
            print(f"  Deck: {args.deck}")
    except AnkiConnectError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        if args.export_txt is None:
            print(
                "Dica: use --dry-run para pré-visualizar offline, "
                "ou --export-txt para gerar um arquivo de importação.",
                file=sys.stderr,
            )
        return 1

    tags: list[str] = list(args.tags or [])
    created, errors = create_notes(
        client,
        plans,
        deck=args.deck,
        model=args.model,
        front_field=args.front_field,
        back_field=args.back_field,
        tags=tags,
    )
    summary = summarize(plans, created=created, exported=exported)
    summary.errors.extend(errors)
    print_summary(summary, dry_run=False)
    return 1 if errors and created == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
