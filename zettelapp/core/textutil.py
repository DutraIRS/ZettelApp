"""Text processing: normalisation, tokens, wiki links and inline flashcards."""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_right
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from itertools import accumulate

_STOPWORDS_EN = """
a about above after again against all am an and any are as at be because been
before being below between both but by can could did do does doing down during
each few for from further had has have having he her here hers herself him
himself his how i if in into is it its itself just me more most my myself no nor
not now of off on once only or other our ours ourselves out over own same she
should so some such than that the their theirs them themselves then there these
they this those through to too under until up very was we were what when where
which while who whom why will with would you your yours yourself yourselves also
may might must shall via per etc vs
"""
_STOPWORDS_PT = """
de da do das dos a o as os um uma uns umas e em no na nos nas por para com sem
que se ao aos pela pelo pelas pelos como mais mas ou ja nao sim ser estar foi sao
era isso isto esse essa este esta ele ela eles elas eu tu voce voces nos me te
lhe seu sua seus suas meu minha muito pouco entre sobre ate quando onde qual
quais tambem tem ter
"""
_STOPWORDS_ES = """
el la los las un una unos unas y en del al por para con sin que se lo le les
como mas pero o ya no si es son fue ser estar esto eso este esta ese esa su sus
mi mis muy entre sobre hasta cuando donde cual tambien hay
"""
STOPWORDS = frozenset((_STOPWORDS_EN + _STOPWORDS_PT + _STOPWORDS_ES).split())

WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


class _Unaccented(dict):
    """A str.translate table that drops combining marks, filled in as characters turn up."""

    def __missing__(self, code: int) -> int | None:
        self[code] = kept = None if unicodedata.combining(chr(code)) else code
        return kept


_UNACCENTED = _Unaccented()


def fold(text: str) -> str:
    """Case-fold and strip accents so "Informação" matches "informacao"."""
    text = text or ""
    if text.isascii():  # no accents to strip: most text, and much the quickest
        return text.casefold()
    return unicodedata.normalize("NFKD", text).translate(_UNACCENTED).casefold()


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", fold(text)).strip()


def tokenize(text: str) -> list[str]:
    return [
        t
        for t in WORD_RE.findall(fold(text))
        if len(t) > 1 and not t.isdigit() and t not in STOPWORDS
    ]


# --- markdown helpers -------------------------------------------------------

# Notes come from imports and other devices too, so a text made to be slow to read must not
# freeze the app. A pattern that starts at an opening mark and looks for its closing one stops
# at the next opening mark: past it, each of a thousand "[" would read the rest of the note.

# A link's or a picture's address, brackets included: up to the ")", or the next "](".
ADDRESS = r"\((?:[^)\]\n]|\](?!\())*+\)"

_MD_NOISE = [
    (re.compile(r"```.*?```", re.S), " "),
    (re.compile(rf"!\[[^\[\]]*\]{ADDRESS}"), " "),
    (re.compile(rf"\[([^\[\]]*)\]{ADDRESS}"), r"\1"),
    # A typed link's type (extends::[[A]]) is markup, as its brackets are: the title stays.
    (re.compile(r"(?<![\w-])[A-Za-z][\w-]{0,30}::[ \t]*(?=\[\[)"), ""),
    (re.compile(r"\[\[([^\[\]|]*)(?:\|([^\[\]]*))?\]\]"), lambda m: m.group(2) or m.group(1)),
    # A table: the line under its header goes, and the bars between its cells.
    (re.compile(r"^[ \t]{0,3}\|[ \t:|-]*$", re.M), ""),
    (
        re.compile(r"^[ \t]{0,3}\|.*\|[ \t]*$", re.M),
        lambda m: re.sub(r"(?<!\\)\|", " ", m[0]).replace("\\|", "|"),
    ),
    (re.compile(r"^(\s{0,3}(?:[-*+]|\d+[.)])\s+)\[[ xX]\]\s*", re.M), r"\1"),
    (re.compile(r"^\s{0,3}(?:#{1,6}|>|[-*+]|\d+[.)])\s+", re.M), ""),
    (re.compile(r"[*`~]+"), ""),
    # _ marks emphasis only at a word's edge; inside a word (supported_by::, snake_case) it stays.
    (re.compile(r"(?<!\w)_+|_+(?!\w)"), ""),
]


def strip_markdown(text: str) -> str:
    text = replace_clozes(text or "", lambda cloze: cloze.text)
    for pattern, repl in _MD_NOISE:
        text = pattern.sub(repl, text)
    return re.sub(r"\s+", " ", text).strip()


def _cut(plain: str, length: int) -> str:
    return plain if len(plain) <= length else plain[: length - 1].rsplit(" ", 1)[0] + "…"


def snippet(body: str, length: int = 140) -> str:
    return _cut(strip_markdown(body), length)


def snippet_around(body: str, words: str, length: int = 140) -> str:
    """Like snippet(), but moved along the text to show the first of the words if it would
    otherwise be cut off."""
    return _around(strip_markdown(body), words, length)


def _around(plain: str, words: str, length: int) -> str:
    found = re.findall(r"\w+", words)
    match = re.search("|".join(map(re.escape, found)), plain, re.IGNORECASE) if found else None
    if match is None or match.end() < length:
        return _cut(plain, length)
    around = max(0, match.start() - length // 3)
    start = plain.rfind(" ", max(0, around - 20), around) + 1 or around  # at a word if possible
    return "…" + _cut(plain[start:], length)


class Snippets:
    """snippet_around() for a list that is loaded again and again: each note's text is
    stripped of its Markdown once, and again only when the text has changed."""

    def __init__(self) -> None:
        # key -> (the text's length and hash, its plain form)
        self._plain: dict[str, tuple[tuple[int, int], str]] = {}

    def around(self, key: str, body: str, words: str = "", length: int = 140) -> str:
        mark = (len(body), hash(body))
        made = self._plain.get(key)
        if made is None or made[0] != mark:
            made = self._plain[key] = (mark, strip_markdown(body))
        return _around(made[1], words, length)


# --- checklists -------------------------------------------------------------

TASK_RE = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(\[([ xX])\])(?=[ \t]|$)")


def find_tasks(text: str) -> list[tuple[int, int, bool]]:
    """Checklist items ("- [ ] item", "- [x] item") outside code blocks, in order, as
    (start, end, checked) where start:end spans the "[ ]" or "[x]" itself."""
    found: list[tuple[int, int, bool]] = []
    in_fence = False
    offset = 0
    for line in (text or "").split("\n"):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
        elif not in_fence:
            m = TASK_RE.match(line)
            if m:
                found.append((offset + m.start(1), offset + m.end(1), m.group(2) != " "))
        offset += len(line) + 1
    return found


def task_edit(text: str, index: int) -> tuple[int, int, str] | None:
    """The edit that ticks or unticks checklist item *index* (see find_tasks): the span of its
    box in *text* and the box to put there; None when there is no such item."""
    tasks = find_tasks(text)
    if not 0 <= index < len(tasks):
        return None
    start, end, checked = tasks[index]
    return start, end, "[ ]" if checked else "[x]"


def toggle_task(text: str, index: int) -> str:
    """*text* with the checklist item number *index* (see find_tasks) ticked or unticked."""
    edit = task_edit(text, index)
    if edit is None:
        return text
    start, end, box = edit
    return text[:start] + box + text[end:]


# --- LaTeX ------------------------------------------------------------------

MATH_RE = re.compile(
    r"\$\$(?P<display>[^$]+?)\$\$"
    r"|(?<![\\$\w])\$(?P<inline>[^\s$](?:[^$\n]*?[^\s$\\])?)\$(?!\d)"
)


# --- wiki links -------------------------------------------------------------

_WIKILINK = (
    r"\[\[(?P<target>[^\[\]|#\n]{1,200})(?:#[^\[\]|\n]*)?(?:\|(?P<alias>[^\[\]\n]{0,200}))?\]\]"
)
WIKILINK_RE = re.compile(r"(?:(?P<type>[A-Za-z][\w-]{0,30})::[ \t]*)?" + _WIKILINK)
# The same links without their types. A search for them goes from "[[" to "[[", where the one
# above tries every word as the start of a type: for reading a whole vault's texts.
UNTYPED_WIKILINK_RE = re.compile(_WIKILINK)


# What [[title]] cannot name: these characters, or more than 200 of any (see WIKILINK_RE).
_UNNAMEABLE_RE = re.compile(r"[\[\]|#\n]")


def link_names(title: str) -> bool:
    """Whether a link can be written as [[title]]."""
    return 0 < len(title) <= 200 and not _UNNAMEABLE_RE.search(title)


def link_alias(title: str) -> str:
    """*title* as the text a link can show ([[target|text]])."""
    return title.translate(str.maketrans("[]\n", "() "))[:200].strip()


def link_target(title: str, note_id: str, label: str = "") -> str:
    """What to write between [[ and ]] to link to a note: its title, or its id and a text to
    show where [[title]] might not lead there. That is a title a link can't name (see
    link_names), or one that other notes have too: *label* then says which of them it is."""
    title = title.strip()
    if not label and link_names(title):
        return title
    alias = link_alias(label or title)
    return f"{note_id}|{alias}" if alias else note_id


def picker_key(text: str) -> str:
    """*text* as the lists of notes to link compare it: "imperativo lat" finds
    "Imperativo (latim)"."""
    return fold(text).replace("(", "").replace(")", "").strip()


@dataclass(frozen=True)
class WikiLink:
    target: str
    alias: str | None
    link_type: str | None
    start: int
    end: int


def slugify_type(name: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", fold(name).replace("-", "_")).strip("_")


def _wikilink_matches(text: str) -> Iterator[re.Match]:
    """WIKILINK_RE.finditer(text), tried only on the lines with a [[ (no link crosses a line).
    Tried at every letter of a long note, the optional link type cost far more than the links."""
    end = 0
    while (at := text.find("[[", end)) >= 0:
        end = text.find("\n", at)
        end = len(text) if end < 0 else end
        yield from WIKILINK_RE.finditer(text, text.rfind("\n", 0, at) + 1, end)


def find_wikilinks(text: str) -> list[WikiLink]:
    links = []
    for m in _wikilink_matches(text or ""):
        link_type = slugify_type(m.group("type")) if m.group("type") else None
        links.append(
            WikiLink(m.group("target").strip(), m.group("alias"), link_type, m.start(), m.end())
        )
    return links


# --- bold and italics -------------------------------------------------------

# Where * and _ mean nothing: a link's address and an <autolink>.
_LINK_ADDRESS_RE = re.compile(rf"\]{ADDRESS}|<[A-Za-z][\w+.-]{{1,31}}:[^\s<>]*>")


def code_spans(line: str) -> list[tuple[int, int]]:
    """Where the `code` in one line is, backticks included: a run of backticks up to the
    next run of the same length, as CommonMark reads them."""
    runs = [(m.start(), m.end()) for m in re.finditer(r"`+", line)]
    spans, i = [], 0
    while i < len(runs):
        start, end = runs[i]
        i += 1
        for j in range(i, len(runs)):
            if runs[j][1] - runs[j][0] == end - start:
                spans.append((start, runs[j][1]))
                i = j + 1
                break
    return spans


@dataclass
class _Markers:
    char: str
    pos: int  # where the markers not paired yet start
    count: int  # how many are not paired yet
    size: int  # how many the run had
    can_open: bool
    can_close: bool


def _punctuation(ch: str) -> bool:
    return unicodedata.category(ch)[0] in "PS"


def _pairs(opener: _Markers, closer: _Markers) -> bool:
    if opener.char != closer.char:
        return False
    # CommonMark's rule of three: in *a**b* the ** neither opens nor closes.
    if (opener.can_close or closer.can_open) and (opener.size + closer.size) % 3 == 0:
        return opener.size % 3 == 0 and closer.size % 3 == 0
    return True


def emphasis_spans(line: str) -> list[tuple[int, int, bool]]:
    """Each *italic* or **bold** stretch of one line of Markdown, as (start, end, bold) with its
    markers included. The markers pair up the way CommonMark (and so the preview) pairs them:
    *a **b** c* nests, ***both*** is both, and snake_case_names or 2 * 3 stay plain. Code,
    formulas, [[links]] and link addresses are left alone."""
    if "*" not in line and "_" not in line:
        return []
    return _paired_spans(_marker_runs(line, _blocked(line)))


def _blocked(line: str) -> bytearray:
    """1 at each character inside code, a formula, a [[link]] or a link address."""
    blocked = bytearray(len(line))
    covered = [*code_spans(line)]
    for pattern in (MATH_RE, WIKILINK_RE, _LINK_ADDRESS_RE):
        covered += [m.span() for m in pattern.finditer(line)]
    for start, end in covered:
        blocked[start:end] = b"\x01" * (end - start)
    return blocked


def _marker_runs(line: str, blocked: bytearray) -> list[_Markers]:
    """Each run of * or _ that can open or close emphasis, in order."""
    runs: list[_Markers] = []
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if blocked[i]:
            i += 1
        elif ch == "\\":  # \* is a plain asterisk
            i += 2
        elif ch in "*_":
            j = i
            while j < n and line[j] == ch and not blocked[j]:
                j += 1
            can_open, can_close = _flanking(line, i, j)
            if can_open or can_close:
                runs.append(_Markers(ch, i, j - i, j - i, can_open, can_close))
            i = j
        else:
            i += 1
    return runs


def _flanking(line: str, i: int, j: int) -> tuple[bool, bool]:
    """Whether the run of markers line[i:j] can open and close emphasis, by what is around it."""
    ch = line[i]
    before = line[i - 1] if i else " "
    after = line[j] if j < len(line) else " "
    left = not after.isspace() and (
        not _punctuation(after) or before.isspace() or _punctuation(before)
    )
    right = not before.isspace() and (
        not _punctuation(before) or after.isspace() or _punctuation(after)
    )
    if ch == "*":
        return left, right
    # _ inside a word is just an underscore
    return left and (not right or _punctuation(before)), right and (not left or _punctuation(after))


def _paired_spans(runs: list[_Markers]) -> list[tuple[int, int, bool]]:
    """Pair the runs' markers, innermost first, into (start, end, bold) spans."""
    spans: list[tuple[int, int, bool]] = []
    openers: list[_Markers] = []
    # For each kind of closer, how many of the first openers it is known not to pair with:
    # without it, every closer of a line of "_a a*" looks through all of them again.
    barren: dict[tuple[str, bool, int], int] = {}
    for run in runs:
        kind = (run.char, run.can_open, run.size % 3)
        while run.can_close and run.count:
            k = len(openers) - 1
            floor = min(barren.get(kind, 0), len(openers))
            while k >= floor and not _pairs(openers[k], run):
                k -= 1
            if k < floor:
                barren[kind] = len(openers)
                break
            opener = openers[k]
            used = 2 if opener.count >= 2 and run.count >= 2 else 1
            opener.count -= used
            spans.append((opener.pos + opener.count, run.pos + used, used == 2))
            run.pos += used
            run.count -= used
            del openers[k + 1 :]  # markers between the pair stay plain text
            if not opener.count:
                del openers[k]
            barren = {closer: min(n, len(openers)) for closer, n in barren.items()}
        if run.can_open and run.count:
            openers.append(run)
    return spans


# --- inline flashcards ------------------------------------------------------

# A picture kept in the vault: ![caption](asset:name).
ASSET_IMAGE_RE = re.compile(r"!\[[^\[\]\n]*\]\(asset:([^)\s]+)\)")


def picture_names(text: str) -> list[str]:
    """The vault pictures *text* shows, each once, in the order they first appear."""
    return list(dict.fromkeys(ASSET_IMAGE_RE.findall(text)))


_CLOZE_OPEN_RE = re.compile(r"\{\{c(\d+)::")


@dataclass(frozen=True)
class Cloze:
    """A deletion, {{c1::text}} or {{c1::text::hint}}, and where it is."""

    number: int
    text: str
    hint: str
    start: int
    end: int


def find_clozes(text: str) -> Iterator[Cloze]:
    """The cloze deletions of *text*, in order. Each ends at the first }} after some text, and
    its hint starts at the first :: with no } after it."""
    at = 0
    while opening := _CLOZE_OPEN_RE.search(text, at):
        start = opening.end()
        end = text.find("}}", start + 1)
        if end < 0:
            return  # nothing after this closes either
        inside = text[start:end]
        cut = inside.find("::", max(1, inside.rfind("}") + 1))
        hidden, hint = (inside, "") if cut < 0 else (inside[:cut], inside[cut + 2 :])
        at = end + 2
        yield Cloze(int(opening.group(1)), hidden, hint, opening.start(), at)


def replace_clozes(text: str, replacement: Callable[[Cloze], str]) -> str:
    """*text* with each cloze deletion replaced by what *replacement* gives for it."""
    out, last = [], 0
    for cloze in find_clozes(text):
        out += [text[last : cloze.start], replacement(cloze)]
        last = cloze.end
    return "".join(out) + text[last:]


_Q_RE = re.compile(r"^\s*(?:Q|Question)\s*:\s*(.*)$", re.I)
_A_RE = re.compile(r"^\s*(?:A|Answer)\s*:\s*(.*)$", re.I)


@dataclass(frozen=True)
class InlineCard:
    front: str
    back: str
    kind: str  # "basic" or "cloze"


def extract_inline_cards(body: str) -> list[InlineCard]:
    """Find `Q:`/`A:` pairs and paragraphs containing {{c1::cloze}} deletions."""
    cards: list[InlineCard] = []
    lines = (body or "").splitlines()
    in_fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            in_fence = not in_fence
            i += 1
            continue
        q = None if in_fence else _Q_RE.match(line)
        if not q:
            i += 1
            continue
        question = [q.group(1)]
        i += 1
        while (
            i < len(lines)
            and lines[i].strip()
            and not _A_RE.match(lines[i])
            and not _Q_RE.match(lines[i])
        ):
            question.append(lines[i])
            i += 1
        a_match = _A_RE.match(lines[i]) if i < len(lines) else None
        if a_match:
            answer = [a_match.group(1)]
            i += 1
            while i < len(lines) and lines[i].strip() and not _Q_RE.match(lines[i]):
                answer.append(lines[i])
                i += 1
            front, back = "\n".join(question).strip(), "\n".join(answer).strip()
            if front and back:
                cards.append(InlineCard(front, back, "basic"))
    return cards + _cloze_cards(body)


def _cloze_cards(body: str) -> list[InlineCard]:
    """A cloze card for each paragraph with {{c1::cloze}} deletions, outside code fences."""
    return [
        InlineCard(paragraph.strip(), "", "cloze")
        for paragraph in re.split(r"\n\s*\n", body or "")
        if cloze_numbers(paragraph) and not paragraph.lstrip().startswith("```")
    ]


def cloze_front(text: str, number: int | None = None, emphasize: bool = False) -> str:
    """Hide cloze deletions ("[...]" or the hint) for quizzing; *emphasize* makes the
    blanks bold so they stand out in a long text or a table."""

    def blanked(cloze: Cloze) -> str:
        if number is not None and cloze.number != number:
            return cloze.text
        blank = f"[{cloze.hint}]" if cloze.hint else "[…]"
        return f"**{blank}**" if emphasize else blank

    return replace_clozes(text, blanked)


def cloze_back(text: str, number: int | None = None) -> str:
    """The text with every deletion filled in; with *number*, that deletion's answers are
    bold, so the answer shows where the blank was."""

    def filled(cloze: Cloze) -> str:
        return f"**{cloze.text}**" if cloze.number == number else cloze.text

    return replace_clozes(text, filled)


def cloze_numbers(text: str) -> list[int]:
    return sorted({cloze.number for cloze in find_clozes(text)})


HASHTAG_RE = re.compile(r"(?<![\w#&/])#([^\W\d_][\w/-]{0,60})", re.UNICODE)
_CODE_RE = re.compile(r"```.*?```|~~~.*?~~~|`[^`\n]*`", re.S)
_WIKI_SPAN_RE = re.compile(r"\[\[[^\[\]\n]*\]\]")
_LINK_TARGET_RE = re.compile(rf"\]{ADDRESS}")


def normalize_tag(tag: str) -> str:
    tag = re.sub(r"\s+", "-", (tag or "").strip().lstrip("#"))
    return re.sub(r"[^\w/-]", "", tag)[:60].lower()


def extract_hashtags(text: str) -> list[str]:
    """Tags written as #tag in the text, ignoring code, link targets and [[#headings]]."""
    text = _CODE_RE.sub(" ", text or "")
    text = _WIKI_SPAN_RE.sub(" ", text)
    text = _LINK_TARGET_RE.sub("]", text)
    tags = {normalize_tag(m).strip("/-") for m in HASHTAG_RE.findall(text)}
    return sorted(t for t in tags if t)


def utf16_offsets(text: str) -> Sequence[int]:
    """Where each character of *text*, and its end, falls when counting UTF-16 units, as Qt
    does (an emoji takes two): offsets[i] is where text[i] starts."""
    if max(text, default="") <= "\uffff":
        return range(len(text) + 1)
    return list(accumulate((2 if c > "\uffff" else 1 for c in text), initial=0))


def index_at_utf16(offsets: Sequence[int], position: int) -> int:
    """The index of the character at UTF-16 *position*, within 0 to the text's length."""
    return max(0, bisect_right(offsets, position) - 1)
