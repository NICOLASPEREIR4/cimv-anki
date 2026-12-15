"""Interface de linha de comando CMIV → Anki."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from cmiv_anki.pipeline import (
    DEFAULT_ANKI_URL,
    DEFAULT_BACK,
    DEFAULT_DECK,
    DEFAULT_FRONT,
    DEFAULT_MODEL,
    AnkiConnectError,
    PdfExtractError,
    PipelineConfig,
    build_plan,
    create_in_anki,
    export_plans,
)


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


def print_plan(plans) -> None:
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


def print_summary(summary, *, dry_run: bool) -> None:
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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = PipelineConfig(
        pdf=args.pdf,
        audio_dir=args.audio_dir,
        deck=args.deck,
        anki_url=args.anki_url,
        model=args.model,
        front_field=args.front_field,
        back_field=args.back_field,
        tags=list(args.tags or []),
        skip_unmatched=args.skip_unmatched,
    )

    try:
        print(f"Lendo PDF: {config.pdf.name}")
        result = build_plan(config)
    except FileNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    except PdfExtractError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print(f"  → {len(result.pairs)} pares EN→PT encontrados")
    print(f"Áudios: {result.audio_count} arquivo(s) .mp3 em {config.audio_dir}")
    print_plan(result.plans)

    if args.export_txt is not None:
        result = export_plans(result, args.export_txt, deck=config.deck)
        print(f"\nArquivo exportado: {args.export_txt} ({result.summary.exported} cartas)")

    if args.dry_run:
        print_summary(result.summary, dry_run=True)
        return 0

    print("\nVerificando AnkiConnect...")
    try:
        result = create_in_anki(config, result)
        print(f"  Deck: {config.deck}")
    except AnkiConnectError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        if args.export_txt is None:
            print(
                "Dica: use --dry-run para pré-visualizar offline, "
                "ou --export-txt para gerar um arquivo de importação.",
                file=sys.stderr,
            )
        return 1

    print_summary(result.summary, dry_run=False)
    return 1 if result.summary.errors and result.summary.created == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
