"""Native MCP acceptance. Usage: python acceptance.py --workspace . --app all"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from native import APPS, atomic_json, sha256


class Client:
    def __init__(self, root, app, mode):
        self.process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('bridge.py')),
                                        '--app', app, '--workspace', str(root), '--mode', mode],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.number = 0

    def request(self, method, params=None):
        self.number += 1
        data = {'jsonrpc': '2.0', 'id': self.number, 'method': method, 'params': params or {}}
        self.process.stdin.write((json.dumps(data) + '\n').encode())
        self.process.stdin.flush()
        response = json.loads(self.process.stdout.readline())
        if 'error' in response:
            raise ValueError(response['error'])
        return response['result']

    def call(self, tool, arguments=None):
        result = self.request('tools/call', {'name': tool, 'arguments': arguments or {}})
        if result.get('isError'):
            raise ValueError(result['content'])
        content = result['content']
        return json.loads(content[0]['text']) if content[0]['type'] == 'text' else content

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=10)


def check(root, app, mode):
    client = Client(root, app, mode)
    try:
        init = client.request('initialize', {'protocolVersion': '2025-11-25', 'capabilities': {},
                                            'clientInfo': {'name': 'creative-acceptance', 'version': '1'}})
        assert init['serverInfo']['name'] == 'creative-' + app
        tools = client.request('tools/list')['tools']
        assert len(tools) == 4
        runtime = client.call(app + '_status')['runtime']
        fixture = 'gimp2.scm' if app == 'gimp' and runtime['script_language'] == 'scheme' else {
            'gimp': 'gimp3.py', 'blender': 'blender.py', 'inkscape': 'inkscape.svg'}[app]
        source = 'tools/copilot_apps/fixtures/' + fixture
        before = sha256(root / source)
        job = client.call(app + '_run_script', {'script': source, 'timeout': 180})
        deadline = time.monotonic() + 220
        while time.monotonic() < deadline:
            result = client.call(app + '_job_status', {'job_id': job['job_id']})
            if result['state'] not in {'queued', 'running'}:
                break
            time.sleep(1)
        if result['state'] != 'complete':
            raise ValueError(json.dumps(result))
        assert before == sha256(root / source), 'Original recipe changed'
        expected = {'blender': 'project.blend', 'gimp': 'project.xcf', 'inkscape': 'project.svg'}[app]
        entries = {item['name']: item for item in result['artifacts']}
        assert expected in entries
        dimensions = (128, 96) if app == 'blender' else (160, 120)
        assert (entries['preview.png']['width'], entries['preview.png']['height']) == dimensions
        assert client.call(app + '_preview', {'job_id': job['job_id']})[0]['type'] == 'image'
        for entry in entries.values():
            assert sha256(root / '.creative-runs' / job['job_id'] / 'output' / entry['name']) == entry['sha256']
        print(json.dumps({'app': app, 'state': 'PASS', 'version': runtime['version'], 'job_id': job['job_id']}), flush=True)
        return result
    finally:
        client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', default='.')
    parser.add_argument('--app', choices=(*APPS, 'all'), default='all')
    parser.add_argument('--mode', choices=('direct', 'queue'), default='direct')
    args = parser.parse_args()
    root = Path(args.workspace).resolve()
    results = []
    for app in APPS if args.app == 'all' else (args.app,):
        try:
            results.append(check(root, app, args.mode))
        except Exception as exc:
            print(json.dumps({'app': app, 'state': 'FAIL', 'error': str(exc)}), flush=True)
            results.append({'app': app, 'state': 'error', 'error': str(exc)})
    atomic_json(root / 'native-acceptance.json', {'mode': args.mode, 'results': results})
    return 0 if all(item['state'] == 'complete' for item in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
