import asyncio

import pytest
from mcp import Client

from compliance_copilot.mcp_server import create_server


@pytest.fixture
def ask(tmp_path):
    (tmp_path / "Dockerfile").write_text("FROM python\n")

    def run(tool: str, **args):
        async def go():
            async with Client(create_server(tmp_path)) as client:
                return await client.call_tool(tool, args)

        return asyncio.run(go())

    return run


def test_search_and_lookup(ask):
    found = ask("search_controls", query="encrypt stored data", limit=3).structured_content
    assert "sc-28" in [c["control_id"] for c in found["result"]]
    assert "AC-6(1)" in str(ask("get_control", control_id="AC-6(1)").structured_content)


def test_scan_stays_in_the_workspace(ask):
    assert "DKR001" in str(ask("scan_path").structured_content)
    assert ask("scan_path", path="..").is_error


def test_unknown_control_is_an_error(ask):
    assert ask("get_control", control_id="ZZ-1").is_error


def test_the_server_cannot_approve_anything(tmp_path):
    async def names():
        async with Client(create_server(tmp_path)) as client:
            return {t.name for t in (await client.list_tools()).tools}

    assert asyncio.run(names()) == {"search_controls", "get_control", "scan_path"}
