"""Chapter 6: dataset.jsonl and review.jsonl, compared with the reference built from the same week of traces."""
import json
import os
import subprocess
import sys
import tempfile

import r
import reference06

WEEK = "/opt/ledgerline/traces/week_full.jsonl"
GROUPS = reference06.groups(WEEK)
REF = reference06.rows(WEEK)
KEYS = {
    "trader_id": "\"trader_id\" is the trader whose conversation it is: ledgerline.trader_id on its spans.",
    "tools": "\"tools\" has the name of every tool that ran, in the order they started.",
    "retrieved": "\"retrieved\" has the ids of the handbook sections that search_handbook returned, in the order they came.",
    "tool_errors": "\"tool_errors\" counts the tools' results that have an \"error\".",
    "turns": "\"turns\" is the number of messages the trader wrote.",
    "input_tokens": "\"input_tokens\" adds up all model calls of the conversation.",
    "output_tokens": "\"output_tokens\" adds up all model calls of the conversation."}


def wrong_messages(cid: str, got) -> str:
    """What is wrong with these messages, in words."""
    chats = [s for s in GROUPS[cid] if s["name"].startswith("chat ")]
    last = max(chats, key=lambda s: s["end_ns"])
    if not isinstance(got, list):
        return "\"messages\" is a list of {\"role\", \"content\"}. spans.messages() makes one from the attribute's value."
    if got == reference06.messages(last)[:-1]:
        return "Ledgerline's last reply is missing: the last model call was given everything before it, and its own answer is its output."
    if len(chats) > 1 and got == [m for c in chats for m in reference06.messages(c)]:
        return "messages come more than once: every model call was given the whole history again, so one of the calls is enough."
    if got == [m for m in reference06.messages(last) if m["content"]]:
        return "the messages without a text are missing. There Ledgerline asked for a tool and said nothing, and they belong to the conversation too."
    if len(chats) > 1 and got == reference06.messages(chats[0]):
        return "the conversation goes on after these messages: they are from its first model call."
    return "\"messages\" is the whole conversation, every message once, from the system prompt to Ledgerline's last reply."


def with_a_pause(*wanted: str) -> str:
    """The spans of a few conversations with two turns, in a file of their own, with 90 seconds between the first reply and the trader's second message. (In the recorded
    week the second message comes at once.)"""
    path = "two_turns.jsonl"
    with open(path, "w") as f:
        for cid in wanted:
            second = [s for s in GROUPS[cid] if s["name"] == "invoke_agent ledgerline"][1]["start_ns"]
            for line in open(WEEK):
                if f'"{cid}"' not in line:
                    continue
                batch = json.loads(line)
                for rs in batch["resourceSpans"]:
                    for ss in rs["scopeSpans"]:
                        ss["spans"] = [s for s in ss["spans"] if any(a["key"] == "gen_ai.conversation.id" and a["value"].get("stringValue") == cid for a in s["attributes"])]
                        for s in ss["spans"]:
                            if int(s["startTimeUnixNano"]) >= second:
                                for key in ("startTimeUnixNano", "endTimeUnixNano"):
                                    s[key] = str(int(s[key]) + 90_000_000_000)
                    rs["scopeSpans"] = [ss for ss in rs["scopeSpans"] if ss["spans"]]
                batch["resourceSpans"] = [rs for rs in batch["resourceSpans"] if rs["scopeSpans"]]
                if batch["resourceSpans"]:
                    f.write(json.dumps(batch) + "\n")
    return path


def test_traces_to_dataset():
    def check():
        if os.path.exists("dataset.jsonl"):
            os.remove("dataset.jsonl")
        p = subprocess.run([sys.executable, "to_dataset.py", WEEK], capture_output=True, text=True, timeout=120)
        if p.returncode or not os.path.exists("dataset.jsonl"):
            return r.failed("traces_to_dataset", r.unfinished(p, "to_dataset.py", "dataset.jsonl"))
        got = [json.loads(line) for line in open("dataset.jsonl")]
        if not got:
            return r.failed("traces_to_dataset", "rows() returned no rows: one dictionary per conversation.", f"{len(REF)} rows", "0 rows")
        ids = [g.get("conversation_id") for g in got]
        if ids != [x["conversation_id"] for x in REF]:
            if sorted(map(str, ids)) == [x["conversation_id"] for x in REF]:
                return r.failed("traces_to_dataset", "all conversations are there, but not sorted by conversation id.", "c001, c002, c003, ...", ", ".join(ids[:3]) + ", ...")
            return r.failed("traces_to_dataset", "one row per conversation: group the spans by gen_ai.conversation.id.", f"{len(REF)} rows, c001 first",
                            f"{len(got)} rows, {ids[0]} first")
        for want, g in zip(REF, got):
            cid = want["conversation_id"]
            for k, why in KEYS.items():
                if g.get(k) != want[k]:
                    return r.failed("traces_to_dataset", f"{cid}: {why}", want[k], g.get(k))
            if not isinstance(g.get("duration_ms"), (int, float)) or abs(g["duration_ms"] - want["duration_ms"]) > 0.11:
                return r.failed("traces_to_dataset", f"{cid}: \"duration_ms\" is how long the trader waited: the time of the turns (invoke_agent). "
                                "The model calls and the tools lie inside that time.", want["duration_ms"], g.get("duration_ms"))
            if g.get("messages") != want["messages"]:
                return r.failed("traces_to_dataset", f"{cid}: {wrong_messages(cid, g.get('messages'))}", f"{len(want['messages'])} messages",
                                f"{len(g['messages'])} messages" if isinstance(g.get("messages"), list) else str(g.get("messages"))[:120])
        import to_dataset
        path = with_a_pause("c010", "c055")
        again = to_dataset.rows(path)
        for want, g in zip(reference06.rows(path), again if isinstance(again, list) else []):
            if abs(g.get("duration_ms", 0) - want["duration_ms"]) > 0.11:
                return r.failed("traces_to_dataset", f"the 300 rows are right. Then the check gave rows() another file, in which the trader of {want['conversation_id']} waits a minute and a half before the second "
                                "message. \"duration_ms\" is how long the trader waited for Ledgerline, all turns together, and that pause does not belong to it.", want["duration_ms"], g.get("duration_ms"))
        if not isinstance(again, list) or [x.get("conversation_id") for x in again] != ["c010", "c055"]:
            return r.failed("traces_to_dataset", f"the 300 rows are right. But rows(\"{path}\"), for a file with two conversations, returns something else: rows(path) reads the file that it is given.",
                            "2 rows, c010 and c055", f"{len(again)} rows" if isinstance(again, list) else again)
        errors = sum(1 for x in REF if x["tool_errors"])
        r.passed("traces_to_dataset", f"300 conversations with {sum(x['turns'] for x in REF)} trader messages, one row each: their messages (PAN "
                 f"masked), tools, handbook sections, tokens and time. In {errors} of them a tool returned an error.")
    r.task("traces_to_dataset", check)


GROUP = {"expensive": "the 7 conversations with the most input_tokens, the largest first",
         "slow": "the 7 with the longest duration_ms that are not chosen yet, the slowest first",
         "tool_error": "the first 6 by conversation id with a tool error that are not chosen yet",
         "random": "80 of the others, drawn with sample() of a random.Random(42) from their ids in sorted order, as in the example"}


def drawn_from_sorted_ids() -> bool:
    """sample() once more, with the dataset's rows from the last to the first: the random part has to be the draw from the sorted ids of whatever is left. (The
    three other groups may rest on the order of the file, which the first task sorted.)"""
    import random

    import review_sample
    got = review_sample.sample(list(reversed(json.loads(json.dumps(REF)))))
    chosen = {x["conversation_id"] for x in got if x["why"] != "random"}
    left = sorted(x["conversation_id"] for x in REF if x["conversation_id"] not in chosen)
    return [x["conversation_id"] for x in got if x["why"] == "random"] == random.Random(42).sample(left, 80)


def test_review_sample():
    def check():
        with tempfile.TemporaryDirectory() as books:  # on the right dataset, whatever the first task wrote
            with open(books + "/dataset.jsonl", "w") as f:
                f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in REF)
            p = subprocess.run([sys.executable, os.path.abspath("review_sample.py")], capture_output=True, text=True, timeout=60, cwd=books)
            if p.returncode or not os.path.exists(books + "/review.jsonl"):
                return r.failed("review_sample", r.unfinished(p, "review_sample.py", "review.jsonl"))
            got = [json.loads(line) for line in open(books + "/review.jsonl")]
        ids = [g.get("conversation_id") for g in got]
        if len(set(ids)) != len(ids):
            twice = next(c for c in ids if ids.count(c) > 1)
            return r.failed("review_sample", f"{twice} was chosen twice: every group takes only conversations that are not chosen yet.", 100, len(set(ids)))
        if len(ids) != 100:
            return r.failed("review_sample", "the sample has 100 conversations: 20 on purpose and 80 at random.", 100, len(ids))
        want = reference06.sample(REF)
        for why, what in GROUP.items():
            w, g = [[x["conversation_id"] for x in part if x.get("why") == why] for part in (want, got)]
            if g != w:
                short = lambda c: ", ".join(map(str, c[:7])) + (", ..." if len(c) > 7 else "")
                order = " These are the right ones, in another order." if sorted(g) == sorted(w) else ""
                return r.failed("review_sample", f"\"{why}\": {what}.{order}", short(w), short(g) or "none")
        two = [{k: g.get(k) for k in ("conversation_id", "why")} for g in got]
        if two != want:
            n = next(i for i, pair in enumerate(zip(want, two)) if pair[0] != pair[1])
            return r.failed("review_sample", "these are the right hundred. The groups follow each other in the order of the table: expensive, slow, tool_error, random. "
                            f"Number {n + 1} is the first that stands somewhere else.", want[n], two[n])
        if not drawn_from_sorted_ids():
            return r.failed("review_sample", "this hundred is right. But the check gave sample() the same rows once more, from the last to the first, and it drew other random ones. The seed fixes the places "
                            "that are drawn, so sort the ids before you draw. Then everybody gets the same hundred.", "the same draw, whatever the order of the rows", "another draw")
        more = sorted({str(k) for g in got for k in g} - {"conversation_id", "why"})
        r.passed("review_sample", "100 conversations to read: the 7 most expensive, the 7 slowest, 6 with a tool error, and 80 at random."
                 + (f" (Your entries also have {', '.join(more)}. The task did not ask for that, and it does no harm.)" if more else ""))
    r.task("review_sample", check)
