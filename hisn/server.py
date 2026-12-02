"""MCP server exposing Hisn's three tools (mcp 2.2.0, the v2 SDK)."""
from __future__ import annotations

from mcp.server import MCPServer

from hisn import tools
from hisn.retrieval import search_runbooks as _search_runbooks

server = MCPServer("hisn-triage")


@server.tool()
def lookup_asset(host: str) -> dict:
    """Look up a host's owner, criticality and environment; unknown hosts return known=false."""
    return tools.lookup_asset(host)


@server.tool()
def search_runbooks(query: str, k: int = 3) -> list[dict]:
    """Search the SOC runbooks; returns up to k matches (1-10) with id, title, snippet and score."""
    return _search_runbooks(query, k)


@server.tool()
def related_alerts(rule_id: str, agent: str, around: str, window_minutes: int = 60) -> dict:
    """Count alerts with the same rule on the same agent in the window ending at `around`."""
    return tools.related_alerts(rule_id, agent, around, window_minutes)


if __name__ == "__main__":
    server.run()  # stdio transport by default