"""Construit correction/data/lexique_fr.tsv à partir de Lexique383.tsv.

Télécharge Lexique383.tsv (25 Mo) s'il est absent, puis écrit :
``correction/data/lexique_fr.tsv`` — une entrée par ligne, ``mot<TAB>fréquence``,
triée par fréquence décroissante (90 000 formes).
"""

from __future__ import annotations

import csv
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_URL = "https://www.lexique.org/databases/Lexique383/Lexique383.tsv"
DEFAULT_SRC = ROOT / "_scratch" / "Lexique383.tsv"
DEFAULT_DST = ROOT / "correction" / "data" / "lexique_fr.tsv"

WORD_RE = re.compile(r"^[a-zàâäçéèêëîïôöùûüÿœæ]+$", re.IGNORECASE)

# Le dictionnaire source note « coeur », « oeuf »… L'orthographe de référence
# utilise la ligature œ / le tréma.
LIGATURE_FIXES = {
    "coeur": "cœur", "coeurs": "cœurs", "oeuf": "œuf", "oeufs": "œufs",
    "oeuvre": "œuvre", "oeuvres": "œuvres", "oeil": "œil", "oeils": "œils",
    "soeur": "sœur", "soeurs": "sœurs", "boeuf": "bœuf", "boeufs": "bœufs",
    "moeurs": "mœurs", "oedeme": "œdème", "oedemes": "œdèmes",
    "oenologie": "œnologie", "oenologue": "œnologue", "manoeuvre": "manœuvre",
    "manoeuvres": "manœuvres", "manoeuvrer": "manœuvrer", "voeu": "vœu",
    "voeux": "vœux", "noeud": "nœud", "noeuds": "nœuds", "poele": "poêle",
    "poeles": "poêles", "oeillere": "œillère", "oeilleres": "œillères",
    "noel": "noël", "noels": "noëls", "maitresse": "maîtresse", "maitrise": "maîtrise",
}

MAX_ENTRIES = 90_000
MIN_FREQ = 0.05


def download(dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        print("Téléchargement de Lexique383.tsv…")
        urllib.request.urlretrieve(SRC_URL, dst)
    return dst


def build(src: Path, dst: Path) -> int:
    freqs: dict[str, float] = {}
    with open(src, encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            word = (row.get("ortho") or "").strip().lower()
            if not word or not WORD_RE.match(word):
                continue
            try:
                values = [float(row.get(key) or 0) for key in
                          ("freqlemfilms2", "freqlemlivres", "freqfilms2", "freqlivres")]
            except ValueError:
                values = [0.0]
            freq = max(values)
            if word not in freqs or freq > freqs[word]:
                freqs[word] = freq

    for bad, good in LIGATURE_FIXES.items():
        if bad in freqs:
            freq = freqs.pop(bad)
            if good not in freqs or freqs[good] < freq:
                freqs[good] = freq

    items = sorted(freqs.items(), key=lambda kv: (-kv[1], kv[0]))
    kept = [(w, f) for w, f in items if f >= MIN_FREQ or len(items) <= MAX_ENTRIES][:MAX_ENTRIES]

    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as out:
        for word, freq in kept:
            out.write(f"{word}\t{freq:.2f}\n")
    return len(kept)


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_DST
    if not src.exists():
        download(src)
    count = build(src, dst)
    print(f"{count} entrées écrites dans {dst} ({dst.stat().st_size / 1024:.0f} Kio)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
