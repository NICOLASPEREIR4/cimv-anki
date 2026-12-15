"""Extração de pares EN→PT de PDFs “Texto linha a linha” do CMIV."""

from __future__ import annotations

import re
from pathlib import Path

import pdfplumber

from cmiv_anki.models import PhrasePair

HEADER_HINTS = (
    "texto linha a linha",
    "curso de inglês",
    "mairo vergara",
    "cimv",
    "cmiv",
    "página",
    "pagina",
    "part 0",
    "©",
    "copyright",
)

# Seção pós “linha a linha”: texto contínuo — não gera cartas.
STOP_SECTION_HINTS = (
    "texto para treinamento",
)

# Palavras-função comuns em inglês (evita casar PT por acaso).
EN_FUNCTION_WORDS = re.compile(
    r"\b(the|and|to|of|a|in|is|it|you|that|he|was|for|on|are|with|as|i|his|she|"
    r"at|be|this|have|from|or|one|had|by|but|not|what|all|were|we|when|your|"
    r"can|said|there|use|an|each|which|do|how|their|if|will|would|could|"
    r"should|him|her|them|my|me|they|then|where|who|whom|whose|into|over|"
    r"out|up|down|about|after|before|because|while|than|also|just|only|"
    r"very|more|most|some|any|no|yes|did|does|done|been|being|am|"
    r"ll|re|ve|don|t|s)\b",
    re.IGNORECASE,
)

# Sinais tipicamente portugueses (acentos + palavras comuns).
PT_MARKERS = re.compile(
    r"[áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ]|"
    r"\b(não|nao|ela|ele|eles|elas|uma|uns|umas|para|com|sem|mais|muito|"
    r"também|tambem|então|entao|onde|quando|porque|porquê|depois|antes|"
    r"disse|falou|foi|era|está|esta|estão|estao|são|sao|até|ate|aqui|"
    r"ali|assim|ainda|já|ja|só|so|tudo|nada|ninguém|ninguem|alguém|"
    r"alguem|eu|você|voce|vocês|voces|nos|nós|lhe|lhes|seu|sua|seus|"
    r"suas|meu|minha|meus|minhas|dele|dela|deles|delas|que|qual|quais|"
    r"quem|como|quanto|quanta|entre|sobre|através|atraves|durante)\b",
    re.IGNORECASE,
)

QUOTE_START = ("“", '"', "‘", "'", "«")


class PdfExtractError(Exception):
    """PDF sem pares utilizáveis ou ilegível."""


def _is_header(line: str) -> bool:
    lower = line.lower().strip()
    if len(lower) < 3:
        return True
    return any(hint in lower for hint in HEADER_HINTS)


def _is_stop_section(line: str) -> bool:
    lower = line.lower().strip()
    return any(hint in lower for hint in STOP_SECTION_HINTS)


def _is_junk_line(line: str) -> bool:
    """Códigos / ruído do PDF (ex.: =gjMxgDN2IzMxQjM)."""
    letters = sum(1 for c in line if c.isalpha())
    if letters < 4:
        return True
    if letters / max(len(line), 1) < 0.4:
        return True
    return False


def _en_score(line: str) -> float:
    """Heurística 0–1 de “parece inglês”."""
    score = 0.0
    if line.startswith(QUOTE_START):
        score += 0.35
    matches = EN_FUNCTION_WORDS.findall(line)
    if matches:
        score += min(0.55, 0.12 * len(matches))
    # ASCII dominante favorece EN no material do curso.
    letters = [c for c in line if c.isalpha()]
    if letters:
        ascii_ratio = sum(1 for c in letters if ord(c) < 128) / len(letters)
        score += 0.2 * ascii_ratio
    if PT_MARKERS.search(line):
        score -= 0.45
    return max(0.0, min(1.0, score))


def _pt_score(line: str) -> float:
    """Heurística 0–1 de “parece português”."""
    score = 0.0
    if PT_MARKERS.search(line):
        score += 0.55
    # Poucas function-words EN e presença de artigos PT.
    en_hits = len(EN_FUNCTION_WORDS.findall(line))
    if en_hits == 0:
        score += 0.2
    elif en_hits <= 1:
        score += 0.05
    else:
        score -= 0.25
    if re.search(r"\b(o|a|os|as|um|uma|de|da|do|das|dos|em|no|na)\b", line, re.IGNORECASE):
        score += 0.15
    return max(0.0, min(1.0, score))


def _looks_like_english(line: str) -> bool:
    return _en_score(line) >= 0.35 and _en_score(line) > _pt_score(line)


def _looks_like_portuguese(line: str) -> bool:
    return _pt_score(line) >= 0.25 and _pt_score(line) >= _en_score(line)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_text_lines(pdf_path: Path) -> list[str]:
    """Extrai linhas não vazias de todas as páginas."""
    lines: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            for raw in text.splitlines():
                line = raw.strip()
                if line:
                    lines.append(line)
    return lines


def extract_pairs_from_lines(lines: list[str]) -> list[PhrasePair]:
    """
    Converte linhas brutas em pares EN→PT.

    Estratégia: linha que parece EN seguida da próxima que parece PT.
    Para ao encontrar a seção “Texto para treinamento” (texto contínuo).
    """
    pairs: list[PhrasePair] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if _is_stop_section(line):
            break
        if _is_header(line) or _is_junk_line(line):
            i += 1
            continue

        if _looks_like_english(line) and i + 1 < len(lines):
            nxt = lines[i + 1]
            if _is_stop_section(nxt):
                break
            if _is_header(nxt) or _is_junk_line(nxt):
                i += 1
                continue
            # Só aceita PT claro (evita códigos / fragmentos da seção de treino).
            if _looks_like_portuguese(nxt):
                en = _clean(line)
                pt = _clean(nxt)
                if len(en) > 5 and len(pt) > 3:
                    pairs.append(PhrasePair(english=en, portuguese=pt, index=len(pairs) + 1))
                    i += 2
                    continue
        i += 1
    return pairs


def extract_pairs_from_pdf(pdf_path: Path) -> list[PhrasePair]:
    """Lê o PDF e retorna pares EN→PT. Levanta PdfExtractError se vazio."""
    if not pdf_path.exists():
        raise PdfExtractError(f"PDF não encontrado: {pdf_path}")
    if not pdf_path.is_file():
        raise PdfExtractError(f"Caminho não é um arquivo PDF: {pdf_path}")

    try:
        lines = extract_text_lines(pdf_path)
    except Exception as exc:  # pdfplumber / IO
        raise PdfExtractError(f"Falha ao ler o PDF: {exc}") from exc

    if not lines:
        raise PdfExtractError(
            "O PDF não contém texto extraível. "
            "Confirme que é o arquivo “Texto linha a linha” (não escaneado só como imagem)."
        )

    pairs = extract_pairs_from_lines(lines)
    if not pairs:
        raise PdfExtractError(
            "Nenhum par inglês→português encontrado no PDF. "
            "Verifique se o layout é “Texto linha a linha” do CMIV 5.0."
        )
    return pairs
