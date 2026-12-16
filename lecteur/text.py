"""Nettoyage et découpage du texte avant la synthèse vocale."""

import re

MAX_CHARS = 200_000  # au-delà, on tronque (une page web entière tient largement dedans)

_SENTENCE_END = ".!?…:;»\"”)"


def clean_text(text: str) -> str:
    """Retire ce qui ne se lit pas (markdown, liens, puces) et recolle les lignes coupées."""
    if not text:
        return ""
    text = text[:MAX_CHARS]
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    text = text.replace("​", "").replace("﻿", "")

    # Markdown : images, liens, blocs de code, titres, citations, gras, puces, tableaux
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"```[^\n]*\n?", "", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.M)
    text = re.sub(r"(\*\*|__|`)", "", text)
    text = re.sub(r"^\s*(?:[-*•▪◦·]|\d{1,3}[.)])\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", "", text, flags=re.M)  # séparateurs de tableau
    text = text.replace("|", " ")

    # Liens bruts
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)

    # Mots coupés en fin de ligne (PDF) : "exem-\nple" -> "exemple"
    text = re.sub(r"(\w)-\n\s*(\w)", r"\1\2", text)

    # Lignes coupées au milieu d'une phrase (PDF, mails) : on recolle
    lines = [ln.strip() for ln in text.split("\n")]
    out = []
    for ln in lines:
        if not ln:
            out.append("")
            continue
        if out and out[-1] and out[-1][-1] not in _SENTENCE_END and ln[:1].islower():
            out[-1] = f"{out[-1]} {ln}"
        else:
            out.append(ln)
    text = "\n".join(out)

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def split_text(text: str, first: int = 200, rest: int = 1200) -> list[str]:
    """Découpe en morceaux à des fins de phrase.

    Le premier morceau est court pour que la lecture démarre vite ; les suivants sont
    plus longs pour limiter le nombre d'appels au moteur.
    """
    pieces = re.split(r"(?<=[.!?…:;])\s+|\n+", text)
    chunks: list[str] = []
    cur, limit = "", first
    for p in pieces:
        p = p.strip()
        if not p:
            continue
        while len(p) > limit:  # phrase très longue : coupe sur un espace
            if cur:
                chunks.append(cur)
                cur = ""
                limit = rest
            cut = p.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            chunks.append(p[:cut].strip())
            p = p[cut:].strip()
            limit = rest
        if not p:
            continue
        if cur and len(cur) + len(p) + 1 > limit:
            chunks.append(cur)
            cur, limit = p, rest
        else:
            cur = f"{cur} {p}".strip()
    if cur:
        chunks.append(cur)
    return [c for c in chunks if re.search(r"\w", c)]


def excerpt(text: str, length: int = 90) -> str:
    text = " ".join(text.split())
    return text if len(text) <= length else text[: length - 1].rstrip() + "…"
