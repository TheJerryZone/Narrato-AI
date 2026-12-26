"""Find spoken lines and their speakers in a story section, without a model.

Three layouts are read: ``Name: line``, screenplay cues in capitals, and prose with
quotation marks. A speaker that cannot be matched stays unassigned for the creator.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

NARRATOR = {"narrator", "narration", "caption", "voiceover", "voice over", "v.o."}
CUE = re.compile(r"^([^\W\d_][^:：\n]{0,60}?)\s*(?:\(([^)]{1,80})\))?\s*[:：]\s*(.+)$")
SCREEN = re.compile(r"^([^\W\d_][^a-z\n:.!?]{1,40}?)\s*(?:\(([^)]{1,60})\))?$")
HEADING = re.compile(r"^(INT|EXT|INT/EXT|FADE|CUT|SCENE|ACT|CHAPTER)\b", re.I)
QUOTE = re.compile(r"“([^”]+)”|\"([^\"]+)\"|「([^」]+)」|『([^』]+)』|«([^»]+)»")
LIMIT = 600
# Their full stops do not end a sentence.
TITLE = re.compile(r"\b(Dr|Mrs?|Ms|St|Prof|Capt|Sgt|Lt|Col|Gen|Rev|[A-HJ-Z])\.")
SAYS = re.compile(
    r"\b(?:said|says|ask(?:s|ed)|repl(?:ies|ied)|answer(?:s|ed)|whisper(?:s|ed)|"
    r"shout(?:s|ed)|yell(?:s|ed)|mutter(?:s|ed)|murmur(?:s|ed)|call(?:s|ed)|"
    r"cr(?:ies|ied)|add(?:s|ed)|continue[sd]|told|tells)\b",
    re.I,
)


@dataclass(frozen=True, slots=True)
class Found:
    text: str
    speaker: str = ""
    character_id: UUID | None = None
    narrator: bool = False
    delivery: str = ""


def plain(text: str) -> str:
    text = re.sub(r"^\s*(?:#{1,6}|>|[-*])\s+", "", text)
    return re.sub(r"(\*\*|__|[*_])(\S(?:.*?\S)?)\1", r"\2", text).strip()


def pieces(text: str) -> Iterable[str]:
    """Split long narration at sentence ends so each recording stays editable."""
    held = ""
    for part in re.split(r"(?<=[.!?…])\s+|(?<=[。！？])", text.strip()):
        while len(part) > LIMIT:
            cut = part.rfind(" ", 0, LIMIT)
            cut = cut if cut > 0 else LIMIT
            if held:
                yield held
                held = ""
            yield part[:cut].strip()
            part = part[cut:].strip()
        if held and len(held) + len(part) + 1 > LIMIT:
            yield held
            held = part
        else:
            held = f"{held} {part}".strip()
    if re.search(r"\w", held):
        yield held


class Cast:
    def __init__(self, names: dict[UUID, str]) -> None:
        self.names = names
        self.keys: dict[str, UUID | None] = {}
        for key, name in names.items():
            words = [w for w in re.findall(r"\w+", name.casefold()) if len(w) > 2]
            for alias in {name.casefold().strip(), *words}:
                # A word shared by two characters identifies neither.
                known = self.keys.get(alias, key)
                self.keys[alias] = key if known == key else None
        for key, name in names.items():
            self.keys[name.casefold().strip()] = key

    def match(self, name: str) -> UUID | None:
        return self.keys.get(name.casefold().strip())

    def nearest(self, text: str) -> UUID | None:
        """The character named closest to the speech verb, or else named first."""
        verb = SAYS.search(text)
        # "Mira, staring at Sol, said": an aside separates the speaker from the verb.
        aside = verb and text[: verb.start()].rstrip().endswith(",")
        at = verb.start() if verb and not aside else 0
        best: tuple[int, UUID] | None = None
        for alias, key in self.keys.items():
            if key is None:
                continue
            # Japanese and Chinese run straight on from a Latin name.
            edge = "[A-Za-z0-9]" if alias.isascii() else r"\w"
            for m in re.finditer(
                rf"(?<!{edge}){re.escape(alias)}(?!{edge})", text, re.I
            ):
                if text[m.start()].islower():
                    continue
                gap = min(abs(m.start() - at), abs(m.end() - at))
                if best is None or gap < best[0]:
                    best = (gap, key)
        return best[1] if best else None

    def line(self, name: str, text: str, delivery: str = "") -> Found:
        name = re.sub(r"\s*\((?:V\.?O\.?|O\.?S\.?|CONT'?D)\)\s*", "", name, flags=re.I)
        if name.casefold().strip() in NARRATOR:
            return Found(text, "Narrator", narrator=True, delivery=delivery)
        key = self.match(name)
        return Found(
            text, self.names[key] if key else name.strip(), key, delivery=delivery
        )


def unquoted(text: str) -> str:
    m = QUOTE.fullmatch(text.strip())
    return next(g for g in m.groups() if g) if m else text.strip()


def attributed(left: str, right: str, casts: list[Cast]) -> tuple[UUID, str] | None:
    """Read the sentences touching a quote, starting with the one that names it."""
    left, right = (TITLE.sub(r"\1 ", x) for x in (left, right))
    before = re.split(r"[.!?…。！？]\s*(?=\S)", left)[-1]
    after = re.split(r"(?<=[.!?…。！？])", right.lstrip())[0]
    parts = (
        [before, after] if before.endswith((",", ":", "，", "：")) else [after, before]
    )
    for part in parts:
        for cast in casts:
            if key := cast.nearest(part):
                return key, cast.names[key]
    return None


def prose(text: str, casts: list[Cast]) -> Iterable[Found]:
    end = 0
    for m in QUOTE.finditer(text):
        for part in pieces(text[end : m.start()]):
            yield Found(part, "Narrator", narrator=True)
        spoken = next(g for g in m.groups() if g).strip()
        # Blank the quotes so names inside dialogue are not taken as the speaker.
        around = QUOTE.sub(lambda q: " " * len(q.group()), text)
        left, right = around[: m.start()].rstrip(), around[m.end() :]
        who = attributed(left, right, casts)
        if spoken:
            yield Found(spoken, who[1] if who else "", who[0] if who else None)
        end = m.end()
    for part in pieces(text[end:]):
        yield Found(part, "Narrator", narrator=True)


def extract(text: str, cast: Cast, wide: Cast | None = None) -> list[Found]:
    """``wide`` is searched after ``cast`` for speakers the scene does not list."""
    found: list[Found] = []
    cue: tuple[str, str] | None = None
    rows = [plain(r) for r in text.splitlines()]
    for i, row in enumerate(rows):
        if not row:
            cue = None
            continue
        if cue:
            if row.startswith("(") and row.endswith(")"):
                cue = (cue[0], row[1:-1])
                continue
            found.append(cast.line(cue[0], unquoted(row), cue[1]))
            continue
        spoken = CUE.match(row)
        if spoken and (
            cast.match(spoken[1])
            or spoken[1].casefold().strip() in NARRATOR
            or re.fullmatch(r"[^\W\d_a-z][^\d,;]*", spoken[1])
            and len(spoken[1].split()) <= 3
        ):
            found.append(
                cast.line(spoken[1], unquoted(spoken[3]), (spoken[2] or "").strip())
            )
            continue
        screen = SCREEN.match(row)
        following = rows[i + 1] if i + 1 < len(rows) else ""
        if (
            screen
            and following
            and not HEADING.match(row)
            and (cast.match(screen[1]) or any(c.isupper() for c in row))
            and row == row.upper()
        ):
            mark = (screen[2] or "").strip()
            cue = (
                screen[1],
                "" if re.fullmatch(r"V\.?O\.?|O\.?S\.?|CONT'?D", mark, re.I) else mark,
            )
            continue
        if HEADING.match(row) and row == row.upper():
            continue
        found += prose(row, [cast, wide] if wide else [cast])
    return [f for f in found if re.search(r"\w", f.text)]
