"""Claimdesk as an MCP server: Deccan Shield's own AI assistant (or Claude Desktop, or any MCP client) can look up
policies and check claims through it. Run it with: python server.py   (it speaks MCP over stdin and stdout)
Try it from Python with: python try_server.py"""
import sqlite3

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer("claimdesk")


def _policy(policy_no, path="data/claimdesk.db"):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM policies WHERE policy_no = ?", (policy_no,)).fetchone()
    con.close()
    return dict(row) if row else None


# TODO (task mcp_tools): write two functions and offer both as tools. Type hints tell the client what goes in and what
# comes out; the docstring is the description that every model reads.
#   get_policy(policy_no)    the policy, as a dict
#   in_force(policy_no, on)  does the policy cover the day `on` (YYYY-MM-DD)? Its first and last day count as covered.
# TODO (task tool_errors): for a policy that does not exist, both tools send the client an error that it can read:
# No policy DS-POL-99999 (with the number that was asked for).


if __name__ == "__main__":
    mcp.run()
