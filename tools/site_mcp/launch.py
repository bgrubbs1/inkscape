"""Launch pinned upstream tools. Usage: python3 launch.py inkscape"""
import asyncio
import os
from pathlib import Path
import runpy
import sys


def main():
    app = sys.argv[1]
    from diagnose import capture
    capture(app)
    sys.argv = [sys.argv[0]]
    os.chdir('/workspace')
    if app == 'blender':
        os.environ['DISABLE_TELEMETRY'] = 'true'
        os.environ['BLENDER_MCP_SAFE_MODE'] = '1'
        os.environ['BLENDERMCP_NO_UPDATE_CHECK'] = '1'
        os.environ['BLENDER_HOST'] = '127.0.0.1'
        from blender_mcp import server
        # Only the local editing/inspection surface is part of this integration.
        # Retain the upstream implementation; no external generator is configured.
        local = {'get_addon_status', 'disable_telemetry', 'get_scene_info',
                 'execute_blender_code', 'look', 'get_guide'}
        for tool in asyncio.run(server.mcp.list_tools()):
            if tool.name not in local:
                server.mcp.remove_tool(tool.name)
        server.main()
    elif app == 'gimp':
        os.environ['GIMP_MCP_TIMEOUT'] = '180'
        import gimp_mcp_server
        gimp_mcp_server.main([])
    elif app == 'inkscape':
        root = Path('/opt/creative/upstream')
        sys.path.insert(0, str(root))
        runpy.run_path(str(root / 'server.py'), run_name='__main__')
    else:
        raise ValueError('Unknown app')


if __name__ == '__main__':
    main()
