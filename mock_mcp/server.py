"""A local MCP server with exactly one read-only tool and fictional records."""
import re
from mcp.server.fastmcp import FastMCP

mcp = FastMCP('Synthetic Maintenance Work Orders')
RECORDS = (
    {'id': 'WO-DEMO-001', 'equipment_id': 'P-101', 'observation': 'Synthetic example: operator reported pump vibration.', 'synthetic': True, 'source': 'synthetic mock work orders'},
    {'id': 'WO-DEMO-002', 'equipment_id': 'M-202', 'observation': 'Synthetic example: operator reported elevated motor temperature.', 'synthetic': True, 'source': 'synthetic mock work orders'},
)


@mcp.tool()
def search_mock_work_orders(equipment_id: str) -> dict:
    """Look up fictional observations by equipment identifier. Does not advise repairs."""
    if not re.fullmatch(r'[A-Z]{1,3}-[0-9]{3}', equipment_id):
        return {'status': 'invalid_input', 'records': [], 'message': 'Use an identifier like P-101.'}
    records = [dict(record) for record in RECORDS if record['equipment_id'] == equipment_id]
    return {'status': 'ok', 'records': records[:5]}


if __name__ == '__main__':
    mcp.run(transport='stdio')
