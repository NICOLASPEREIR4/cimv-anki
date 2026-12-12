"""Casamento fuzzy entre frase EN e nome de arquivo MP3."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

from cmiv_anki.models import AudioMatch

# Limiares calibrados no padrão do curso: "41 Ill give him.mp3"
HIGH_THRESHOLD = 0.72
MEDIUM_THRESHOLD = 0.55
ACCEPT_THRESHOLD = 0.45  # abaixo disso: unmatched


def normalize_text(text: str) -> str:
    """Normaliza texto para comparação (minúsculas, sem pontuação tipográfica)."""
    text = text.lower()
    text = text.replace("'", "'").replace("'", "'").replace("'", "'")
    # Expande contrações comuns do nome de arquivo (Ill → i ll / i will aproximado).
    text = re.sub(r"[“”\"‘’!,.?…—–\-:;()\[\]]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def audio_stem_without_number(path: Path) -> str:
    """Remove prefixo numérico do stem: '41 Ill give him' → 'Ill give him'."""
    name = path.stem
    return re.sub(r"^\d+\s*", "", name).strip()


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_text(a), normalize_text(b)).ratio()


def _confidence(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "high"
    if score >= MEDIUM_THRESHOLD:
        return "medium"
    if score >= ACCEPT_THRESHOLD:
        return "low"
    return "none"


def list_mp3_files(audio_dir: Path) -> list[Path]:
    return sorted(audio_dir.glob("*.mp3"))


def find_best_audio(
    english: str,
    audio_files: list[Path],
    *,
    used: set[Path] | None = None,
) -> AudioMatch:
    """
    Encontra o MP3 que melhor combina com a frase.

    Compara o início da frase com o stem do arquivo (sem número inicial).
    Evita reutilizar o mesmo arquivo se `used` for passado.
    """
    if not audio_files:
        return AudioMatch(
            path=None,
            score=0.0,
            confidence="none",
            warning="Nenhum arquivo .mp3 na pasta de áudios.",
        )

    used = used or set()
    en_norm = normalize_text(english)
    en_words = en_norm.split()
    en_start = " ".join(en_words[:6])

    best_score = 0.0
    best_file: Path | None = None
    second_score = 0.0

    for audio in audio_files:
        if audio in used:
            continue
        stem = audio_stem_without_number(audio)
        name_norm = normalize_text(stem)
        if not name_norm:
            continue

        score = similarity(en_start, name_norm)

        # Bônus: stem contido no início da frase ou overlap de prefixo.
        if name_norm and (name_norm in en_start or en_start.startswith(name_norm[: min(15, len(name_norm))])):
            score = min(1.0, score + 0.2)

        # Bônus leve: primeiras palavras iguais.
        name_words = name_norm.split()
        if name_words and en_words:
            common = 0
            for a, b in zip(name_words, en_words):
                if a == b or a.rstrip("s") == b.rstrip("s"):
                    common += 1
                else:
                    break
            if common >= 2:
                score = min(1.0, score + 0.1 * common)

        if score > best_score:
            second_score = best_score
            best_score = score
            best_file = audio
        elif score > second_score:
            second_score = score

    conf = _confidence(best_score)
    if conf == "none" or best_file is None:
        return AudioMatch(
            path=None,
            score=best_score,
            confidence="none",
            warning=(
                f"Nenhum áudio com confiança suficiente "
                f"(melhor score={best_score:.2f}, mínimo={ACCEPT_THRESHOLD})."
            ),
        )

    warning: str | None = None
    if conf == "low":
        warning = (
            f"Confiança baixa no áudio '{best_file.name}' "
            f"(score={best_score:.2f}). Revise antes de importar."
        )
    elif conf == "medium" and (best_score - second_score) < 0.08 and second_score >= ACCEPT_THRESHOLD:
        warning = (
            f"Match ambíguo para '{best_file.name}' "
            f"(score={best_score:.2f}, 2º={second_score:.2f})."
        )

    return AudioMatch(path=best_file, score=best_score, confidence=conf, warning=warning)
