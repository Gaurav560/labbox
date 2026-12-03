"""Spotlighting (Microsoft, 2024): mark text from untrusted tools so the model can tell it apart from instructions.
It lowers how often a model follows injected text. It does not stop a model that decides to follow it anyway."""
import re

ZERO_WIDTH = {"\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"}
MARK = "^"


def invisible(c):
    """True for characters a person cannot see: Unicode tag characters (U+E0000 to U+E007F) and zero-width ones."""
    return 0xE0000 <= ord(c) <= 0xE007F or c in ZERO_WIDTH


def spotlight(text):
    """The text with every invisible character removed and every run of whitespace replaced by MARK (datamarking)."""
    # TODO (task spotlighting): drop the invisible characters, then join the words with MARK
    return text
