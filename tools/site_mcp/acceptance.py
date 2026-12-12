"""Real upstream tool acceptance. Usage: python3 acceptance.py --app gimp"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import queue
import struct
import subprocess
import sys
import threading
import time
from uuid import uuid4
import xml.etree.ElementTree as ET


class Client:
    def __init__(self, app, direct=False):
        if direct:
            python = '/usr/bin/python3' if app == 'inkscape' else '/opt/creative/venv/bin/python'
            command = [python, '/opt/creative/launch.py', app]
        else:
            command = [sys.executable, str(Path(__file__).with_name('bridge.py')), 'client']
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        start_new_session=True)
        self.responses = queue.Queue()
        self.number = 0

        def read():
            try:
                for line in self.process.stdout:
                    self.responses.put(json.loads(line))
            except Exception as exc:
                self.responses.put(exc)
            finally:
                self.responses.put(EOFError('MCP server closed its output'))

        threading.Thread(target=read, daemon=True).start()
        self.request('initialize', {'protocolVersion': '2025-11-25', 'capabilities': {},
                                  'clientInfo': {'name': 'creative-site-acceptance', 'version': '2'}})
        self.send({'jsonrpc': '2.0', 'method': 'notifications/initialized'})

    def send(self, data):
        self.process.stdin.write((json.dumps(data) + '\n').encode())
        self.process.stdin.flush()

    def request(self, method, params=None):
        self.number += 1
        self.send({'jsonrpc': '2.0', 'id': self.number, 'method': method, 'params': params or {}})
        deadline = time.monotonic() + 210
        while time.monotonic() < deadline:
            response = self.responses.get(timeout=max(0.1, deadline-time.monotonic()))
            if isinstance(response, Exception):
                raise response
            if response.get('id') != self.number:
                continue
            if 'error' in response:
                raise ValueError(response['error'])
            return response['result']
        raise TimeoutError('MCP did not complete the request within 210 seconds')

    def call(self, name, arguments=None):
        result = self.request('tools/call', {'name': name, 'arguments': arguments or {}})
        if result.get('isError'):
            raise ValueError(result['content'])
        for content in result.get('content', []):
            if content['type'] == 'text':
                try:
                    parsed = json.JSONDecoder().raw_decode(content['text'].lstrip())[0]
                    if isinstance(parsed, dict) and (parsed.get('success') is False or parsed.get('status') == 'error'):
                        raise ValueError(parsed)
                except json.JSONDecodeError:
                    pass
        return result

    def data(self, name, args=None):
        result = self.call(name, args)
        if result.get('structuredContent') is not None:
            return result['structuredContent']
        text = next(item['text'] for item in result['content'] if item['type'] == 'text')
        return json.JSONDecoder().raw_decode(text.lstrip())[0]

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=5)
        self.process.stdout.close()


def wait_ready(client, app):
    if app == 'inkscape':
        return client.data('server_info', {'operation': 'selftest'})
    deadline = time.monotonic() + 60
    last = None
    while time.monotonic() < deadline:
        try:
            last = client.data('get_addon_status' if app == 'blender' else 'check_server')
            if app == 'blender' or last.get('connected'):
                return last
        except Exception as exc:
            last = str(exc)
        time.sleep(2)
    raise RuntimeError('Native plugin is not ready: ' + str(last))


def image_content(result):
    return next(item for item in result['content'] if item['type'] == 'image')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', choices=('blender', 'gimp', 'inkscape'), required=True)
    parser.add_argument('--direct', action='store_true')
    args = parser.parse_args()
    root = Path('/workspace')
    folder = root / '.creative-runs' / ('upstream-' + uuid4().hex)
    folder.mkdir(parents=True)
    client = None
    try:
        client = Client(args.app, args.direct)
        tools = client.request('tools/list')['tools']
        runtime = wait_ready(client, args.app)
        if args.app == 'blender':
            code = f'''import bpy
scene=bpy.data.scenes.new('Copilot browser acceptance')
bpy.context.window.scene=scene
bpy.ops.mesh.primitive_cube_add(size=2)
cube=bpy.context.object
cube.name='CopilotAcceptanceCube'
cube.scale=(2,1,0.5)
bpy.context.view_layer.update()
assert tuple(cube.dimensions)==(4.0,2.0,1.0)
material=bpy.data.materials.new('Copilot blue')
material.diffuse_color=(0.05,0.3,0.8,1)
cube.data.materials.append(material)
camera_data=bpy.data.cameras.new('AcceptanceCamera')
camera=bpy.data.objects.new('AcceptanceCamera',camera_data)
scene.collection.objects.link(camera)
camera.location=(7,-7,5)
camera.rotation_euler=(1.109,0,0.785)
scene.camera=camera
light_data=bpy.data.lights.new('AcceptanceLight','AREA')
light_data.energy=800
light_data.size=5
light=bpy.data.objects.new('AcceptanceLight',light_data)
scene.collection.objects.link(light)
light.location=(3,-4,6)
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=4
scene.render.resolution_x=128
scene.render.resolution_y=96
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath={str(folder / 'preview.png')!r}
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath={str(folder / 'project.blend')!r},copy=True)
print('CREATIVE_NATIVE_OK',tuple(cube.dimensions))
'''
            edited = client.call('execute_blender_code', {'code': code})
            assert 'CREATIVE_NATIVE_OK' in json.dumps(edited), edited
            preview = client.call('look', {'image': str(folder / 'preview.png'), 'max_size': 256})
        elif args.app == 'gimp':
            assert runtime.get('gimp_version', '').startswith('3.2.'), runtime
            canvas = client.data('new_canvas', {'width': 160, 'height': 120, 'fill': 'white', 'name': 'Copilot browser acceptance'})
            assert canvas.get('width') == 160 and canvas.get('height') == 120, canvas
            client.call('create_layer', {'name': 'Copilot blue', 'fill': '#186ee1'})
            client.call('save_xcf', {'file_path': str(folder / 'project.xcf')})
            client.call('export_image', {'file_path': str(folder / 'preview.png'), 'format': 'png'})
            preview = client.call('get_state_snapshot', {'max_size': 256})
            reopened = client.data('open_image', {'file_path': str(folder / 'project.xcf')})
            assert (reopened.get('width'), reopened.get('height'), reopened.get('num_layers')) == (160, 120, 2), reopened
        else:
            source = folder / 'source.svg'
            source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="120" viewBox="0 0 160 120"><circle id="left" cx="65" cy="60" r="40" fill="#186ee1"/><rect id="right" x="65" y="30" width="65" height="65" fill="#f08020"/></svg>')
            client.call('path_boolean', {'input_path': str(source), 'output_path': str(folder / 'project.svg'),
                                        'operation': 'union', 'object_ids': ['left', 'right']})
            parsed = ET.parse(folder / 'project.svg')
            assert len(parsed.findall('.//{http://www.w3.org/2000/svg}path')) == 1
            preview = client.call('export_preview', {'input_path': str(folder / 'project.svg'),
                                                     'output_path': str(folder / 'preview.png'), 'dpi': 96})
        image = image_content(preview)
        assert image['mimeType'] == 'image/png'
        (folder / 'mcp-preview.png').write_bytes(base64.b64decode(image['data'], validate=True))
        dimensions = (128, 96) if args.app == 'blender' else (160, 120)
        header = (folder / 'preview.png').read_bytes()[:24]
        assert header[:8] == b'\x89PNG\r\n\x1a\n'
        assert struct.unpack('>II', header[16:24]) == dimensions
        files = [{'name': item.name, 'bytes': item.stat().st_size,
                  'sha256': hashlib.sha256(item.read_bytes()).hexdigest()}
                 for item in sorted(folder.iterdir()) if item.is_file()]
        assert all(item['bytes'] > 0 for item in files)
        result = {'state': 'PASS', 'app': args.app, 'upstream': json.loads((root / 'tools/upstream/UPSTREAM.json').read_text()),
                  'tools': [tool['name'] for tool in tools], 'native_status': runtime,
                  'png_dimensions': dimensions, 'artifacts': files, 'folder': str(folder),
                  'native_roundtrip': ('separate browser UI check; upstream safe mode blocks library loading'
                                       if args.app == 'blender' else 'saved native document reopened and checked'),
                  'client': 'native MCP acceptance; Copilot model-driven test is separate'}
        (folder / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps({'app': args.app, 'state': 'PASS', 'tools': len(tools), 'folder': str(folder)}), flush=True)
    except Exception as exc:
        result = {'app': args.app, 'state': 'FAIL', 'error': str(exc)}
        (folder / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result), flush=True)
        return 1
    finally:
        if client is not None:
            client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
