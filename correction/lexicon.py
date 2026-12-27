"""Lexique français hors-ligne (Lexique 3.83, 90 000 formes, fréquences incluses)."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Iterable, Iterator

from app.paths import resource_path

# Caractères sans décomposition NFD pour lesquels on veut un repli ASCII
_SPECIAL_FOLD = {
    "œ": "oe", "Œ": "oe", "æ": "ae", "Æ": "ae", "ß": "ss",
    "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...",
}


def fold(text: str) -> str:
    """Minuscule + suppression des accents + ligatures développées."""
    out: list[str] = []
    for ch in text.lower():
        rep = _SPECIAL_FOLD.get(ch)
        if rep is not None:
            out.append(rep)
            continue
        decomposed = unicodedata.normalize("NFD", ch)
        out.append("".join(c for c in decomposed if not unicodedata.combining(c)))
    return "".join(out)


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


class Lexicon:
    """Ensemble de mots avec fréquences, indexé par forme repliée (sans accents)."""

    def __init__(self, entries: Iterable[tuple[str, float]] = ()) -> None:
        self.freq: dict[str, float] = {}
        self.folded_index: dict[str, list[str]] = {}
        self._by_length: dict[int, list[str]] = {}
        for word, freq in entries:
            self._add(word, freq)
        self._finalize()

    # --- construction ---------------------------------------------------
    def _add(self, word: str, freq: float) -> None:
        w = word.strip().lower()
        if not w:
            return
        if w not in self.freq or freq > self.freq[w]:
            self.freq[w] = float(freq)

    def _finalize(self) -> None:
        self.folded_index.clear()
        self._by_length.clear()
        for word in sorted(self.freq, key=lambda w: (-self.freq[w], w)):
            f = fold(word)
            self.folded_index.setdefault(f, []).append(word)
            self._by_length.setdefault(len(f), []).append(f)

    # --- chargement ---------------------------------------------------------
    @classmethod
    def from_tsv(cls, path: str | Path) -> "Lexicon":
        entries: list[tuple[str, float]] = []
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.rstrip("\n")
                if not line:
                    continue
                parts = line.split("\t")
                word = parts[0]
                try:
                    freq = float(parts[1]) if len(parts) > 1 else 0.0
                except ValueError:
                    freq = 0.0
                entries.append((word, freq))
        return cls(entries)

    @classmethod
    def default(cls) -> "Lexicon":
        path = resource_path("correction", "data", "lexique_fr.tsv")
        return cls.from_tsv(path)

    # --- consultation --------------------------------------------------------
    def __len__(self) -> int:
        return len(self.freq)

    def __contains__(self, word: str) -> bool:
        return word.lower() in self.freq

    def contains(self, word: str) -> bool:
        return word.lower() in self.freq

    def frequency(self, word: str) -> float:
        return self.freq.get(word.lower(), 0.0)

    def exact_folded(self, folded: str) -> list[str]:
        return list(self.folded_index.get(folded, ()))

    def words_for_folded(self, folded: str) -> list[str]:
        return self.folded_index.get(folded, [])

    def iter_folded_lengths(self, lo: int, hi: int) -> Iterator[str]:
        for length in range(max(1, lo), hi + 1):
            yield from self._by_length.get(length, ())


class PersonalLexicon:
    """Lexique personnel de l'utilisateur, persistant en JSON."""

    def __init__(self, path: str | Path | None = None, words: Iterable[str] = ()) -> None:
        self._path = Path(path) if path is not None else None
        self._words: set[str] = {w.strip() for w in words if w.strip()}
        if self._path is not None and self._path.exists():
            self.load()

    @property
    def words(self) -> set[str]:
        return set(self._words)

    def __contains__(self, word: str) -> bool:
        return word.lower() in {w.lower() for w in self._words}

    def __len__(self) -> int:
        return len(self._words)

    def add(self, word: str) -> bool:
        w = word.strip()
        if not w or not any(ch.isalpha() for ch in w):
            return False
        if w.lower() in {x.lower() for x in self._words}:
            return False
        self._words.add(w)
        self.save()
        return True

    def remove(self, word: str) -> bool:
        target = {w for w in self._words if w.lower() == word.lower()}
        if not target:
            return False
        self._words -= target
        self.save()
        return True

    def contains(self, word: str) -> bool:
        return word.lower() in {w.lower() for w in self._words}

    def load(self) -> None:
        import json

        if self._path is None or not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(data, list):
            self._words = {str(w).strip() for w in data if str(w).strip()}

    def save(self) -> None:
        import json

        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(sorted(self._words), ensure_ascii=False, indent=2), encoding="utf-8"
        )


class CompositeLexicon:
    """Vue combinée lexique principal + lexique personnel (interface Lexicon)."""

    def __init__(self, main: Lexicon, personal: PersonalLexicon | None = None) -> None:
        self.main = main
        self.personal = personal if personal is not None else PersonalLexicon()

    def __len__(self) -> int:
        return len(self.main) + len(self.personal)

    def contains(self, word: str) -> bool:
        return self.main.contains(word) or self.personal.contains(word)

    def __contains__(self, word: str) -> bool:
        return self.contains(word)

    def frequency(self, word: str) -> float:
        if self.main.contains(word):
            # les mots personnels sont prioritaires dans le classement
            return self.main.frequency(word)
        if self.personal.contains(word):
            return 1e6
        return 0.0

    def exact_folded(self, folded: str) -> list[str]:
        return self.main.exact_folded(folded)

    def words_for_folded(self, folded: str) -> list[str]:
        return self.main.words_for_folded(folded)

    def iter_folded_lengths(self, lo: int, hi: int) -> Iterator[str]:
        return self.main.iter_folded_lengths(lo, hi)
