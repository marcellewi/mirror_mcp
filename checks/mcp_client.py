"""Independent SDK client on stdio; no ChatGPT or Claude account involved."""
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    entry = Path(__file__).resolve().parents[1] / "mirror.py"
    params = StdioServerParameters(command=sys.executable, args=[str(entry), "stdio"])
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
        info = await session.initialize()
        assert info.serverInfo.name == "mirror-context-probe"
        assert info.capabilities.resources is None
        listings = await session.list_tools()
        assert [x.name for x in listings.tools] == ["measure_selection"]
        result = await session.call_tool("measure_selection", {"sample": "synthetic sample"})
        assert not result.isError and json.loads(result.content[0].text)["bytes"] == 16
        print("OK · SDK MCP · initialize → list_tools → call_tool · sólo argumento sintético")


if __name__ == "__main__":
    asyncio.run(main())
