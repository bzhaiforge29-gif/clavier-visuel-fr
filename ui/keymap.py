"""Disposition AZERTY française déclarative + automate d'états.

Aucune dépendance Qt : ce module est testable seul.

Le clavier reproduit la disposition Windows française (AZERTY) :

* rangée des chiffres avec symboles en accès secondaire (Maj) et AltGr,
* rangées AZERTY / QSDFGHJKLM / WXCVBN,
* touches mortes ``^`` ``¨`` (rangée AZERTY), ``~`` `` ` `` ``^`` ``´`` (AltGr),
* rangée « Accents » (É È Ç À … accents directs, €, guillemets, touches mortes),
* touches de fonction : Tab, Verr. Maj, Maj, Ctrl, Alt, AltGr, Windows, Menu,
  Entrée, Retour arrière, flèches.

L'état clavier (Maj, Verr. Maj, AltGr, touche morte en attente) est géré par
``KeyStateMachine`` qui retourne une liste de ``KeyResult`` à exécuter par
l'appelant (texte à injecter ou action à effectuer).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Iterator

from input import vk as V

# ---------------------------------------------------------------------------
# Touches mortes : table de composition (minuscules ; les majuscules sont
# ajoutées automatiquement).
# ---------------------------------------------------------------------------
_DEAD_BASE: dict[str, dict[str, str]] = {
    "^": {"a": "â", "e": "ê", "i": "î", "o": "ô", "u": "û", "c": "ĉ", "g": "ĝ",
          "h": "ĥ", "j": "ĵ", "s": "ŝ", "w": "ŵ", "y": "ŷ", "z": "ẑ"},
    "¨": {"a": "ä", "e": "ë", "i": "ï", "o": "ö", "u": "ü", "y": "ÿ"},
    "´": {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú", "y": "ý", "c": "ć",
          "n": "ń", "s": "ś", "z": "ź", "l": "ĺ", "g": "ǵ", "r": "ŕ"},
    "`": {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù", "n": "ǹ"},
    "~": {"a": "ã", "n": "ñ", "o": "õ", "i": "ĩ", "u": "ũ", "e": "ẽ"},
}


def _build_compose_table() -> dict[str, dict[str, str]]:
    table: dict[str, dict[str, str]] = {}
    for dead, mapping in _DEAD_BASE.items():
        entry: dict[str, str] = {}
        for base, composed in mapping.items():
            entry[base] = composed
            if base.isalpha():
                upper = composed.upper()
                entry[base.upper()] = upper
                # cas particulier : ÿ n'a pas de majuscule minuscule→Ÿ OK
        entry[" "] = dead
        entry[dead] = dead
        table[dead] = entry
    return table


DEAD_COMPOSE: dict[str, dict[str, str]] = _build_compose_table()
DEAD_KEYS = tuple(DEAD_COMPOSE)


def compose(dead: str, char: str) -> str | None:
    """Compose une touche morte avec un caractère ; ``None`` si impossible."""
    table = DEAD_COMPOSE.get(dead)
    if table is None:
        return None
    if char in table:
        return table[char]
    upper = char.upper()
    if upper in table:
        return table[upper]
    return None


# ---------------------------------------------------------------------------
# Descripteurs de touches
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KeyDef:
    """Description déclarative d'une touche."""

    id: str
    label: str
    action: str = "char"      # char | action | dead | modifier
    char: str = ""
    shift_char: str = ""
    altgr_char: str = ""
    shift_upper: bool = False  # Maj met en majuscule (touches alphabétiques)
    caps_upper: bool = False   # Verr. Maj met en majuscule
    alt_label: str = ""
    altgr_label: str = ""
    dead: str = ""
    shift_dead: str = ""
    altgr_dead: str = ""
    modifier: str = ""        # shift | caps | altgr | ctrl | alt | win | menu
    vk: int = 0               # pour action == "action" (touches virtuelles)
    extended: bool = False
    width: float = 1.0
    repeat: bool = True
    rowspan: int = 1
    tooltip: str = ""
    kind: str = "standard"     # standard | accent | modifier | action | dead | function


@dataclass
class Row:
    name: str
    keys: list[KeyDef] = field(default_factory=list)
    optional: bool = False


@dataclass(frozen=True)
class KeyResult:
    """Effet d'une pression de touche : texte à injecter ou action à exécuter."""

    kind: str            # text | action
    text: str = ""
    action: str = ""
    from_dead: bool = False


def _letter(key_id: str, lower: str, upper: str | None = None,
            altgr: str = "", width: float = 1.0) -> KeyDef:
    up = upper if upper is not None else lower.upper()
    return KeyDef(
        id=key_id, label=lower, action="char", char=lower, shift_char=up,
        altgr_char=altgr, alt_label=up, altgr_label=altgr,
        shift_upper=True, caps_upper=True, width=width,
    )


def _symbol(key_id: str, primary: str, shift: str = "", altgr: str = "",
            label: str | None = None, width: float = 1.0) -> KeyDef:
    return KeyDef(
        id=key_id, label=label if label is not None else primary, action="char",
        char=primary, shift_char=shift, altgr_char=altgr,
        alt_label=shift, altgr_label=altgr, width=width,
    )


def _dead(key_id: str, dead: str, shift_dead: str = "", altgr_dead: str = "",
          label: str | None = None, width: float = 1.0) -> KeyDef:
    labels = [dead]
    if shift_dead:
        labels.append(shift_dead)
    return KeyDef(
        id=key_id, label=label if label is not None else dead, action="dead",
        dead=dead, shift_dead=shift_dead, altgr_dead=altgr_dead,
        alt_label=shift_dead, altgr_label=altgr_dead, width=width, repeat=False,
        kind="dead", tooltip="Touche morte : appuyez sur une voyelle ensuite",
    )


def _modifier(key_id: str, modifier: str, label: str, width: float = 1.0,
              tooltip: str = "") -> KeyDef:
    return KeyDef(
        id=key_id, label=label, action="modifier", modifier=modifier,
        width=width, repeat=False, kind="modifier", tooltip=tooltip,
    )


def _action(key_id: str, action: str, label: str, vk: int = 0, width: float = 1.0,
            repeated: bool = True, tooltip: str = "", kind: str = "action") -> KeyDef:
    return KeyDef(
        id=key_id, label=label, action="action", vk=vk, width=width, repeat=repeated,
        tooltip=tooltip, kind=kind, char=action,
    )


# ---------------------------------------------------------------------------
# Construction de la disposition
# ---------------------------------------------------------------------------
def build_rows() -> list[Row]:
    """Retourne les rangées du clavier (déclaratif, facile à maintenir)."""
    numbers = Row("numbers", [
        _symbol("k_sup2", "²", "", "", label="²", width=1.0),
        _symbol("k_amp", "&", "1"),
        _symbol("k_eacute", "é", "2"),
        _symbol("k_quot", '"', "3", "#"),
        _symbol("k_apos", "'", "4", "{"),
        _symbol("k_lparen", "(", "5", "["),
        _symbol("k_minus", "-", "6", "|"),
        _symbol("k_egrave", "è", "7"),
        _symbol("k_underscore", "_", "8", "\\"),
        _symbol("k_ccedil", "ç", "9"),
        _symbol("k_agrave", "à", "0", "@"),
        _symbol("k_rparen", ")", "°", "]"),
        _symbol("k_equal", "=", "+", "}"),
        _action("k_backspace", "backspace", "⌫", V.VK_BACK, width=1.5,
                tooltip="Retour arrière"),
    ])
    # Accès AltGr des touches de la rangée des chiffres
    numbers.keys[0] = KeyDef(id="k_sup2", label="²", action="char", char="²",
                             altgr_dead="~", altgr_label="~", width=1.0)
    numbers.keys[7] = replace(numbers.keys[7], altgr_dead="`", altgr_label="`")
    numbers.keys[9] = replace(numbers.keys[9], altgr_dead="^", altgr_label="^")
    # Verr. Maj met en majuscule les voyelles accentuées de la rangée chiffres
    for idx in (2, 7, 9, 10):
        numbers.keys[idx] = replace(numbers.keys[idx], caps_upper=True)

    azerty = Row("azerty", [
        _action("k_tab", "tab", "⇥", V.VK_TAB, width=1.5, repeated=False,
                tooltip="Tabulation"),
        _letter("k_a", "a", altgr="æ"),
        _letter("k_z", "z"),
        _letter("k_e", "e", altgr="€"),
        _letter("k_r", "r"),
        _letter("k_t", "t"),
        _letter("k_y", "y"),
        _letter("k_u", "u"),
        _letter("k_i", "i"),
        _letter("k_o", "o", altgr="œ"),
        _letter("k_p", "p"),
        _dead("k_circumflex", "^", shift_dead="¨"),
        _symbol("k_dollar", "$", "£", "¤"),
        KeyDef(id="k_enter", label="⏎ Entrée", action="action", vk=V.VK_RETURN,
               char="enter", width=1.5, repeat=False, rowspan=2, kind="action",
               tooltip="Entrée"),
    ])

    home = Row("home", [
        _modifier("k_caps", "caps", "Verr. Maj", width=1.75,
                  tooltip="Verrouillage majuscules (double-clic)"),
        _letter("k_q", "q"),
        _letter("k_s", "s"),
        _letter("k_d", "d"),
        _letter("k_f", "f"),
        _letter("k_g", "g"),
        _letter("k_h", "h"),
        _letter("k_j", "j"),
        _letter("k_k", "k"),
        _letter("k_l", "l"),
        _letter("k_m", "m"),
        KeyDef(id="k_ugrave", label="ù", action="char", char="ù", shift_char="%",
               altgr_char="", alt_label="%", altgr_dead="´", altgr_label="´",
               caps_upper=True, width=1.0),
        _symbol("k_asterisk", "*", "µ"),
    ])

    bottom = Row("bottom", [
        _modifier("k_lshift", "shift", "⇧ Maj", width=1.5, tooltip="Majuscule (une frappe)"),
        _symbol("k_lt", "<", ">"),
        _letter("k_w", "w"),
        _letter("k_x", "x"),
        _letter("k_c", "c"),
        _letter("k_v", "v"),
        _letter("k_b", "b"),
        _letter("k_n", "n"),
        _symbol("k_comma", ",", "?"),
        _symbol("k_semicolon", ";", "."),
        _symbol("k_colon", ":", "/"),
        _symbol("k_exclam", "!", "§"),
        _modifier("k_rshift", "shift", "⇧ Maj", width=1.75, tooltip="Majuscule (une frappe)"),
    ])

    space = Row("space", [
        _modifier("k_ctrl", "ctrl", "Ctrl", width=1.25),
        _modifier("k_alt", "alt", "Alt", width=1.0),
        KeyDef(id="k_space", label="Espace", action="char", char=" ", shift_char=" ",
               width=5.0, repeat=True, kind="action", tooltip="Espace"),
        _modifier("k_altgr", "altgr", "AltGr", width=1.25,
                  tooltip="AltGr (une frappe) : symboles et accents"),
        KeyDef(id="k_win", label="⊞", action="action", vk=V.VK_LWIN, char="win",
               width=1.0, repeat=False, extended=True, tooltip="Touche Windows",
               kind="action"),
        KeyDef(id="k_menu", label="☰", action="action", vk=V.VK_APPS, char="menu",
               width=1.0, repeat=False, extended=True, tooltip="Menu contextuel",
               kind="action"),
        KeyDef(id="k_left", label="◀", action="action", vk=V.VK_LEFT, char="left",
               width=1.0, extended=True, kind="action", tooltip="Flèche gauche"),
        KeyDef(id="k_up", label="▲", action="action", vk=V.VK_UP, char="up",
               width=1.0, extended=True, repeat=False, kind="action", tooltip="Flèche haut"),
        KeyDef(id="k_down", label="▼", action="action", vk=V.VK_DOWN, char="down",
               width=1.0, extended=True, repeat=False, kind="action", tooltip="Flèche bas"),
        KeyDef(id="k_right", label="▶", action="action", vk=V.VK_RIGHT, char="right",
               width=1.0, extended=True, kind="action", tooltip="Flèche droite"),
    ])

    accents = Row("accents", [
        _letter("acc_eacute", "é", "É", width=0.78),
        _letter("acc_egrave", "è", "È", width=0.78),
        _letter("acc_ecirc", "ê", "Ê", width=0.78),
        _letter("acc_edier", "ë", "Ë", width=0.78),
        _letter("acc_ccedil", "ç", "Ç", width=0.78),
        _letter("acc_agrave", "à", "À", width=0.78),
        _letter("acc_acirc", "â", "Â", width=0.78),
        _letter("acc_icirc", "î", "Î", width=0.78),
        _letter("acc_idier", "ï", "Ï", width=0.78),
        _letter("acc_ocirc", "ô", "Ô", width=0.78),
        _letter("acc_ucirc", "û", "Û", width=0.78),
        _letter("acc_ugrave", "ù", "Ù", width=0.78),
        _letter("acc_oe", "œ", "Œ", width=0.78),
        _letter("acc_ae", "æ", "Æ", width=0.78),
        _symbol("acc_euro", "€", width=0.78),
        _symbol("acc_laquo", "«", "‹", width=0.78),
        _symbol("acc_raquo", "»", "›", width=0.78),
        _symbol("acc_apos", "’", width=0.78),
        _dead("acc_dead_acute", "´", label="´", width=0.78),
        _dead("acc_dead_grave", "`", label="`", width=0.78),
    ], optional=True)

    return [numbers, azerty, home, bottom, space, accents]


class KeyboardLayout:
    """Disposition complète, indexée par identifiant de touche."""

    def __init__(self, rows: list[Row] | None = None) -> None:
        self.rows: list[Row] = rows if rows is not None else build_rows()
        self.by_id: dict[str, KeyDef] = {}
        for row in self.rows:
            for key in row.keys:
                if key.id in self.by_id:
                    raise ValueError(f"Identifiant de touche dupliqué : {key.id}")
                self.by_id[key.id] = key

    def key(self, key_id: str) -> KeyDef:
        return self.by_id[key_id]

    def keys(self) -> Iterator[KeyDef]:
        for row in self.rows:
            yield from row.keys

    def all_keys(self) -> list[KeyDef]:
        return list(self.keys())


# ---------------------------------------------------------------------------
# Automate d'états
# ---------------------------------------------------------------------------
class KeyStateMachine:
    """Gère Maj (ponctuel), Verr. Maj, AltGr, Ctrl/Alt et touches mortes."""

    def __init__(self, layout: KeyboardLayout | None = None) -> None:
        self.layout = layout if layout is not None else KeyboardLayout()
        self.shift = False
        self.caps = False
        self.altgr = False
        self.ctrl = False
        self.alt = False
        self.dead: str = ""

    # --- état ------------------------------------------------------------
    def reset(self) -> None:
        self.shift = False
        self.caps = False
        self.altgr = False
        self.ctrl = False
        self.alt = False
        self.dead = ""

    def reset_modifiers(self) -> None:
        self.shift = False
        self.altgr = False
        self.ctrl = False
        self.alt = False

    def _modifier_result(self, modifier: str) -> None:
        """Met à jour l'état pour une touche modificatrice (aucun résultat émis)."""
        if modifier == "shift":
            self.shift = not self.shift
        elif modifier == "caps":
            self.caps = not self.caps
        elif modifier == "altgr":
            self.altgr = not self.altgr
        elif modifier == "ctrl":
            self.ctrl = not self.ctrl
        elif modifier == "alt":
            self.alt = not self.alt

    # --- résolution d'une touche ------------------------------------------
    def resolve_text(self, key: KeyDef) -> tuple[str, str]:
        """Retourne ("text", chaîne) ou ("dead", touche_morte) pour une touche char/dead."""
        if key.action == "dead":
            if self.altgr and key.altgr_dead:
                return ("dead", key.altgr_dead)
            if self.shift and key.shift_dead:
                return ("dead", key.shift_dead)
            if key.dead:
                return ("dead", key.dead)
            return ("text", "")
        # action char
        if self.altgr:
            if key.altgr_dead:
                return ("dead", key.altgr_dead)
            if key.altgr_char:
                text = key.altgr_char
                if key.shift_upper and self.shift and text and text.isalpha():
                    text = text.upper()
                return ("text", text)
        if key.shift_upper and key.caps_upper:
            # touche alphabétique classique : Maj XOR Verr. Maj
            upper = self.shift ^ self.caps
            base = key.char or key.label
            return ("text", base.upper() if upper else base.lower())
        if self.shift and key.shift_char:
            return ("text", key.shift_char)
        if self.caps and key.caps_upper and key.char:
            return ("text", key.char.upper())
        return ("text", key.char)

    # --- pression --------------------------------------------------------
    def press(self, key: KeyDef) -> list[KeyResult]:
        """Applique une pression de touche et retourne les effets à exécuter."""
        if key.action == "modifier":
            if key.modifier in {"shift", "caps", "altgr", "ctrl", "alt"}:
                self._modifier_result(key.modifier)
            return []

        results: list[KeyResult] = []
        pending = self.dead

        # 1) Résolution de la touche elle-même
        if key.action == "dead":
            _, new_dead = self.resolve_text(key)
            if pending:
                # deux touches mortes : la première est émise telle quelle
                results.append(KeyResult("text", text=pending, from_dead=True))
            self.dead = new_dead
            self._after_key()
            return results

        if key.action == "char":
            kind, value = self.resolve_text(key)
            if kind == "dead":
                if pending:
                    results.append(KeyResult("text", text=pending, from_dead=True))
                self.dead = value
                self._after_key()
                return results
            # texte
            if pending and value:
                first = value[0]
                composed = compose(pending, first)
                if composed is not None:
                    results.append(KeyResult("text", text=composed + value[1:], from_dead=True))
                else:
                    results.append(KeyResult("text", text=pending + value, from_dead=True))
                self.dead = ""
            else:
                if pending:
                    results.append(KeyResult("text", text=pending, from_dead=True))
                    self.dead = ""
                if value:
                    results.append(KeyResult("text", text=value))
            self._after_key()
            return results

        # 2) Action (entrée, tab, retour arrière, flèches, etc.)
        action = key.char or key.id
        if pending and action == "backspace":
            # Retour arrière annule la touche morte sans rien effacer
            self.dead = ""
            self._after_key()
            return results
        if pending:
            results.append(KeyResult("text", text=pending, from_dead=True))
            self.dead = ""
        if action == "backspace":
            results.append(KeyResult("action", action="backspace"))
        else:
            results.append(KeyResult("action", action=action, from_dead=False))
        self._after_key()
        return results

    def press_id(self, key_id: str) -> list[KeyResult]:
        return self.press(self.layout.key(key_id))

    def _after_key(self) -> None:
        """Les modificateurs ponctuels retombent après chaque touche."""
        self.shift = False
        self.altgr = False
        self.ctrl = False
        self.alt = False

    # --- combinaison en cours (visuel) -------------------------------------
    def modifiers_active(self) -> list[str]:
        active: list[str] = []
        if self.ctrl:
            active.append("ctrl")
        if self.alt:
            active.append("alt")
        if self.altgr:
            active.append("altgr")
        if self.shift:
            active.append("maj")
        if self.caps:
            active.append("verr.maj")
        return active
