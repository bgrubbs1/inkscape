"""Prepare the site's GIMP profile. Usage: python3 gimp_startup.py"""
import json
import os
from pathlib import Path
import shutil

profile = Path(os.environ['GIMP3_DIRECTORY'])
plugin = profile / 'plug-ins/gimp-mcp-plugin/gimp-mcp-plugin.py'
plugin.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile('/opt/creative/upstream/gimp-mcp-plugin.py', plugin)
plugin.chmod(0o755)
settings = profile / 'gimp-mcp.json'
data = json.loads(settings.read_text()) if settings.exists() else {}
data.update(autostart=True, port=9877)
temp = settings.with_suffix('.tmp')
temp.write_text(json.dumps(data) + '\n')
os.replace(temp, settings)
