"""Jarvis points at what he talks about (owner, 29 November: "when Jarvis talks, a laser should point out which topic
or line he is discussing ... a disappearing laser like Excalidraw's").

He writes a mark in place of the words for the thing, and the mark is spoken as those words (the model used marks as
nouns, "Look at [[line 2]] and change it", so a silent mark lost words): [[line 12]] is said "line 12", [[line 12-14]]
"lines 12 to 14", [[check]] "the Check button", [[terminal]] "the terminal" (and so on for task, hint, editor,
lesson, output, tutor), [[lesson: a few exact words]] the words themselves. MarkReader turns each mark into its words
plus an invisible placeholder (so sentence splitting is unchanged), and take() hands each sentence's marks to the page
with that sentence ("reply_text" with "points"), which draws the laser when the sentence is spoken. The voice and the
transcript get only the words. At most MAX_POINTS a reply; a mark beyond that, or one that is not understood, is said
as its words (or dropped), never as brackets.
"""
import re

MAX_POINTS = 3
UI = {"check", "terminal", "task", "hint", "editor", "lesson", "output", "tutor", "title"}
_BASE = 0xE000  # private-use characters: one placeholder per mark in a reply
_LINE = re.compile(r"^line\s+(\d{1,5})(?:\s*(?:-|to)\s*(\d{1,5}))?$")
_LESSON = re.compile(r"^lesson\s*:\s*(.+)$", re.S)

INSTRUCTIONS = """Your laser: a real, visible red laser on their screen points at whatever you name, as you say it, on
every LabBox page (the lesson, the course page, the dashboard, anywhere). When you say a line of their open file ("line
15", "lines 4 to 6", and the file's name if it is another file), quote words of the lesson or the page word for word in
quotation marks, or name a button, link, tab or heading by the exact words on it in quotation marks ("Continue: Chapter
1", "Practice in Action mode", "Start talking"), the laser shows it to them. Check, the terminal, the hint and the Output
tab work by name too. So name things exactly, and do not describe where things are on the screen: the laser does
that. Write line numbers as digits ("line 6", not "line six"). Never call it verbal or imaginary, and never say you
cannot point: you can."""
# Page parts are said by their name alone, so "press [[check]]" and "the [[check]] button" both read right.
SAY = {"check": "Check", "terminal": "terminal", "task": "task", "hint": "hint", "editor": "editor", "lesson": "lesson",
       "output": "Output", "tutor": "tutor", "title": "title"}


def spoken(target: dict) -> str:
    """The words a mark is said as."""
    if target["kind"] == "line":
        return f"line {target['from']}" if target["from"] == target["to"] else f"lines {target['from']} to {target['to']}"
    if target["kind"] == "lesson":
        return target["text"]
    return target.get("say") or SAY.get(target["name"], target["name"])


_LINE_ANY = re.compile(r"\blines?\s+(\d{1,5})(?:\s*(?:-|to|and)\s*(\d{1,5}))?\b")


def parse(body: str) -> dict | None:
    """A mark's target; lenient, because the model does not always write the exact form ("point at line 3", "the check
    button"). None when it is not a target at all (then its words are simply said)."""
    b = " ".join(body.split()).strip()
    low = b.lower()
    m = _LINE.match(low) or (_LINE_ANY.search(low) if len(low.split()) <= 6 else None)
    if m:
        a = int(m.group(1))
        z = int(m.group(2) or a)
        return {"kind": "line", "from": min(a, z), "to": min(max(a, z), min(a, z) + 30)}
    m = _LESSON.match(b)
    if m and m.group(1).strip():
        return {"kind": "lesson", "text": m.group(1).strip().strip("\"'")[:120]}
    if low in UI:
        return {"kind": "ui", "name": low}
    words = [w for w in re.findall(r"[a-z]+", low) if w not in ("the", "a", "button", "tab", "panel", "box", "point", "at", "to")]
    if len(words) == 1 and words[0] in UI:  # said as he wrote it, the part's name as on the page ("Check button")
        name = words[0]
        return {"kind": "ui", "name": name, "say": re.sub(rf"\b{name}\b", SAY.get(name, name), b, count=1, flags=re.I)}
    return None


class MarkReader:
    """Takes [[marks]] out of a stream of text deltas (a mark may arrive split across deltas)."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.buf = ""
        self.targets: list[dict] = []

    def feed(self, delta: str) -> str:
        self.buf += delta
        out = ""
        while True:
            i = self.buf.find("[[")
            if i < 0:
                keep = 1 if self.buf.endswith("[") else 0  # perhaps the start of a mark
                out += self.buf[: len(self.buf) - keep]
                self.buf = self.buf[len(self.buf) - keep:]
                return out
            out += self.buf[:i]
            rest = self.buf[i:]
            j = rest.find("]]")
            if j < 0:
                if len(rest) > 200:  # no mark after all: drop the brackets, keep the words
                    out += rest[2:]
                    self.buf = ""
                else:
                    self.buf = rest
                return out
            target = parse(rest[2:j])
            if target:  # said as its words; pointed at too, while allowed and under the limit
                if self.enabled and len(self.targets) < MAX_POINTS:
                    out += chr(_BASE + len(self.targets))
                    self.targets.append(target)
                out += spoken(target)
            else:  # not a target: its words are said, never lost ("Look at the [[note on the screen]] ...")
                out += re.sub(r"^\s*(lesson|point|see)\s*:\s*", "", " ".join(rest[2:j].split()), flags=re.I)
            self.buf = rest[j + 2:]

    def flush(self) -> str:
        rest, self.buf = self.buf, ""
        return rest.replace("[[", "").replace("]]", "").lstrip("[")


def take(piece: str, targets: list[dict]) -> tuple[str, list[dict]]:
    """A sentence without its placeholders, and the marks they stood for."""
    points = [{k: v for k, v in targets[ord(ch) - _BASE].items() if k != "say"}
              for ch in piece if _BASE <= ord(ch) < _BASE + len(targets)]
    clean = "".join(ch for ch in piece if not _BASE <= ord(ch) < _BASE + 64)
    clean = re.sub(r"\s{2,}", " ", re.sub(r"\s+([,.!?;:])", r"\1", clean)).strip()
    clean = re.sub(r"\b(the|a|button|tab)\s+\1\b", r"\1", clean, flags=re.I)  # "the the Check button button"
    return clean, points


_AUTO_LINE = re.compile(r"\blines?\s+(?:number\s+)?(\d{1,4})(?:\s*(?:-|to|and|through)\s*(\d{1,4}))?\b", re.I)
_FILE = re.compile(r"\b([\w.-]+\.(?:py|js|mjs|ts|tsx|jsx|java|go|rs|json|html|css|sql|md|txt|ya?ml|toml|sh|kt))\b")
_QUOTE = re.compile(r"[“\"]([^”\"]{6,200})[”\"]")
_AUTO_UI = [(re.compile(r"\bcheck button\b|\bpress check\b|\bthe check\b|\bclick check\b", re.I), "check"),
            (re.compile(r"\b(?:the|your|in the) terminal\b", re.I), "terminal"),
            (re.compile(r"\b(?:the|a) hint\b|\bhint button\b", re.I), "hint"),
            (re.compile(r"\boutput tab\b|\bthe output\b", re.I), "output"),
            (re.compile(r"\bthe (?:step |lesson |page )?(?:title|heading)\b", re.I), "title")]


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", text.lower()).split())


_ONES = {w: i for i, w in enumerate("one two three four five six seven eight nine".split(), 1)}
_TEENS = {w: i for i, w in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 10)}
_TENS = {w: i * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_WORD_NUM = (r"(?:(?:" + "|".join(_TENS) + r")(?:[\s-](?:" + "|".join(_ONES) + r"))?|" + "|".join(_TEENS) + "|"
             + "|".join(_ONES) + ")")
_LINE_WORDS = re.compile(rf"\b(lines?\s+)({_WORD_NUM})\b(?:(\s*(?:-|to|and)\s*)({_WORD_NUM})\b)?", re.I)


def _number(words: str) -> int:
    parts = re.split(r"[\s-]+", words.lower())
    return sum(_TENS.get(p, 0) + _TEENS.get(p, 0) + _ONES.get(p, 0) for p in parts)


def digits(sentence: str) -> str:
    """ "line six" -> "line 6", "lines four to six" -> "lines 4 to 6" (owner's test, 30 November: he said "Line six"
    and the laser, which reads digits, never moved)."""
    return _LINE_WORDS.sub(lambda m: m.group(1) + str(_number(m.group(2)))
                           + ((m.group(3) + str(_number(m.group(4)))) if m.group(4) else ""), sentence)


def auto(sentence: str, titles: list[str] | None = None) -> list[dict]:
    """Targets found in what he says, marks or not (owner, 29 November: "laser game needs to be super strong"; he never
    wrote a mark and said he could not point): "line 15 in main.py", a quoted sentence of the lesson, "press Check",
    "the terminal", "the hint", "the Output tab". The page draws only what it finds."""
    out: list[dict] = []
    sentence = digits(sentence)
    file = _FILE.search(sentence)
    for m in _AUTO_LINE.finditer(sentence):
        a = int(m.group(1))
        z = int(m.group(2) or a)
        t = {"kind": "line", "from": min(a, z), "to": min(max(a, z), min(a, z) + 30)}
        if file:
            t["file"] = file.group(1)
        out.append(t)
    for m in _QUOTE.finditer(sentence):
        if len(m.group(1).split()) >= 2:
            out.append({"kind": "lesson", "text": m.group(1).strip()[:120]})
    said = _plain(sentence)
    for title in titles or []:  # he names the step or chapter he is on, quotes or not: point at it in the lesson
        if title and len(_plain(title).split()) >= 2 and _plain(title) in said and not any(
                t.get("kind") == "lesson" and _plain(t["text"]) == _plain(title) for t in out):
            out.append({"kind": "lesson", "text": title[:120]})
    for pattern, name in _AUTO_UI:
        if pattern.search(sentence):
            out.append({"kind": "ui", "name": name})
    return out


def strip_all(text: str) -> str:
    """Any text with its marks said as words, without placeholders (what was said, for the records)."""
    r = MarkReader(enabled=False)
    return take(r.feed(text) + r.flush(), [])[0]
