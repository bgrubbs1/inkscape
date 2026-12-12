"""Capture startup evidence in private IPC. Usage: python3 diagnose.py gimp"""
import json
import os
from pathlib import Path
import subprocess
import sys


def capture(app):
    paths = ['/defaults/autostart', '/defaults/autostart_wayland',
             '/config/.config/openbox/autostart', '/config/.config/labwc/autostart']
    result = {'app': app, 'environment': {name: os.environ.get(name) for name in (
        'DISPLAY', 'WAYLAND_DISPLAY', 'XDG_RUNTIME_DIR', 'HOME', 'PATH',
        'PIXELFLUX_WAYLAND', 'SELKIES_WAYLAND', 'GIMP3_DIRECTORY',
        'BLENDER_USER_CONFIG', 'BLENDER_USER_SCRIPTS')}, 'autostart': {}}
    for name in paths:
        path = Path(name)
        result['autostart'][name] = path.read_text()[:8000] if path.is_file() else None
    result['processes'] = subprocess.run(['ps', '-eo', 'pid,ppid,comm'],
        capture_output=True, text=True, timeout=5).stdout
    result['plugin_present'] = {
        'gimp': Path('/config/creative/gimp-3.2/plug-ins/gimp-mcp-plugin/gimp-mcp-plugin.py').is_file(),
        'blender': Path('/config/creative/blender/scripts/addons/creative_blender_mcp.py').is_file()}
    target = Path('/run/creative/runtime-diagnostics.json')
    target.write_text(json.dumps(result, indent=2) + '\n')
    target.chmod(0o600)


if __name__ == '__main__':
    capture(sys.argv[1])
