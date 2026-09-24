"""TigerGraph MCP client: real tool calls over stdio with offline fallback.
The offline engine (store.py) answers identically, so investigation never blocks;
when Savanna is reachable, these functions execute live GSQL/vector tools and the
orchestrator counts real tool calls.
"""
import asyncio
import os
import shutil
import sys
from functools import lru_cache
from .config import TG_HOST, TG_GRAPHNAME, TG_USERNAME, TG_PASSWORD, TG_API_TOKEN, TG_SECRET
from .mcp_config import TOOL_SUBSET  # noqa: F401  (single source of truth)

def _resolve_mcp_command() -> str:
    """Find tigergraph-mcp.exe even when its Scripts dir is not on PATH (Win)."""
    found = shutil.which("tigergraph-mcp")
    if found:
        return found
    candidates = [
        os.path.join(sys.prefix, "Scripts", "tigergraph-mcp.exe"),
        os.path.join(sys.prefix, "Scripts", "tigergraph-mcp"),
        os.path.join(os.path.expandvars("%APPDATA%"), "Python",
                     f"Python{sys.version_info.major}{sys.version_info.minor}",
                     "Scripts", "tigergraph-mcp.exe"),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return "tigergraph-mcp"

def mcp_env() -> dict:
    e = {"TG_HOST": TG_HOST, "TG_GRAPHNAME": TG_GRAPHNAME,
         "TG_USERNAME": TG_USERNAME, "TG_PASSWORD": TG_PASSWORD}
    if TG_API_TOKEN: e["TG_API_TOKEN"] = TG_API_TOKEN
    if TG_SECRET: e["TG_SECRET"] = TG_SECRET
    return e

_client = None

def _new_client():
    from langchain_mcp_adapters.client import MultiServerMCPClient
    return MultiServerMCPClient({"tigergraph-mcp-server": {
        "transport": "stdio", "command": _resolve_mcp_command(),
        "args": ["--allowed-tools", TOOL_SUBSET], "env": mcp_env()}})

async def _session_tools():
    """One shared MCP session for the whole run (not one process per call)."""
    global _client
    if _client is None:
        _client = _new_client()
    session = _client.session("tigergraph-mcp-server")
    tools = await session.__aenter__()
    return session, tools

def _run(coro, timeout: int = 30):
    try:
        return asyncio.run(asyncio.wait_for(coro, timeout))
    except Exception as e:
        print("MCP warn:", str(e)[:200]); return None

async def _call(tool_name: str, args: dict):
    from langchain_mcp_adapters.tools import load_mcp_tools
    global _client
    if _client is None:
        _client = _new_client()
    async with _client.session("tigergraph-mcp-server") as session:
        tools = await load_mcp_tools(session)
        for t in tools:
            if t.name == tool_name:
                return await t.ainvoke(args)
    raise RuntimeError(f"MCP tool {tool_name} not offered by server")

def is_live(timeout: int = 15) -> bool:
    """True when the MCP server + TigerGraph answer. Used to decide live vs offline."""
    async def probe():
        try:
            return await _call("tigergraph__list_graphs", {})
        except Exception:
            return None
    return _run(probe(), timeout) is not None

def run_installed_query(query_name: str, params: dict, timeout: int = 60):
    async def go():
        return await _call("tigergraph__run_installed_query",
                           {"query_name": query_name, "params": params,
                            "graph_name": TG_GRAPHNAME})
    return _run(go(), timeout)

@lru_cache(maxsize=1)
def is_live_cached() -> bool:
    """Process-wide probe: one subprocess spawn per run, not per case."""
    return is_live()

def add_case_vertex(case_id: str, attrs: dict, timeout: int = 60):
    async def go():
        return await _call("tigergraph__add_node",
                           {"graph_name": TG_GRAPHNAME, "vertex_type": "InvestigationCase",
                            "vertex_id": case_id, "attributes": attrs})
    return _run(go(), timeout)

def search_similar_cases(embedding: list, top_k: int = 5, timeout: int = 60):
    async def go():
        return await _call("tigergraph__search_top_k_similarity",
                           {"vertex_type": "ClosedCase", "vector_attribute": "embedding",
                            "given_vector": embedding, "top_k": top_k})
    return _run(go(), timeout)
