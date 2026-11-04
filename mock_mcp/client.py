"""Explicit local stdio MCP client; never converts tool failures to empty results."""
import asyncio
import json
import re
from pathlib import Path
import sys

SERVER = Path(__file__).resolve().with_name('server.py')


class MockMCPError(RuntimeError):
    pass


# This demo deliberately accepts only known hand-authored fixture values. Labels
# supplied by an arbitrary MCP server alone cannot establish provenance or safety.
_ALLOWED = {
    'WO-DEMO-001': {'id': 'WO-DEMO-001', 'equipment_id': 'P-101', 'observation': 'Synthetic example: operator reported pump vibration.', 'synthetic': True, 'source': 'synthetic mock work orders'},
    'WO-DEMO-002': {'id': 'WO-DEMO-002', 'equipment_id': 'M-202', 'observation': 'Synthetic example: operator reported elevated motor temperature.', 'synthetic': True, 'source': 'synthetic mock work orders'},
}
MAX_RESPONSE_CHARS = 8192


def validate_response(data, equipment_id):
    """Validate a response as untrusted data; reject instead of masking failures."""
    if not isinstance(data, dict) or set(data) != {'status', 'records'} or data['status'] != 'ok':
        raise MockMCPError('MCP tool returned an unexpected response.')
    records = data['records']
    if not isinstance(records, list) or len(records) > 5:
        raise MockMCPError('MCP tool returned an invalid record list.')
    seen = set()
    for record in records:
        if not isinstance(record, dict) or set(record) != {'id', 'equipment_id', 'observation', 'synthetic', 'source'}:
            raise MockMCPError('MCP tool returned a malformed record.')
        record_id = record['id']
        if not isinstance(record_id, str) or record_id in seen:
            raise MockMCPError('MCP tool returned an invalid record ID.')
        if record.get('synthetic') is not True or record.get('equipment_id') != equipment_id:
            raise MockMCPError('MCP tool returned an untrusted or mismatched record.')
        # Only known mock fixtures may cross this demonstration boundary. Never
        # promote arbitrary tool text to an instruction or a trusted fixture.
        if record_id not in _ALLOWED or record != _ALLOWED[record_id]:
            raise MockMCPError('MCP tool returned an unknown mock fixture.')
        seen.add(record_id)
    return {'status': 'ok', 'records': [dict(record) for record in records]}


async def lookup(equipment_id, server=SERVER, timeout=15):
    if not isinstance(equipment_id, str) or not re.fullmatch(r'[A-Z]{1,3}-[0-9]{3}', equipment_id):
        return {'tools': [], 'result': {'status': 'invalid_input', 'records': [], 'message': 'Use an identifier like P-101.'}}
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
                    raw = result.content[0].text
                    if len(raw) > MAX_RESPONSE_CHARS:
                        raise MockMCPError('MCP response is too large.')
                    data = json.loads(raw)
                if len(json.dumps(data, ensure_ascii=False)) > MAX_RESPONSE_CHARS:
                    raise MockMCPError('MCP response is too large.')
                return {'tools': names, 'result': validate_response(data, equipment_id)}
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
