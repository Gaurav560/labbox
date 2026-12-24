"""Starts server.py the way an MCP client does (as a separate process, talking over stdin and stdout), lists its
tools, and calls them. Run it with: python try_server.py"""
import asyncio

from mcp import StdioServerParameters
from mcp.client import Client
from mcp.shared.exceptions import ConnectionClosedError


async def main():
    async with Client(StdioServerParameters(command="python", args=["server.py"])) as client:
        for tool in (await client.list_tools()).tools:
            first_line = (tool.description or "").strip().split("\n")[0]
            print(f"tool {tool.name}: {first_line or '(it has no docstring yet)'}")
        for name, args in [("get_policy", {"policy_no": "DS-POL-40185"}),
                           ("in_force", {"policy_no": "DS-POL-40185", "on": "2026-10-04"}),
                           ("in_force", {"policy_no": "DS-POL-40925", "on": "2026-10-26"}),
                           ("get_policy", {"policy_no": "DS-POL-99999"})]:
            result = await client.call_tool(name, args)
            text = result.content[0].text if result.content else ""
            print(f"{name} {args} -> error={result.is_error} {text}")


try:
    asyncio.run(main())
except* ConnectionClosedError:  # the client does several things at once, so its errors come in a group; the * looks inside
    print("server.py stopped before it could answer. Its own error stands above this line. (To see it alone: python server.py)")
