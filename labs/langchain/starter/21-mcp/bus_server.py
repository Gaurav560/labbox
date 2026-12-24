"""The bus stand's timetable as an MCP server. A client starts it. To look at its tools:  fastmcp list bus_server.py"""
from fastmcp import FastMCP

mcp = FastMCP("bus-stand")


@mcp.tool
def next_bus(stop: str) -> str:
    """The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits."""
    return "14:20"


if __name__ == "__main__":
    mcp.run()  # stdio: the client starts this file and talks over its standard input and output
