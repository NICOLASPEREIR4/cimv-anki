"""Utilitários da GUI."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

_audio_proc: subprocess.Popen[bytes] | None = None


def parse_tags(raw: str) -> list[str]:
    parts = raw.replace(",", " ").split()
    return [p for p in parts if p]


def truncate(text: str, limit: int = 48) -> str:
    text = text.replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def stop_audio() -> None:
    """Interrompe reprodução de áudio em andamento, se houver."""
    global _audio_proc
    if _audio_proc is not None and _audio_proc.poll() is None:
        _audio_proc.terminate()
        try:
            _audio_proc.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            _audio_proc.kill()
    _audio_proc = None


def play_audio_file(path: Path) -> None:
    """
    Toca um arquivo de áudio local (um por vez).

    macOS: afplay; Linux: ffplay ou aplay; Windows: start.
    Levanta RuntimeError se não houver player disponível.
    """
    global _audio_proc
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Áudio não encontrado: {path}")

    stop_audio()

    if sys.platform == "darwin":
        cmd = ["afplay", str(path)]
    elif sys.platform.startswith("win"):
        cmd = ["cmd", "/c", "start", "/wait", "", str(path)]
    elif shutil.which("ffplay"):
        cmd = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)]
    elif shutil.which("aplay"):
        cmd = ["aplay", str(path)]
    else:
        raise RuntimeError(
            "Nenhum player de áudio encontrado (afplay / ffplay / aplay)."
        )

    _audio_proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
