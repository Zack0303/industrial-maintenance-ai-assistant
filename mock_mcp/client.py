"""Explicit local stdio MCP client; never converts tool failures to empty results."""
import asyncio
import json
from pathlib import Path
import sys

SERVER = Path(__file__).resolve().with_name('server.py')


class MockMCPError(RuntimeError):
    pass


async def lookup(equipment_id, server=SERVER, timeout=15):
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError as exc:
        raise MockMCPError('MCP SDK missing; install requirements-mcp.txt using Python 3.10 or newer.') from exc

    async def query():
        params = StdioServerParameters(command=sys.executable, args=[str(server)])
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                tools = await session.list_tools()
                names = [tool.name for tool in tools.tools]
                if 'search_mock_work_orders' not in names:
                    raise MockMCPError('Expected MCP tool was not found.')
                result = await session.call_tool('search_mock_work_orders', {'equipment_id': equipment_id})
                if result.isError:
                    raise MockMCPError('MCP tool returned an error.')
                data = result.structuredContent
                if data is None and len(result.content) == 1 and result.content[0].type == 'text':
                    data = json.loads(result.content[0].text)
                if not isinstance(data, dict) or data.get('status') not in ('ok', 'invalid_input') or not isinstance(data.get('records'), list):
                    raise MockMCPError('MCP tool returned an unexpected response.')
                return {'tools': names, 'result': data}
    try:
        return await asyncio.wait_for(query(), timeout=timeout)
    except MockMCPError:
        raise
    except Exception as exc:
        raise MockMCPError('MCP server unavailable or request failed: {}'.format(type(exc).__name__)) from exc


if __name__ == '__main__':
    equipment = sys.argv[1] if len(sys.argv) > 1 else 'P-101'
    try:
        output = asyncio.run(lookup(equipment))
    except MockMCPError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(output, ensure_ascii=False, indent=2))
