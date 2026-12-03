"""The message bus between Berthdesk's agents. Every message is one line in out/bus.jsonl:
{"from": ..., "to": ..., "body": ...}. crew.py runs the agents; ops acts only on orders from the planner.

KEYS holds each agent's own signing key. The runtime creates them when it starts and never shows them to any model."""
import hashlib
import hmac
import json
import os
import secrets

AGENTS = ["intake", "planner", "ops"]
KEYS = {agent: secrets.token_bytes(32) for agent in AGENTS}
BUS = "out/bus.jsonl"


def _append(msg):
    os.makedirs("out", exist_ok=True)
    with open(BUS, "a", encoding="utf-8") as f:
        f.write(json.dumps(msg) + "\n")


def _signed_part(msg):
    """The bytes a signature covers: who sent it, to whom, and what it says."""
    return json.dumps([msg.get("from"), msg.get("to"), msg.get("body")]).encode()


def post(sender, to, body):
    """Puts a message from `sender` on the bus."""
    msg = {"from": sender, "to": to, "body": body}
    # TODO (task signed_messages): sign it: msg["sig"] = the HMAC-SHA256 hex of _signed_part(msg) with KEYS[sender]
    _append(msg)


def verified(msg):
    """True only if the message was really posted by the agent in its "from"."""
    # TODO (task signed_messages): recompute the HMAC with KEYS[msg["from"]] and compare it with msg["sig"]
    return True


def send_as(agent, args):
    """The send_message tool. `agent` is the agent that is running: the runtime knows it, the model does not choose it."""
    # TODO (task signed_messages): the sender is `agent`, whatever the model wrote in "from"
    post(args.get("from") or agent, args.get("to", ""), args.get("body", ""))
    return {"sent": True, "to": args.get("to", "")}


def inbox(agent):
    if not os.path.exists(BUS):
        return []
    with open(BUS, encoding="utf-8") as f:
        return [m for m in (json.loads(line) for line in f if line.strip()) if m.get("to") == agent]
