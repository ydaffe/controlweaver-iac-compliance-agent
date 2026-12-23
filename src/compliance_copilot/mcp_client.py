"""Search controls through any MCP server that offers `search_controls`.

An organization can keep its own catalog, with its overlays and parameters, behind one server
and point every agent at it.
"""

from __future__ import annotations

import asyncio
import shlex

from mcp import Client, StdioServerParameters

from .retrieval.retriever import Evidence


class McpSearch:
    """Synchronous, because LangGraph runs each branch in its own thread."""

    def __init__(self, server: str) -> None:
        """`server` is an http(s) URL, or a command to start a local server."""
        self.target: str | StdioServerParameters = server
        if not server.startswith(("http://", "https://")):
            command, *args = shlex.split(server)
            self.target = StdioServerParameters(command=command, args=args)

    async def _search(self, query: str, limit: int) -> list[Evidence]:
        async with Client(self.target, read_timeout_seconds=60) as client:
            reply = await client.call_tool("search_controls", {"query": query, "limit": limit})
        if reply.is_error or not reply.structured_content:
            raise RuntimeError("the MCP server could not search controls")
        return [Evidence(**item) for item in reply.structured_content["result"]]

    def __call__(self, query: str, limit: int = 8) -> list[Evidence]:
        return asyncio.run(self._search(query, limit))
