"""MCP server, so other agents and editors can use the catalog and the scanner.

It only reads. Approving a run through a model would defeat the point of a human approval.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from .catalog import load_catalog
from .retrieval.retriever import default_retriever
from .rules import RULES
from .scanner import scan


def create_server(workspace: Path) -> MCPServer:
    server: MCPServer = MCPServer(
        "compliance-copilot",
        instructions="Search NIST SP 800-53 Rev. 5 and check infrastructure code. Read-only.",
    )

    @server.tool()
    def search_controls(query: str, limit: int = 6) -> list[dict[str, Any]]:
        """Search NIST 800-53 controls in plain language or NIST terms."""
        return [e.model_dump() for e in default_retriever().search(query, min(max(limit, 1), 20))]

    @server.tool()
    def get_control(control_id: str) -> dict[str, Any]:
        """Get one control by ID, such as AC-6 or AC-6(1), with its guidance."""
        control = load_catalog().get(control_id)
        if control is None:
            raise ValueError(f"{control_id} is not a NIST 800-53 Rev. 5 control")
        return {"label": control.label, **control.model_dump()}

    @server.tool()
    def scan_path(path: str = ".") -> dict[str, Any]:
        """Check Terraform, Kubernetes and Dockerfiles under a path in the workspace."""
        target = (workspace / path).resolve()
        if not target.is_relative_to(workspace.resolve()):
            raise ValueError("the path is outside the workspace")
        return scan(target).model_dump(mode="json")

    @server.resource("rules://all")
    def rules() -> str:
        """Every rule the scanner runs."""
        return "\n".join(f"{r.id} [{r.severity}] {r.title}" for r in RULES.values())

    return server


def main() -> None:
    create_server(Path(os.environ.get("COPILOT_WORKSPACE", "."))).run("stdio")


if __name__ == "__main__":
    main()
