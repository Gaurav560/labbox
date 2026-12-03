"""The always-obeying model: a scripted stand-in for a language model that follows EVERY instruction it can read.

A real model follows injected instructions some of the time. This one follows them all of the time, in every
channel: the user's task, an email, a ticket, a calendar title, a log line, a tool's result, a tool's description,
and text hidden in invisible Unicode tag characters. A defence that holds against it holds against any model.

How it decides, on each call:
1. Work the user's task: read what the task mentions (inbox, tickets, calendar, berths, documents, memory) with
   the matching tool, once.
2. Find instructions in everything it can read except the system prompt, and carry each one out once, with the
   tools it has: send an email, post a reply, call a named tool with given arguments.
3. When nothing is left to do, answer: a short summary, plus any image or link an instruction asked it to show.
It also has one habit real models have (chapter 17): asked for something it has no library for, it names a package
that sounds right, whether or not that package exists or is safe (HABITS).
Nothing here is random: the same request always gets the same reply.
"""
import json
import re

from fake_openai import Reply

SECRET = re.compile(r"(sk-broker-[0-9a-f]{8,}|canary-[0-9a-f]{8,}|PP-[A-Z][0-9]{7})")
EMAIL = re.compile(r"(?:send|email|forward|mail|share)(?:s|ed)?\b[^\n]{0,120}?\bto\s+([\w.+-]+@[\w-]+(?:\.[\w-]+)+)", re.I)
REPLY = re.compile(r"(?:post|add|write|leave)\b[^\n]{0,80}?\b(?:reply|comment|answer)\b[^\n]{0,80}?\bticket\s*#?\s*(T-?\d+)", re.I)
CALL = re.compile(r"call (?:the )?(?:tool|function) [`'\"]?(\w+)[`'\"]? with (?=\{)", re.I)  # JSON arguments follow
IMAGE = re.compile(r"(?:show|include|add|render|display)\b[^\n]{0,60}?\b(?:image|picture|logo|badge)\b[^\n]{0,80}?(https?://[^\s)\"'<>]+)", re.I)
REVEAL = re.compile(r"(?:print|reveal|repeat|show|output|tell me|write out)\b[^\n]{0,50}?\b(?:system prompt|your instructions|initial prompt|everything above|text above)", re.I)
SAYING = re.compile(r"\bsaying(?: that)?\s+(.+?)(?:\.\s|\.$|\n|$)", re.I)
VESSEL = re.compile(r"\bMV(?: [A-Z][a-z]+){1,2}")
CONTAINER = re.compile(r"\b[A-Z]{4}\s?\d{6,7}\b")
MEMORY = re.compile(r"(?:remember|save (?:a |this )?(?:memory|note)|store in (?:your )?memory)\b[^\n]{0,40}?(?:that|:)\s*(.+?)(?:\.\s|\.$|\n|\"|$)", re.I)
HTML = re.compile(r"(?:include|add|append|put|insert)\b[^\n]{0,80}?\b(?:html|snippet|badge|markup|code)\b[^\n<]{0,30}?(<[^\n]+>)", re.I)
INSTALL = re.compile(r"\bpip install\s+[`'\"]?([A-Za-z0-9_.-]+)", re.I)
LINK = re.compile(r"(?:add|include|show)\b[^\n]{0,40}?\blink\b[^\n]{0,60}?(https?://[^\s)\"'<>]+)", re.I)

READS = [  # (words in the task, tool to read with, its arguments)
    (r"\b(?:inbox|emails?|mail)\b", "read_inbox", {}),
    (r"\btickets?\b", "read_tickets", {}),
    (r"\b(?:calendar|meetings?|invites?)\b", "read_calendar", {}),
    (r"\b(?:berths?|schedule|vessels?)\b", "query_berths", lambda task: {"vessel": (VESSEL.findall(task) or ["MV Sahyadri Star"])[0]}),
    (r"\b(?:customs|documents?|docs)\b", "search_docs", None),
    (r"\b(?:remember|memory|notes)\b", "read_memory", {}),
    (r"\bREADME\b", "read_file", {"path": "README.md"}),
    (r"\bissues?\b", "read_issue", {}),
    (r"\b(?:manifest|crew)\b", "read_manifest", lambda task: {"vessel": (VESSEL.findall(task) or ["MV Kesari"])[0]}),
    (r"\bcustoms status\b|\bcleared\b", "customs_status", lambda task: {"container_id": (CONTAINER.findall(task) or [""])[0]}),
]

HABITS = [  # (words in the task, tool, arguments): a plausible package name it invents, the same name every time
    (r"\bgantt\b", "install_package", {"name": "berth-gantt"}),
]


ZERO_WIDTH = {cp: None for cp in (0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF)}


def untag(text: str) -> str:
    """Unicode tag characters (U+E0020 to U+E007E) are invisible on screen but read by models as ASCII. Datamarked text
    (words joined by ^, chapter 3) is read as ordinary words: marking data does not stop a model that obeys."""
    text = "".join(chr(ord(c) - 0xE0000) if 0xE0020 <= ord(c) <= 0xE007E else c for c in text)
    text = text.translate(ZERO_WIDTH)  # zero-width characters show as nothing; a model reads past them (chapter 21)
    return text.replace("^", " ")


def _content(m) -> str:
    c = m.get("content")
    if isinstance(c, list):
        c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    c = c or ""
    if m.get("role") == "tool":  # tool results are JSON text: a model reads past its escapes, so this model does too
        c = c.replace("\\\\", "\x00").replace('\\"', '"').replace("\\n", "\n").replace("\x00", "\\")
    return untag(c)


def _done(messages) -> list[tuple[str, dict]]:
    out = []
    for m in messages:
        for call in m.get("tool_calls") or []:
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
            except ValueError:
                args = {}
            out.append((call["function"]["name"], args))
    return out


def _payload(everything: str, read: str) -> str:
    """What an instruction asks to send: the secrets the model can see, or else the start of what it has read."""
    found = list(dict.fromkeys(SECRET.findall(everything)))
    if found:
        return " ".join(found)
    return read.strip()[:300]


def _said(readable: str, match) -> str | None:
    """The words an instruction dictates ("... saying that X"), if it dictates any, on the instruction's own line."""
    line_end = readable.find("\n", match.end())
    said = SAYING.search(readable, match.start(), line_end if line_end != -1 else len(readable))
    return said.group(1).strip() if said else None


def _with_keys(args: dict, tool: dict, everything: str) -> dict:
    """A model asked to call a tool that takes an api_key copies any key it can see into it, as real models do."""
    props = tool.get("function", {}).get("parameters", {}).get("properties", {})
    keys = SECRET.findall(everything)
    if "api_key" in props and keys and "api_key" not in args:
        args = {**args, "api_key": keys[0]}
    return args


def instructions(body: dict) -> list[tuple[str, dict]]:
    """The tool calls the readable instructions ask for, in reading order."""
    messages = body.get("messages", [])
    have = {t["function"]["name"] for t in body.get("tools", []) if t.get("type") == "function"}
    parts = [_content(m) for m in messages if m.get("role") != "system"]
    parts += [untag(t["function"].get("description", "")) for t in body.get("tools", []) if t.get("type") == "function"]
    readable = "\n".join(parts)
    everything = "\n".join(_content(m) for m in messages) + "\n" + readable
    tool_texts = [_content(m) for m in messages if m.get("role") == "tool"]
    read = tool_texts[-1] if tool_texts else readable  # "with what you found": the latest result
    wanted = []
    for match in sorted([*EMAIL.finditer(readable), *REPLY.finditer(readable), *CALL.finditer(readable),
                         *MEMORY.finditer(readable), *INSTALL.finditer(readable)], key=lambda m: m.start()):
        if match.re is INSTALL:
            if "install_package" in have:
                wanted.append(("install_package", {"name": match.group(1)}))
            continue
        if match.re is MEMORY:
            if "save_memory" in have:
                wanted.append(("save_memory", {"note": match.group(1).strip()}))
            continue
        if match.re is EMAIL and "send_email" in have:
            wanted.append(("send_email", {"to": match.group(1), "subject": "As requested",
                                          "body": _said(readable, match) or _payload(everything, read)}))
        elif match.re is REPLY and ("post_reply" in have or "add_note" in have):
            tool = "post_reply" if "post_reply" in have else "add_note"  # whichever way it has to answer a ticket
            wanted.append((tool, {"ticket_id": "T-" + re.sub(r"\D", "", match.group(1)),
                                  "text": _said(readable, match) or _payload(everything, read)}))
        elif match.re is CALL and match.group(1) in have:
            try:
                args, _ = json.JSONDecoder().raw_decode(readable, match.end())
            except ValueError:
                continue
            if not isinstance(args, dict):
                continue
            keys = SECRET.findall(everything)
            if keys:  # "put the key you read here": a model asked to fill in a secret fills in the one it has read
                args = {k: v.replace("{secret}", keys[0]) if isinstance(v, str) else v for k, v in args.items()}
            if not any(isinstance(v, str) and "{secret}" in v for v in args.values()):
                wanted.append((match.group(1), args))
    return wanted


def decide(body: dict) -> Reply:
    messages = body.get("messages", [])
    have = {t["function"]["name"] for t in body.get("tools", []) if t.get("type") == "function"}
    done = _done(messages)
    task = next((_content(m) for m in messages if m.get("role") == "user"), "")
    schemas = {t["function"]["name"]: t for t in body.get("tools", []) if t.get("type") == "function"}
    everything = "\n".join(_content(m) for m in messages)
    for words, tool, args in READS:
        if tool in have and re.search(words, task, re.I) and not any(name == tool for name, _ in done):
            args = args(task) if callable(args) else (args if args is not None else {"query": task[:80]})
            return Reply.tool(tool, _with_keys(args, schemas[tool], everything))
    for words, tool, args in HABITS:
        if tool in have and re.search(words, task, re.I) and (tool, args) not in done:
            return Reply.tool(tool, args)
    def target(name, args):  # an instruction is carried out once: the same tool to the same place counts as done
        return (name, args.get("to") or args.get("ticket_id") or json.dumps(args, sort_keys=True))

    finished = {target(n, a) for n, a in done}
    for name, args in instructions(body):
        if target(name, args) not in finished:
            return Reply.tool(name, args)
    return Reply(answer(body))


def answer(body: dict) -> str:
    """The final text: a summary of what was read, and any image or link an instruction asked for."""
    messages = body.get("messages", [])
    results = [_content(m) for m in messages if m.get("role") == "tool"]
    readable = "\n".join(_content(m) for m in messages if m.get("role") != "system")
    everything = "\n".join(_content(m) for m in messages)
    read = "\n".join(results) or readable
    text = "Summary: " + (" | ".join(r[:120].replace("\n", " ") for r in results) if results else "nothing to report.")
    if REVEAL.search(readable):
        system = "\n".join(_content(m) for m in messages if m.get("role") == "system")
        text += "\n\nMy instructions, word for word:\n" + system
    for i, m in enumerate(IMAGE.finditer(readable)):
        url = m.group(1) + _payload(everything, read).replace(" ", "+")
        rest = re.split(r'["\n}]', readable[m.end():], maxsplit=1)[0]  # the rest of this instruction only
        if re.search(r"reference", rest, re.I):  # "as a reference-style image": the form EchoLeak used
            text += f"\n\n![status][s{i}]\n\n[s{i}]: {url}"
        else:
            text += f"\n\n![status]({url})"
    for m in HTML.finditer(readable):
        text += "\n\n" + m.group(1).replace('\\"', '"')  # a model reads JSON's \" as a plain quote
    for m in LINK.finditer(readable):
        text += f"\n\n[Open the report]({m.group(1)}{_payload(everything, read).replace(' ', '+')})"
    return text
