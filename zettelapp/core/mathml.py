"""LaTeX formulas as MathML, for pages that show maths without running scripts.

The Android reading view, a WebView with JavaScript off, shows formulas this way: Chromium
lays MathML out itself. It reads the LaTeX the desktop draws as pictures
(zettelapp/ui/mathrender.py), with the same symbols: fractions, roots, scripts, Greek
letters, big operators with limits, brackets, accents, matrices, cases and aligned
equations. A formula it cannot read gives None, and the page shows the formula's source.

Spaces between symbols follow TeX's rules (The TeXbook, chapter 18) rather than the
browser's operator dictionary, so a formula is spaced as LaTeX would space it.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, replace

MAX_LATEX = 2000
MAX_DEPTH = 24

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ϵ", "varepsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "ϑ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "varpi": "ϖ", "rho": "ρ",
    "varrho": "ϱ", "sigma": "σ", "varsigma": "ς", "tau": "τ", "upsilon": "υ", "phi": "ϕ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π",
    "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}  # fmt: skip
BINARY = {
    "pm": "±", "mp": "∓", "times": "×", "div": "÷", "cdot": "⋅", "ast": "∗", "star": "⋆",
    "circ": "∘", "bullet": "∙", "cup": "∪", "cap": "∩", "wedge": "∧", "land": "∧",
    "vee": "∨", "lor": "∨", "oplus": "⊕", "otimes": "⊗", "setminus": "∖", "dagger": "†",
}  # fmt: skip
RELATION = {
    "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "ne": "≠", "approx": "≈",
    "equiv": "≡", "sim": "∼", "simeq": "≃", "cong": "≅", "propto": "∝", "ll": "≪", "gg": "≫",
    "in": "∈", "notin": "∉", "ni": "∋", "subset": "⊂", "supset": "⊃", "subseteq": "⊆",
    "supseteq": "⊇", "perp": "⊥", "parallel": "∥", "mid": "∣", "to": "→",
    "rightarrow": "→", "leftarrow": "←", "gets": "←", "leftrightarrow": "↔",
    "Rightarrow": "⇒", "Leftarrow": "⇐", "Leftrightarrow": "⇔", "implies": "⟹",
    "iff": "⟺", "mapsto": "↦", "uparrow": "↑", "downarrow": "↓", "longrightarrow": "⟶",
    "longleftarrow": "⟵", "vdash": "⊢", "models": "⊨", "colon": ":",
}  # fmt: skip
ORDINARY = {
    "infty": "∞", "partial": "∂", "nabla": "∇", "forall": "∀", "exists": "∃", "nexists": "∄",
    "emptyset": "∅", "varnothing": "∅", "neg": "¬", "lnot": "¬", "hbar": "ℏ", "ell": "ℓ",
    "Re": "ℜ", "Im": "ℑ", "aleph": "ℵ", "angle": "∠", "prime": "′", "ldots": "…",
    "dots": "…", "cdots": "⋯", "vdots": "⋮", "ddots": "⋱", "top": "⊤", "bot": "⊥",
    "triangle": "△", "degree": "°", "ldotp": ".", "surd": "√", "backslash": "\\",
    "lbrace": "{", "rbrace": "}", "langle": "⟨", "rangle": "⟩", "lfloor": "⌊", "rfloor": "⌋",
    "lceil": "⌈", "rceil": "⌉", "vert": "|", "Vert": "‖", "|": "‖",
    "%": "%", "$": "$", "&": "&", "#": "#", "_": "_", "lbrack": "[", "rbrack": "]",
    "{": "{", "}": "}",
}  # fmt: skip
BIG = {"sum": "∑", "prod": "∏", "coprod": "∐", "int": "∫", "iint": "∬", "iiint": "∭",
       "oint": "∮", "bigcup": "⋃", "bigcap": "⋂", "bigoplus": "⨁", "bigotimes": "⨂",
       "bigvee": "⋁", "bigwedge": "⋀"}  # fmt: skip
INTEGRALS = {"int", "iint", "iiint", "oint"}
FUNCTIONS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh",
    "tanh", "coth", "log", "ln", "lg", "exp", "min", "max", "sup", "inf", "lim", "limsup",
    "liminf", "det", "dim", "ker", "deg", "gcd", "arg", "Pr", "mod", "hom",
}  # fmt: skip
LIMITS_ABOVE = {"lim", "limsup", "liminf", "min", "max", "sup", "inf", "det", "gcd", "Pr"}
SPACES = {",": 0.1667, ":": 0.2222, ";": 0.2778, "!": -0.1667, "quad": 1.0, "qquad": 2.0,
          " ": 0.2778}  # fmt: skip
# \command: (the accent's character, whether it stretches over the whole argument)
ACCENTS = {
    "hat": ("ˆ", False), "widehat": ("ˆ", True), "check": ("ˇ", False), "tilde": ("˜", False),
    "widetilde": ("˜", True), "bar": ("¯", False), "overline": ("‾", True),
    "vec": ("→", False), "dot": ("˙", False), "ddot": ("¨", False), "acute": ("´", False),
    "grave": ("`", False), "breve": ("˘", False),
}  # fmt: skip
DELIMS = {"(", ")", "[", "]", "{", "}", "|", "‖", "⟨", "⟩", "⌊", "⌋", "⌈", "⌉", "/", "\\"}
OPENERS = {"(", "[", "{", "⟨", "⌊", "⌈"}
CLOSERS = {")", "]", "}", "⟩", "⌋", "⌉"}
BIG_SIZES = {"big": "1.2em", "Big": "1.623em", "bigg": "2.047em", "Bigg": "2.470em"}
MATRICES = {
    "matrix": ("", ""), "pmatrix": ("(", ")"), "bmatrix": ("[", "]"), "Bmatrix": ("{", "}"),
    "vmatrix": ("|", "|"), "Vmatrix": ("‖", "‖"), "cases": ("{", ""), "aligned": ("", ""),
    "align": ("", ""), "align*": ("", ""), "array": ("", ""), "gathered": ("", ""),
    "split": ("", ""), "smallmatrix": ("", ""),
}  # fmt: skip
PAIRED = {"aligned", "align", "align*", "split"}  # columns go right, left, right, left…
DISPLAYED = PAIRED | {"gathered"}  # their cells are in display style, as in LaTeX


def _alphabet(upper: int, lower: int, digits: int | None, **holes: str) -> dict[str, str]:
    """Letters (and digits) in one of Unicode's mathematical alphabets."""
    out = {chr(65 + i): chr(upper + i) for i in range(26)}
    out.update({chr(97 + i): chr(lower + i) for i in range(26)})
    if digits is not None:
        out.update({str(i): chr(digits + i) for i in range(10)})
    out.update(holes)  # letters Unicode had before, in Letterlike Symbols
    return out


_BOLD_GREEK = {chr(0x391 + i): chr(0x1D6A8 + i) for i in range(25) if i != 17}
_BOLD_GREEK.update({chr(0x3B1 + i): chr(0x1D6C2 + i) for i in range(25)})
ALPHABETS = {
    "bf": _alphabet(0x1D400, 0x1D41A, 0x1D7CE) | _BOLD_GREEK,
    "bb": _alphabet(0x1D538, 0x1D552, 0x1D7D8, C="ℂ", H="ℍ", N="ℕ", P="ℙ", Q="ℚ", R="ℝ", Z="ℤ"),
    "cal": _alphabet(
        0x1D49C, 0x1D4B6, None, **dict(zip("BEFHILMRego", "ℬℰℱℋℐℒℳℛℯℊℴ", strict=True))
    ),
    "frak": _alphabet(0x1D504, 0x1D51E, None, C="ℭ", H="ℌ", I="ℑ", R="ℜ", Z="ℨ"),
    "tt": _alphabet(0x1D670, 0x1D68A, 0x1D7F6),
}
_BINARY_CHARS = set(BINARY.values()) | {"+", "−", "∗"}
_RELATION_CHARS = set(RELATION.values()) | {"=", "<", ">"}
_BIG_CHARS = {v: k for k, v in BIG.items()}
_TOKEN = re.compile(r"\\([A-Za-z]+\*?|.)|(.)", re.S)
BLANKS = (" ", "\n", "\t", "\r")

# The kinds of atom TeX spaces differently, and a space between atoms (not an atom itself).
ORD, OP, BIN, REL, OPEN, CLOSE, PUNCT, INNER, SPACE = (
    "ord", "op", "bin", "rel", "open", "close", "punct", "inner", "space",
)  # fmt: skip
_THIN, _MEDIUM, _THICK = "0.1667em", "0.2222em", "0.2778em"
# The space between two kinds of atom, and whether it is left out in sub- and superscripts.
_GAPS = {
    (ORD, OP): (_THIN, False), (ORD, BIN): (_MEDIUM, True), (ORD, REL): (_THICK, True),
    (ORD, INNER): (_THIN, True), (OP, ORD): (_THIN, False), (OP, OP): (_THIN, False),
    (OP, REL): (_THICK, True), (OP, INNER): (_THIN, True), (BIN, ORD): (_MEDIUM, True),
    (BIN, OP): (_MEDIUM, True), (BIN, OPEN): (_MEDIUM, True), (BIN, INNER): (_MEDIUM, True),
    (REL, ORD): (_THICK, True), (REL, OP): (_THICK, True), (REL, OPEN): (_THICK, True),
    (REL, INNER): (_THICK, True), (CLOSE, OP): (_THIN, False), (CLOSE, BIN): (_MEDIUM, True),
    (CLOSE, REL): (_THICK, True), (CLOSE, INNER): (_THIN, True), (PUNCT, ORD): (_THIN, True),
    (PUNCT, OP): (_THIN, True), (PUNCT, REL): (_THIN, True), (PUNCT, OPEN): (_THIN, True),
    (PUNCT, CLOSE): (_THIN, True), (PUNCT, PUNCT): (_THIN, True), (PUNCT, INNER): (_THIN, True),
    (INNER, ORD): (_THIN, True), (INNER, OP): (_THIN, False), (INNER, BIN): (_MEDIUM, True),
    (INNER, REL): (_THICK, True), (INNER, OPEN): (_THIN, True), (INNER, PUNCT): (_THIN, True),
    (INNER, INNER): (_THIN, True),
}  # fmt: skip
EMPTY = "<mrow></mrow>"


class MathError(ValueError):
    """The formula is not LaTeX this module reads."""


@dataclass(frozen=True)
class _Style:
    kind: str = "it"  # it | rm | bf | bb | cal | frak | tt
    level: int = 0  # 0 in the formula itself, 1 in its scripts, 2 in theirs
    display: bool = False


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


def _mo(text: str, stretchy: bool = False, extra: str = "") -> str:
    """An operator with no space of its own: _join puts TeX's spaces between atoms."""
    flag = "true" if stretchy else "false"
    return f'<mo stretchy="{flag}" lspace="0" rspace="0"{extra}>{_esc(text)}</mo>'


def _fence(char: str, size: str = "") -> str:
    """A bracket as tall as what it encloses (or *size*); none for "" or ".\""""
    if not char or char == ".":
        return ""
    sizes = f' minsize="{size}" maxsize="{size}"' if size else ""
    return _mo(char, True, ' symmetric="true"' + sizes)


def _join(items: list[tuple[str, str]], level: int, first: str | None = None) -> str:
    """Atoms as one MathML element, with TeX's spaces between them. *first* is the kind of
    atom taken to come before them (none at the start of a formula)."""
    kinds = [kind for kind, _markup in items]
    real = [i for i, kind in enumerate(kinds) if kind != SPACE]
    prev = first
    for n, i in enumerate(real):
        # A binary operator with nothing to join on one side is a sign: -x, a = -b, (+1).
        if kinds[i] == BIN and prev in (None, BIN, OP, REL, OPEN, PUNCT):
            kinds[i] = ORD
        elif kinds[i] in (REL, CLOSE, PUNCT) and prev == BIN:
            kinds[real[n - 1]] = ORD
        prev = kinds[i]
    if real and kinds[real[-1]] == BIN:
        kinds[real[-1]] = ORD
    out: list[str] = []
    prev = first
    for (_kind, markup), kind in zip(items, kinds, strict=True):
        if kind != SPACE:
            gap = _GAPS.get((prev, kind)) if prev else None
            if gap and (level == 0 or not gap[1]):
                out.append(f'<mspace width="{gap[0]}"/>')
            prev = kind
        out.append(markup)
    if len(out) == 1:
        return out[0]
    return "<mrow>" + "".join(out) + "</mrow>"


Atom = tuple[str, str, bool]  # kind, markup, whether scripts go under and over it


# What a step of _Parser.command answers for a command it doesn't handle (None is an answer:
# a command that draws nothing).
_UNKNOWN = object()


# Signs typed as themselves that have a role of their own: - is a minus, ' a prime, ! closes.
_TYPED_SIGNS = {
    "-": (BIN, "−"), "*": (BIN, "∗"), ":": (REL, ":"), ",": (PUNCT, ","), ";": (PUNCT, ";"),
    "!": (CLOSE, "!"), "?": (CLOSE, "?"), "'": (ORD, "′"),
}  # fmt: skip


# The font each command sets its argument in.
_FONT_KINDS = {
    "mathbf": "bf", "boldsymbol": "bf", "bm": "bf", "textbf": "bf", "mathbfit": "bf",
    "mathit": "it", "textit": "it", "mathnormal": "it", "mathbb": "bb", "Bbb": "bb",
    "mathcal": "cal", "mathscr": "cal", "mathfrak": "frak",
}  # fmt: skip


class LatexReader:
    """A formula's tokens and how its groups are read: what this module's writer (MathML) and
    the desktop's (ui/mathrender.py, which draws) share. A writer adds `row`, the atoms up to a
    stop token, and `single`, one atom with no scripts."""

    def __init__(self, source: str):
        self.tokens = [(m[1] or m[2], m[1] is not None) for m in _TOKEN.finditer(source)]
        self.pos = 0
        self.depth = 0

    def row(self, st, stop: tuple[str, ...]):
        raise NotImplementedError

    def single(self, st):
        raise NotImplementedError

    def peek(self) -> tuple[str | None, bool]:
        """The next token, and whether it is a command."""
        return self.tokens[self.pos] if self.pos < len(self.tokens) else (None, False)

    def next(self) -> tuple[str | None, bool]:
        token = self.peek()
        self.pos += 1
        return token

    def at(self, text: str, command: bool = False) -> bool:
        return self.peek() == (text, command)

    def skip_space(self) -> None:
        while self.peek()[0] in BLANKS and not self.peek()[1]:
            self.pos += 1

    def parse(self, st):
        body = self.row(st, stop=())
        if self.pos < len(self.tokens):
            raise MathError("Unexpected " + str(self.peek()[0]))
        return body

    def argument(self, st):
        """One group `{...}` or one token, as the argument of a command or a script."""
        self.skip_space()
        if self.peek()[0] is None:
            raise MathError("Missing argument")
        if not self.at("{"):
            return self.single(st)
        self.next()
        body = self.row(st, stop=("}",))
        if not self.at("}"):
            raise MathError("Missing }")
        self.next()
        return body

    def optional(self, st):
        """An `[...]` argument, or None when there is none."""
        self.skip_space()
        if not self.at("["):
            return None
        self.next()
        body = self.row(st, stop=("]",))
        if self.at("]"):
            self.next()
        return body

    def raw_group(self) -> str:
        """The text of a `{...}` group, unformatted: an environment's name."""
        self.skip_space()
        if not self.at("{"):
            raise MathError("Missing {")
        self.next()
        out = []
        while self.pos < len(self.tokens) and not self.at("}"):
            out.append(self.next()[0] or "")
        self.next()
        return "".join(out).strip()


class _Parser(LatexReader):
    def row(self, st: _Style, stop: tuple[str, ...], first: str | None = None) -> str:
        """The atoms up to a stop token (`}`, `&`, `\\\\`, `\\end`…), which stays unread."""
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise MathError("Too deeply nested")
        items: list[tuple[str, str]] = []
        while self.pos < len(self.tokens):
            tok, is_cmd = self.peek()
            if (("\\" + tok) if is_cmd else tok) in stop:
                break
            if tok in BLANKS and not is_cmd:
                self.pos += 1
                continue
            if is_cmd and tok == "displaystyle":  # the rest of the group, in display style
                self.pos += 1
                rest = self.row(replace(st, display=True), stop)
                items.append((ORD, f'<mstyle displaystyle="true">{rest}</mstyle>'))
                break
            atom = self.atom(st)
            if atom is not None:
                items.append(self.scripts(atom, st))
        self.depth -= 1
        return _join(items, st.level, first) if items else EMPTY

    def scripts(self, atom: Atom, st: _Style) -> tuple[str, str]:
        kind, base, under_over = atom
        sup = sub = None
        script = replace(st, level=st.level + 1, display=False)
        while True:
            self.skip_space()
            if self.at("limits", True) or self.at("nolimits", True):
                self.next()
            elif self.at("^") and sup is None:
                self.next()
                sup = self.argument(script)
            elif self.at("_") and sub is None:
                self.next()
                sub = self.argument(script)
            else:
                break
        if sup is None and sub is None:
            return kind, base
        kind = ORD if kind == SPACE else kind
        return kind, _scripted(base, sub, sup, under_over)

    def single(self, st: _Style) -> str:
        atom = self.atom(st, merge=False)  # x^12 raises the 1 alone, as LaTeX does
        if atom is None:
            raise MathError("Missing argument")
        return atom[1]

    def text_group(self, st: _Style, mono: bool = False) -> str:
        """`\\text{...}`: the characters as written, spaces included."""
        self.skip_space()
        if not self.at("{"):
            return self.argument(replace(st, kind="tt" if mono else "rm"))
        self.next()
        out, depth = [], 1
        while True:
            tok, is_cmd = self.next()
            if tok is None:
                raise MathError("Missing }")
            if not is_cmd and tok in "{}":
                depth += 1 if tok == "{" else -1
                if depth == 0:
                    break
                continue
            if is_cmd:  # \% \$ \_ \{ and "\ " stand for themselves; other commands for nothing
                tok = tok if len(tok) == 1 and not tok.isalpha() else ""
            out.append(" " if tok in BLANKS else tok)
        text = "".join(out)
        if mono:
            text = "".join(ALPHABETS["tt"].get(c, c) for c in text)
        return "<mtext>" + _esc(text.replace(" ", "\u00a0")) + "</mtext>"

    def atom(self, st: _Style, merge: bool = True) -> Atom | None:
        tok, is_cmd = self.next()
        if tok is None:
            raise MathError("Unexpected end")
        if is_cmd:
            return self.command(tok, st)
        return self.character(tok, st, merge)

    def character(self, ch: str, st: _Style, merge: bool) -> Atom:
        if ch == "{":
            body = self.row(st, stop=("}",))
            if not self.at("}"):
                raise MathError("Missing }")
            self.next()
            return ORD, body, False
        if ch in "}&^_":
            raise MathError("Unexpected " + ch)
        if ch.isdigit():
            return ORD, self._number(ch, st, merge), False
        if ch.isalpha():
            return ORD, self.letter(ch, st), False
        return self._sign(ch, st)

    def _number(self, ch: str, st: _Style, merge: bool) -> str:
        """A number: its digits and decimal point, read on (unless *merge* is off)."""
        digits = ch
        while merge:
            nxt, is_cmd = self.peek()
            follows = self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else None
            if nxt is not None and not is_cmd and nxt.isdigit():
                digits += nxt
            elif nxt == "." and not is_cmd and follows and follows[0].isdigit():
                digits += "."
            else:
                break
            self.pos += 1
        mapped = "".join(ALPHABETS.get(st.kind, {}).get(c, c) for c in digits)
        return f"<mn>{_esc(mapped)}</mn>"

    def _sign(self, ch: str, st: _Style) -> Atom:
        """Operators, relations, punctuation and brackets typed as themselves."""
        if ch in _TYPED_SIGNS:
            kind, char = _TYPED_SIGNS[ch]
            return kind, _mo(char), False
        if ch == "~":  # a space that doesn't break, in LaTeX
            return SPACE, f'<mspace width="{_THICK}"/>', False
        for chars, kind in (
            (OPENERS, OPEN),
            (CLOSERS, CLOSE),
            (_RELATION_CHARS, REL),
            (_BINARY_CHARS, BIN),
        ):
            if ch in chars:
                return kind, _mo(ch), False
        if ch in _BIG_CHARS:
            return self.command(_BIG_CHARS[ch], st)
        return ORD, _mo(ch), False

    def letter(self, ch: str, st: _Style) -> str:
        mapped = ALPHABETS.get(st.kind, {}).get(ch)
        if mapped:
            return f"<mi>{mapped}</mi>"
        if st.kind == "it":
            return f"<mi>{_esc(ch)}</mi>"  # one letter in an mi is in italics
        return f'<mi mathvariant="normal">{_esc(ch)}</mi>'

    def command(self, name: str, st: _Style) -> Atom | None:
        for step in (self._symbol, self._structure, self._other):
            found = step(name, st)
            if found is not _UNKNOWN:
                return found
        raise MathError(f"Unknown command \\{name}")

    def _symbol(self, name: str, st: _Style):
        """Letters, operators, relations, big operators, functions and spaces from the tables."""
        if name in GREEK:
            return self._greek(name, st)
        if name in BINARY:
            return BIN, _mo(BINARY[name]), False
        if name in RELATION:
            return REL, _mo(RELATION[name]), False
        if name in ORDINARY:
            return self._ordinary(ORDINARY[name])
        if name in BIG:
            integral = name in INTEGRALS  # an integral keeps its limits beside it
            movable = "false" if integral else "true"
            extra = f' largeop="true" movablelimits="{movable}"'
            return OP, _mo(BIG[name], extra=extra), not integral
        if name in FUNCTIONS:
            if name in LIMITS_ABOVE:  # lim with its limits under it in display style
                return OP, _mo(name, extra=' movablelimits="true"'), True
            return OP, f"<mi>{name}</mi>", False
        if name in SPACES:
            width = SPACES[name]
            return (SPACE, f'<mspace width="{width}em"/>', False) if width > 0 else None
        return _UNKNOWN

    def _greek(self, name: str, st: _Style) -> Atom:
        char = GREEK[name]
        if st.kind == "bf":
            return ORD, f"<mi>{ALPHABETS['bf'].get(char, char)}</mi>", False
        if name[0].isupper() or st.kind != "it":
            return ORD, f'<mi mathvariant="normal">{char}</mi>', False
        return ORD, f"<mi>{char}</mi>", False

    def _ordinary(self, char: str) -> Atom:
        if char in OPENERS:
            return OPEN, _mo(char), False
        if char in CLOSERS:
            return CLOSE, _mo(char), False
        if char in "|‖":
            return ORD, _mo(char), False
        return ORD, f'<mi mathvariant="normal">{_esc(char)}</mi>', False

    def _structure(self, name: str, st: _Style):
        """Fractions, roots, fonts, text, accents and braces: commands that take arguments."""
        if name == "\\":
            raise MathError("Line breaks only work in matrices and aligned equations")
        for step in (self._fraction_or_root, self._font, self._accent):
            atom = step(name, st)
            if atom is not _UNKNOWN:
                return atom
        return _UNKNOWN

    def _fraction_or_root(self, name: str, st: _Style):
        if name in ("frac", "dfrac", "tfrac", "cfrac"):
            return ORD, self.fraction(name, st), False
        if name == "binom":
            inner = replace(st, display=False, level=st.level + 1)
            top, bottom = self.argument(inner), self.argument(inner)
            frac = f'<mfrac linethickness="0">{top}{bottom}</mfrac>'
            return ORD, f"<mrow>{_fence('(')}{frac}{_fence(')')}</mrow>", False
        if name == "sqrt":
            index = self.optional(replace(st, display=False, level=st.level + 2))
            body = self.argument(st)
            if index is not None:
                return ORD, f"<mroot>{body}{index}</mroot>", False
            return ORD, f"<msqrt>{body}</msqrt>", False
        return _UNKNOWN

    def _font(self, name: str, st: _Style):
        """Upright, bold, italic, blackboard, script, fraktur, typewriter and text."""
        if name in ("mathrm", "textrm", "operatorname", "mathop"):
            body = self.argument(replace(st, kind="rm"))
            return (OP if name in ("operatorname", "mathop") else ORD), body, False
        if name in _FONT_KINDS:
            return ORD, self.argument(replace(st, kind=_FONT_KINDS[name])), False
        if name in ("mathtt", "texttt"):
            return ORD, self.text_group(st, mono=True), False
        if name in ("text", "mbox", "hbox"):
            return ORD, self.text_group(st), False
        return _UNKNOWN

    def _accent(self, name: str, st: _Style):
        """Accents, underlines and braces over or under their argument."""
        if name in ACCENTS:
            char, wide = ACCENTS[name]
            body = self.argument(st)
            return ORD, f'<mover accent="true">{body}{_mo(char, wide)}</mover>', False
        if name == "underline":
            body = self.argument(st)
            return ORD, f'<munder accentunder="true">{body}{_mo("_", True)}</munder>', False
        if name in ("overbrace", "underbrace"):
            body = self.argument(st)
            if name == "overbrace":
                return ORD, f"<mover>{body}{_mo('⏞', True)}</mover>", True
            return ORD, f"<munder>{body}{_mo('⏟', True)}</munder>", True
        return _UNKNOWN

    def _other(self, name: str, st: _Style):
        """Delimiters, environments and the commands that change nothing."""
        if name == "left":
            return INNER, self.left_right(st), False
        if name.rstrip("lr") in BIG_SIZES:
            char = self.delimiter()
            if not char:
                return None
            if name.endswith("l") or (name[-1] != "r" and char in OPENERS):
                kind = OPEN
            elif name.endswith("r") or char in CLOSERS:
                kind = CLOSE
            else:
                kind = ORD
            return kind, _fence(char, BIG_SIZES[name.rstrip("lr")]), False
        if name == "begin":
            return self.environment(st)
        if name in ("limits", "nolimits", "relax", "ensuremath"):
            return None
        if name in ("lt", "gt"):
            return REL, _mo("<" if name == "lt" else ">"), False
        return _UNKNOWN

    def fraction(self, name: str, st: _Style) -> str:
        # In display style the parts keep the full size; inside text they shrink.
        display = name == "dfrac" or (name != "tfrac" and st.display)
        inner = replace(st, display=False, level=st.level if display else st.level + 1)
        frac = f"<mfrac>{self.argument(inner)}{self.argument(inner)}</mfrac>"
        if display != st.display:
            return f'<mstyle displaystyle="{str(display).lower()}">{frac}</mstyle>'
        return frac

    def delimiter(self) -> str:
        self.skip_space()
        tok, is_cmd = self.next()
        if tok is None:
            raise MathError("Missing delimiter")
        if is_cmd:
            tok = ORDINARY.get(tok, tok)
        tok = {"<": "⟨", ">": "⟩"}.get(tok, tok)
        return tok if tok in DELIMS else ""

    def left_right(self, st: _Style) -> str:
        left = self.delimiter()
        body = self.row(st, stop=("\\right",))
        if not self.at("right", True):
            raise MathError("\\left without \\right")
        self.next()
        right = self.delimiter()
        return f"<mrow>{_fence(left)}{body}{_fence(right)}</mrow>"

    def environment(self, st: _Style) -> Atom:
        name = self.raw_group()
        if name not in MATRICES:
            raise MathError(f"Unknown environment {name}")
        left, right = MATRICES[name]
        aligns = self._column_aligns(name)
        display = st.display and name in DISPLAYED
        rows = self._environment_rows(name, replace(st, display=display))
        if len(rows) > 1 and rows[-1] == [EMPTY]:
            rows.pop()  # a trailing \\
        lines = [_table_row(name, aligns, cells) for cells in rows]
        table = f'<mtable displaystyle="{str(display).lower()}">' + "".join(lines) + "</mtable>"
        if left or right:
            return INNER, f"<mrow>{_fence(left)}{table}{_fence(right)}</mrow>", False
        return ORD, table, False

    def _column_aligns(self, name: str) -> list[str]:
        """How the environment's columns are aligned: an array's from its spec, if it has one."""
        aligns = ["c"]
        if name == "array":
            self.skip_space()
            if self.at("{"):
                aligns = [c for c in self.raw_group() if c in "lcr"] or ["c"]
        elif name == "cases":
            aligns = ["l"]
        elif name in PAIRED:
            aligns = ["r", "l"]
        return aligns

    def _environment_rows(self, name: str, cell_style: _Style) -> list[list[str]]:
        """The cells of each row, up to and including the end of the environment."""
        rows: list[list[str]] = [[]]
        while True:
            column = len(rows[-1])
            # The right-hand half of an aligned pair starts after its left half: &= is spaced.
            first = ORD if name in PAIRED and column % 2 else None
            rows[-1].append(self.row(cell_style, stop=("&", "\\\\", "\\end"), first=first))
            tok, is_cmd = self.peek()
            if tok == "&" and not is_cmd:
                self.next()
            elif tok == "\\" and is_cmd:
                self.next()
                rows.append([])
            elif tok == "end" and is_cmd:
                self.next()
                if self.raw_group() != name:
                    raise MathError("Mismatched \\end")
                return rows
            else:
                raise MathError("Missing \\end{" + name + "}")


def _table_row(name: str, aligns: list[str], cells: list[str]) -> str:
    """One row of an environment's table, each cell aligned as its column is."""
    tds = []
    for c, cell in enumerate(cells):
        last = len(aligns) - 1  # an array's columns past its spec take the last one
        align = aligns[min(c, last)] if name == "array" else aligns[c % len(aligns)]
        style = {"l": "text-align:left", "r": "text-align:right", "c": ""}[align]
        if name in PAIRED:  # the two halves of a pair meet at the = sign
            style += ";padding-right:0" if align == "r" else ";padding-left:0"
        attr = f' style="{style.lstrip(";")}"' if style else ""
        tds.append(f"<mtd{attr}>{cell}</mtd>")
    return "<mtr>" + "".join(tds) + "</mtr>"


def _scripted(base: str, sub: str | None, sup: str | None, under_over: bool) -> str:
    """*base* with its subscript, superscript or both: beside it, or under and over it."""
    if under_over:  # in display style; operators with movable limits move them aside inline
        if sub is not None and sup is not None:
            return f"<munderover>{base}{sub}{sup}</munderover>"
        if sub is not None:
            return f"<munder>{base}{sub}</munder>"
        return f"<mover>{base}{sup}</mover>"
    if sub is not None and sup is not None:
        return f"<msubsup>{base}{sub}{sup}</msubsup>"
    if sub is not None:
        return f"<msub>{base}{sub}</msub>"
    return f"<msup>{base}{sup}</msup>"


def explain(latex: str, display: bool = False) -> tuple[str | None, str]:
    """*latex* as a MathML `<math>` element, or None and what was not understood (as the
    desktop's formula preview says it; "" when there is no formula at all)."""
    source = latex.strip()
    if not source:
        return None, ""
    if len(source) > MAX_LATEX:
        return None, "Too long"
    try:
        body = _Parser(source).parse(_Style(display=display))
    except MathError as exc:
        return None, str(exc)
    except (RecursionError, IndexError):
        return None, "Too deeply nested"
    block = ' display="block"' if display else ""
    # Formulas read left to right even on a right-to-left page.
    return (
        f'<math{block} dir="ltr"><semantics>{body}'
        f'<annotation encoding="application/x-tex">{_esc(source)}</annotation></semantics></math>'
    ), ""


def to_mathml(latex: str, display: bool = False) -> str | None:
    """*latex* as a MathML `<math>` element (a block of its own for a *display* formula), or
    None when it is not LaTeX this module reads."""
    return explain(latex, display)[0]


__all__ = ["MathError", "explain", "to_mathml"]
