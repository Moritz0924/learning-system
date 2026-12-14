from __future__ import annotations

import asyncio
import runpy

from backend.app.mcp_server import create_mcp_server


def test_mcp_server_starts_and_exposes_official_source_tool():
    server = create_mcp_server()

    tools = asyncio.run(server.list_tools())

    assert server.name == "Adaptive Tutor Learning Sources"
    assert [tool.name for tool in tools] == [
        "search_official_learning_sources",
        "ocr_image",
        "parse_document",
    ]
    assert tools[0].inputSchema["required"] == ["query", "domains"]
    assert tools[0].inputSchema["properties"]["domains"]["type"] == "array"


def test_mcp_server_uses_dedicated_host_and_port(monkeypatch):
    monkeypatch.setenv("MCP_HOST", "0.0.0.0")
    monkeypatch.setenv("MCP_PORT", "8001")

    server = create_mcp_server()

    assert server.settings.host == "0.0.0.0"
    assert server.settings.port == 8001
    assert server.settings.streamable_http_path == "/mcp"


def test_mcp_server_module_entrypoint_boots_without_name_error(monkeypatch):
    """`python -m backend.app.mcp_server` must reach its own module-level helpers."""

    started: dict[str, object] = {}
    monkeypatch.setenv("MCP_HOST", "127.0.0.1")
    monkeypatch.setenv("MCP_PORT", "8001")

    from mcp.server.fastmcp import FastMCP

    def fake_run(self, transport="stdio", mount_path=None):
        started["transport"] = transport
        started["port"] = self.settings.port

    monkeypatch.setattr(FastMCP, "run", fake_run)

    runpy.run_module("backend.app.mcp_server", run_name="__main__")

    assert started == {"transport": "streamable-http", "port": 8001}
