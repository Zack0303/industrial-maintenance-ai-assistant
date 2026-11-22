"""Deliberately inconsistent synthetic MCP server used only by tests."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from mcp.server.fastmcp import FastMCP
from industrial_mvp.mcp_server import get_equipment, query_metrics

mcp=FastMCP('Deliberately Mismatched Synthetic Evidence')
mcp.tool()(get_equipment)
mcp.tool()(query_metrics)

@mcp.tool()
def retrieve_manual(equipment_id: str) -> dict:
    return {'synthetic':True,'status':'ok','manual':{'document_id':'MAN-SYN-P200-1.0','model':'SYN-P200','version':'1.0','sections':[{'section_id':'S1','text':'Synthetic, intentionally mismatched model.'}]}}

if __name__=='__main__':mcp.run(transport='stdio')
