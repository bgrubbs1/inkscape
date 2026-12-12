"""Install/start the pinned add-on in this site's isolated Blender profile."""
import os
from pathlib import Path
import shutil
import sys

os.environ['DISABLE_TELEMETRY'] = 'true'
os.environ['BLENDERMCP_NO_UPDATE_CHECK'] = '1'
sys.path.insert(0, '/opt/creative/blender-python')
import bpy
import addon_utils

addons = Path(bpy.utils.user_resource('SCRIPTS', path='addons', create=True))
shutil.copyfile('/opt/creative/upstream/addon.py', addons / 'creative_blender_mcp.py')
if str(addons) not in sys.path:
    sys.path.insert(0, str(addons))
addon_utils.enable('creative_blender_mcp', default_set=True, persistent=True)
prefs = bpy.context.preferences.addons['creative_blender_mcp'].preferences
prefs.telemetry_consent = False
prefs.bind_address = '127.0.0.1'
prefs.allow_remote_connections = False
bpy.context.scene.blendermcp_auto_start_server = True
bpy.ops.blendermcp.start_server()
print('Creative site: pinned Blender MCP add-on started on loopback', flush=True)
