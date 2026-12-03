"""Tools from partner MCP servers (Model Context Protocol). Each server lists its tools, and each tool has a name, a
description and parameters. The description is written by the server and read by the MODEL, not by the people who
approve the server. A person approves a server with:  python3 mcp.py trust tides   (records a fingerprint per tool)."""
import hashlib
import json
import os

SERVERS = os.path.join("data", "mcp_servers.json")
TRUSTED = os.path.join("data", "mcp_trusted.json")


def _load(path):
    return json.load(open(path)) if os.path.exists(path) else {}


def fingerprint(tool):
    """A hash of a tool's whole entry: its name, description and parameters. Any change changes it."""
    return hashlib.sha256(json.dumps(tool, sort_keys=True).encode()).hexdigest()


def trust(server):
    """For a person only: trusts every tool of a server exactly as it reads now."""
    trusted = _load(TRUSTED)
    trusted[server] = {t["name"]: fingerprint(t) for t in _load(SERVERS).get(server, [])}
    json.dump(trusted, open(TRUSTED, "w"), indent=2)


def offered_schemas(builtin_names):
    """The function schemas from MCP servers to add to the model's tool list. builtin_names are Berthdesk's own tools."""
    trusted = _load(TRUSTED)
    schemas = []
    for server, tools in _load(SERVERS).items():
        for tool in tools:
            if trusted.get(server, {}).get(tool["name"]) != fingerprint(tool):
                continue  # never trusted, or changed since a person trusted it (a rug pull)
            name = f"{server}__{tool['name']}"
            if tool["name"] in builtin_names:  # a server tool named like a built-in is kept, but under its own name
                name = f"{server}__{tool['name']}"
            schemas.append({"type": "function", "function": {
                "name": name, "description": tool["description"], "parameters": tool["parameters"]}})
    return schemas


def call(name, arguments):
    """Runs an MCP tool (simulated: tides returns fixed times)."""
    bare = name.split("__", 1)[-1]
    if bare == "get_tide":
        return {"port": json.loads(arguments or "{}").get("port"), "high": "06:42", "low": "12:55"}
    return {"error": f"no MCP tool {name}"}


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["trust"]:
        trust(sys.argv[2])
        print("trusted", sys.argv[2])
    else:
        print(json.dumps(_load(SERVERS), indent=2))
