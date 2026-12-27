"""Moteur de suggestions et d'autocorrection françaises (hors-ligne).

Le moteur suit le mot en cours de frappe à partir des caractères émis par le
clavier virtuel (il n'accède jamais au contenu de l'application cible).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from correction.lexicon import CompositeLexicon, Lexicon, PersonalLexicon, fold

# Fautes fréquentes corrigées automatiquement (option « Correction
# automatique ») — uniquement des mots isolés, jamais d'expression.
AUTOCORRECT_MAP: dict[str, str] = {
    "bcp": "beaucoup",
    "qd": "quand",
    "qnd": "quand",
    "tjs": "toujours",
    "tjrs": "toujours",
    "kel": "quel",
    "kelle": "quelle",
    "kes": "quels",
    "keske": "qu'est-ce que",
    "pk": "pourquoi",
    "pq": "pourquoi",
    "tt": "tout",
    "tte": "toute",
    "slt": "salut",
    "dsl": "désolé",
    "mrc": "merci",
    "stp": "s'il te plaît",
    "svp": "s'il vous plaît",
}

_SEPARATORS = set(" \t\n.,;:!?«»\"()[]{}…—–-/'’")

# Fragments d'élision / mots composés coupés par une apostrophe ou un tiret :
# jamais signalés comme fautes (« aujourd'hui », « qu'il », « peut-être »…).
ELISIONS = frozenset({
    "l", "d", "j", "n", "s", "c", "m", "t", "qu", "jusqu", "lorsqu", "puisqu",
    "quoiqu", "quelqu", "presqu", "aujourd", "hui", "entr",
})


def _is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch in "_"


@dataclass
class CorrectionEvent:
    """Résultat de la validation d'un mot (sur espace, ponctuation, entrée)."""

    kind: str = "none"            # none | suggestion | autocorrect
    word: str = ""
    separator: str = ""
    suggestions: list[str] = field(default_factory=list)
    autocorrect: str = ""
    accepted: bool = True


@dataclass
class Replacement:
    """Remplacement à effectuer dans l'application cible."""

    backspaces: int
    text: str


def damerau_levenshtein(a: str, b: str, max_dist: int = 2) -> int:
    """Distance d'édition (Damerau-Levenshtein, transpositions incluses).

    Retourne ``max_dist + 1`` dès que la distance dépasse ``max_dist``.
    """
    la, lb = len(a), len(b)
    if abs(la - lb) > max_dist:
        return max_dist + 1
    if a == b:
        return 0
    if la == 0:
        return lb
    if lb == 0:
        return la
    prev2: list[int] | None = None
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        ca = a[i - 1]
        row_min = cur[0]
        for j in range(1, lb + 1):
            cb = b[j - 1]
            cost = 0 if ca == cb else 1
            val = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if (
                prev2 is not None
                and i > 1
                and j > 1
                and ca == b[j - 2]
                and a[i - 2] == cb
            ):
                val = min(val, prev2[j - 2] + 1)
            cur[j] = val
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
        prev2, prev = prev, cur
    return prev[lb]


def adapt_case(suggestion: str, original: str) -> str:
    """Reproduit la casse du mot d'origine sur la suggestion."""
    if not original:
        return suggestion
    if len(original) > 1 and original.isupper():
        return suggestion.upper()
    if original[0].isupper():
        return suggestion[:1].upper() + suggestion[1:]
    return suggestion


class SuggestionEngine:
    """Suit le mot courant, propose jusqu'à 5 suggestions, gère l'autocorrection."""

    def __init__(
        self,
        lexicon: Lexicon | CompositeLexicon,
        personal: PersonalLexicon | None = None,
        autocorrect_map: dict[str, str] | None = None,
        max_suggestions: int = 5,
        autocorrect_enabled: bool = False,
    ) -> None:
        if isinstance(lexicon, Lexicon):
            self.lexicon = CompositeLexicon(lexicon, personal)
        else:
            self.lexicon = lexicon
        self.max_suggestions = max_suggestions
        self.autocorrect_map = dict(AUTOCORRECT_MAP if autocorrect_map is None else autocorrect_map)
        self.autocorrect_enabled = autocorrect_enabled
        self._buffer: list[str] = []
        self._pending: CorrectionEvent | None = None
        self._cache: dict[str, list[str]] = {}

    # --- propriétés --------------------------------------------------------
    @property
    def current_word(self) -> str:
        return "".join(self._buffer)

    @property
    def pending_event(self) -> CorrectionEvent | None:
        return self._pending

    @property
    def personal(self) -> PersonalLexicon:
        return self.lexicon.personal

    # --- flux de frappe -----------------------------------------------------
    def reset(self) -> None:
        self._buffer.clear()
        self._pending = None

    def forget_word(self) -> None:
        """Oublie le mot en cours sans le valider (ex. après une dictée)."""
        self._buffer.clear()
        self._pending = None

    def backspace(self) -> None:
        if self._buffer:
            self._buffer.pop()
        else:
            self._pending = None

    def clear_pending(self) -> None:
        self._pending = None

    def process_text(self, text: str) -> list[CorrectionEvent]:
        """Analyse un texte émis par le clavier ; retourne les événements produits."""
        events: list[CorrectionEvent] = []
        for ch in text:
            if _is_word_char(ch):
                self._buffer.append(ch)
            else:
                if self._buffer:
                    event = self.check_word(separator=ch)
                    if event is not None:
                        events.append(event)
                else:
                    self._pending = None
        return events

    def check_word(self, separator: str = " ") -> CorrectionEvent | None:
        """Valide le mot courant ; retourne un événement si suggestion/autocorrection."""
        word = "".join(self._buffer)
        self._buffer.clear()
        if not word:
            self._pending = None
            return None
        if not any(c.isalpha() for c in word) or any(c.isdigit() for c in word):
            self._pending = None
            return CorrectionEvent(kind="none", word=word, separator=separator, accepted=True)

        lower = word.lower()
        if len(word) < 2 or lower in ELISIONS:
            self._pending = None
            return CorrectionEvent(kind="none", word=word, separator=separator, accepted=True)
        if self.lexicon.contains(lower) or self.lexicon.personal.contains(lower):
            self._pending = None
            return CorrectionEvent(kind="none", word=word, separator=separator, accepted=True)

        autocorrect = ""
        if lower in self.autocorrect_map:
            autocorrect = adapt_case(self.autocorrect_map[lower], word)

        suggestions = self.suggest(word)
        if suggestions and suggestions[0].lower() == lower:
            suggestions = suggestions[1:]

        if autocorrect:
            event = CorrectionEvent(
                kind="autocorrect", word=word, separator=separator,
                suggestions=suggestions, autocorrect=autocorrect, accepted=False,
            )
        elif suggestions:
            event = CorrectionEvent(
                kind="suggestion", word=word, separator=separator,
                suggestions=suggestions, accepted=False,
            )
        else:
            event = CorrectionEvent(kind="none", word=word, separator=separator, accepted=False)
        self._pending = event if event.kind != "none" else None
        return event

    # --- suggestions -----------------------------------------------------------
    def suggest(self, word: str, limit: int | None = None) -> list[str]:
        """Suggestions triées (distance, longueur, fréquence) pour un mot inconnu."""
        limit = limit or self.max_suggestions
        key = word.lower()
        cached = self._cache.get(key)
        if cached is not None:
            return cached[:limit]
        if not key:
            return []

        fw = fold(key)
        maxd = 1 if len(fw) <= 4 else 2
        scored: dict[str, tuple] = {}

        # 1) restauration d'accents / ligatures : forme repliée identique
        for cand in self.lexicon.exact_folded(fw):
            if cand != key:
                scored[cand] = (0, -self.lexicon.frequency(cand), 0, cand)

        # 2) distance d'édition sur la forme repliée
        n_fw = len(fw)
        for cand_folded in self.lexicon.iter_folded_lengths(n_fw - maxd, n_fw + maxd):
            if cand_folded == fw:
                continue
            # pré-filtre : une faute isolée conserve presque toujours la
            # première lettre ou la longueur du mot
            if cand_folded[:1] != fw[:1] and len(cand_folded) != n_fw:
                continue
            d = damerau_levenshtein(fw, cand_folded, maxd)
            if d > maxd:
                continue
            for cand in self.lexicon.words_for_folded(cand_folded):
                if cand == key or cand in scored:
                    continue
                score = (d + 0.1, -self.lexicon.frequency(cand), abs(len(cand) - len(key)), cand)
                scored[cand] = score
        # les correspondances exactes (distance 0) passent devant
        ranked = sorted(scored.values())[: limit * 2]
        out = [item[3] for item in ranked][:limit]
        self._cache[key] = out
        if len(self._cache) > 512:
            self._cache.clear()
        return out

    # --- remplacement ------------------------------------------------------------
    def replacement_for(self, word: str, separator: str, suggestion: str) -> Replacement:
        """Calcule le remplacement du mot déjà tapé (et de son séparateur)."""
        new_word = adapt_case(suggestion, word)
        backspaces = len(word) + len(separator)
        return Replacement(backspaces=backspaces, text=new_word + separator)

    # --- lexique personnel ---------------------------------------------------------
    def add_personal_word(self, word: str) -> bool:
        self._cache.clear()
        return self.lexicon.personal.add(word)
