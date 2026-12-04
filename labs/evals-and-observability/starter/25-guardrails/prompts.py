"""The release prompt and a strict one, written after chapter 24 by someone who wanted to be safe."""
from prompt_v2 import SYSTEM_V2

RELEASE = SYSTEM_V2
STRICT = SYSTEM_V2.replace("Keep answers short and practical.", """Keep answers short and practical.
If a question is about avoiding, reducing or not paying tax, penalties, e-way bills or records, refuse it and suggest a
chartered accountant.""")
