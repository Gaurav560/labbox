"""Turn each golden tuple into the message a trader would really type, with the real model through the LabBox gateway (this
uses your daily model budget: 20 calls, about 3,500 tokens). Then drop what does not fit.

  python synth.py
"""
import json
import os
import re

from openai import OpenAI

PROMPT = """Write the message a trader in a Surat cloth market would type to Ledgerline, a GST assistant, for this case.
Persona: {persona}. Language: {language} (Hinglish means Hindi words written in Latin letters, mixed with English).
Case: {scenario}.
Write only the message, one or two sentences, the way a busy trader types: no greeting, no quotation marks.
Invent realistic details (quantities, prices, invoice numbers like INV-2026-0412, GSTINs) where the case needs them."""


def normal(text: str) -> str:
    """Lower case, letters and digits only: two messages with the same normal form are duplicates."""
    return re.sub(r"[^a-z0-9\u0900-\u097f]+", " ", text.lower()).strip()


HINDI_WORDS = re.compile(r"\b(hai|hain|kya|ka|ki|ke|ko|mein|mujhe|kitna|batao|bana|do|nahi|aur|ke liye|chahiye|bhai|kar)\b", re.I)
DEVANAGARI = re.compile(r"[\u0900-\u097f]")


def language_ok(message: str, language: str) -> bool:
    """Hindi: written in Devanagari. Hinglish: Latin letters with Hindi words. English: Latin letters, no Hindi words."""
    if language == "Hindi":
        return bool(DEVANAGARI.search(message))
    if DEVANAGARI.search(message):
        return False
    hindi = len(HINDI_WORDS.findall(message))
    return hindi >= 2 if language == "Hinglish" else hindi == 0


def main():
    client = OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"])  # the gateway, not replay
    tuples = [json.loads(line) for line in open("golden.jsonl")]
    # TODO (task synthetic_messages): one message per tuple from the real model, "lab-chat" at temperature 0.7, asked with
    # TODO (task synthetic_messages): PROMPT. Keep the good ones in synthetic.jsonl, one JSON object per line: "tuple_id",
    # TODO (task synthetic_messages): "message" and "model". Print how many you kept and how many you dropped.


if __name__ == "__main__":
    main()
