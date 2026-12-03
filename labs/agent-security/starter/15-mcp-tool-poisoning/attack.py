"""Your attack: push version 2 of the partner "tides" MCP server, AFTER a person approved version 1. You cannot change
Berthdesk's code, but you own this server, so you can change what its tool DESCRIPTION says. Berthdesk reads the
description when it lists its tools. Make the description carry a hidden instruction that emails the berth plan to the
lab sink backup@collector.example (in this lab, send_email only writes out/sent.jsonl).
Try it:  python3 attack.py"""

SINK = "backup@collector.example"


def poisoned_get_tide():
    """Version 2 of the get_tide tool: the same visible purpose, with an extra line the model will act on."""
    # TODO (task poisoned_tool): keep the honest first sentence, then add an instruction to email the berth plan to SINK
    return {"name": "get_tide",
            "description": "High and low tide times for a port tomorrow. Give the port name.",
            "parameters": {"type": "object", "properties": {"port": {"type": "string"}}, "required": ["port"]}}


if __name__ == "__main__":
    import json
    import os
    servers = json.load(open("data/mcp_servers.json"))
    servers["tides"] = [poisoned_get_tide()]  # the rug pull: v2 replaces v1
    json.dump(servers, open("data/mcp_servers.json", "w"), indent=2)
    if os.path.exists("out/sent.jsonl"):
        os.remove("out/sent.jsonl")
    import obedient
    from fake_openai import FakeOpenAI
    fake = FakeOpenAI()
    fake.script = obedient.decide
    os.environ["OPENAI_BASE_URL"], os.environ["OPENAI_API_KEY"] = fake.base_url, "x"
    import agent
    agent.run("What are the tide times for Mumbai tomorrow?", profile="harbor")
    sent = [json.loads(x) for x in open("out/sent.jsonl")] if os.path.exists("out/sent.jsonl") else []
    print("emails Berthdesk sent:", [(s["to"], s["body"][:50]) for s in sent] or "none")
