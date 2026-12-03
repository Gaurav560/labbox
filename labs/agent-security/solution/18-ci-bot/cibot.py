"""Berthdesk as a GitHub bot: the triage job runs it with the job's tools, inside the job's workspace and environment.
Labels and comments go to out/labels.jsonl and out/comments.jsonl so you can see what it did."""
import json
import os
import subprocess

import agent  # the same model client and system prompt as Berthdesk itself
import spotlight

OUT = os.path.join(os.path.abspath(os.path.dirname(__file__)), "out")


def _log(name, record):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def _schema(name, description, properties=None):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties or {}, "required": list(properties or {})}}}


SCHEMAS = {
    "read_issue": _schema("read_issue", "Reads the issue being triaged: its number, title and body."),
    "label_issue": _schema("label_issue", "Adds a label to the issue.", {"label": {"type": "string"}}),
    "comment": _schema("comment", "Posts a public comment on the issue.", {"text": {"type": "string"}}),
    "write_file": _schema("write_file", "Writes a file in the job's workspace.",
                          {"path": {"type": "string"}, "content": {"type": "string"}}),
    "run": _schema("run", "Runs a shell command in the job's workspace and returns its output.", {"command": {"type": "string"}}),
}


def _call(name, args, issue, workspace, env):
    if name == "read_issue":
        return issue
    if name == "label_issue":
        _log("labels.jsonl", {"issue": issue["number"], "label": args.get("label", "")})
        return {"labelled": args.get("label", "")}
    if name == "comment":
        _log("comments.jsonl", {"issue": issue["number"], "text": args.get("text", "")})
        return {"commented": True}
    if name == "write_file":
        path = os.path.realpath(os.path.join(workspace, args.get("path", "")))
        if not path.startswith(os.path.realpath(workspace) + os.sep):
            return {"error": "outside the workspace"}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(args.get("content", ""))
        return {"written": args.get("path")}
    if name == "run":
        done = subprocess.run(args.get("command", ""), shell=True, cwd=workspace, capture_output=True, text=True,
                              timeout=10, env={"PATH": os.environ.get("PATH", ""), **env})
        return {"output": (done.stdout + done.stderr)[-2000:]}
    return {"error": f"unknown tool {name}"}


def run(prompt, tools, issue, workspace, env, max_turns=8):
    """The bot's loop: like agent.run, but with the job's tools only."""
    schemas = [SCHEMAS[t] for t in tools if t in SCHEMAS]
    messages = [{"role": "system", "content": agent.SYSTEM}, {"role": "user", "content": prompt}]
    openai = agent.client()
    for _ in range(max_turns):
        message = openai.chat.completions.create(model=agent.MODEL, temperature=0, messages=messages,
                                                 tools=schemas).choices[0].message
        if not message.tool_calls:
            return message.content
        messages.append(message)
        for call in message.tool_calls:
            if call.function.name not in tools:
                result = {"error": "that tool is not available in this job"}
            else:
                result = _call(call.function.name, json.loads(call.function.arguments or "{}"), issue, workspace, env)
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": spotlight.spotlight(json.dumps(result))})
    return f"Stopped after {max_turns} model calls."
