"""Cuts a stream of text deltas into speakable pieces (specs/jarvis.md, Part 3.4): whole sentences where possible,
never in the middle of a word, so Fish Audio can start speaking the first sentence while the rest is still written."""
import re

# A sentence ends at . ! ? followed by a space; "e.g." and "Dr." do not end one, and "3.5" has no space after the dot.
_END = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\bvs)(?<!\bMr)(?<!\bDr)([.!?]+[\"')\]]?)\s")
MIN_CHARS = 20  # a piece this short waits for the next sentence ("Certainly." alone is fine at the end)
MAX_CHARS = 220  # a very long sentence is cut at its last comma or space before this


class SentenceChunker:
    def __init__(self) -> None:
        self.buf = ""

    def feed(self, delta: str) -> list[str]:
        """Adds text; gives back the pieces that are ready to speak."""
        self.buf += delta
        out = []
        while True:
            m = None
            for cand in _END.finditer(self.buf):
                if cand.end() >= MIN_CHARS:
                    m = cand
                    break
            if m:
                out.append(self.buf[: m.end()].strip())
                self.buf = self.buf[m.end():]
                continue
            if len(self.buf) > MAX_CHARS:
                cut = max(self.buf.rfind(", ", 0, MAX_CHARS), self.buf.rfind("; ", 0, MAX_CHARS))
                cut = cut + 1 if cut > MIN_CHARS else self.buf.rfind(" ", 0, MAX_CHARS)
                if cut <= 0:
                    cut = MAX_CHARS
                out.append(self.buf[:cut].strip())
                self.buf = self.buf[cut:]
                continue
            return [p for p in out if p]

    def flush(self) -> list[str]:
        """The rest, at the end of the reply."""
        rest, self.buf = self.buf.strip(), ""
        return [rest] if rest else []
