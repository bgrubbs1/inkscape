"""Inspect or configure this repo. Usage: python configure.py --app blender --configure"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from native import APPS, atomic_json, sha256, version


def merge(path, key, name, value):
    data = json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
    if not isinstance(data, dict) or not isinstance(data.get(key, {}), dict):
        raise ValueError('Unexpected configuration structure: ' + str(path))
    if data.get(key, {}).get(name) == value:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_name(path.name + '.' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f') + '.bak')
        shutil.copyfile(path, backup)
    data.setdefault(key, {})[name] = value
    atomic_json(path, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', choices=(*APPS, 'all'), required=True)
    parser.add_argument('--workspace', default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument('--configure', action='store_true')
    parser.add_argument('--baseline')
    args = parser.parse_args()
    root = Path(args.workspace).resolve()
    apps = APPS if args.app == 'all' else (args.app,)
    report = {'python': platform.python_version(), 'platform': platform.platform(), 'apps': {},
              'code': {str(p.relative_to(Path(__file__).parent)).replace('\\', '/'): sha256(p)
                       for p in sorted(Path(__file__).parent.rglob('*'))
                       if p.is_file() and p.suffix in {'.py', '.scm', '.svg'} and '__pycache__' not in p.parts}}
    for app in apps:
        try:
            report['apps'][app] = version(app)
        except Exception as exc:
            report['apps'][app] = {'error': str(exc)}
    if args.baseline:
        previous = json.loads(Path(args.baseline).read_text(encoding='utf-8-sig'))
        mismatch = []
        for app in apps:
            for key in ('version', 'script_language'):
                if previous.get('apps', {}).get(app, {}).get(key) != report['apps'][app].get(key):
                    mismatch.append(app + '.' + key)
        if previous.get('code') != report['code']:
            mismatch.append('bridge source hashes')
        if previous.get('python') != report['python']:
            mismatch.append('Python version')
        report['parity'] = {'matches_baseline': not mismatch, 'mismatches': mismatch,
                            'requires_destination_native_and_Copilot_acceptance': True}
    print(json.dumps(report, indent=2))
    if args.configure:
        missing = [app for app in apps if 'error' in report['apps'][app]]
        if missing:
            raise ValueError('No settings written; install/configure these runtimes: ' + ', '.join(missing))
        # Preflight both formats before modifying either. JSONC must be resolved by its owner.
        for path, key in ((root / '.vscode/mcp.json', 'servers'), (root / '.mcp.json', 'mcpServers')):
            if path.exists():
                data = json.loads(path.read_text(encoding='utf-8-sig'))
                if not isinstance(data, dict) or not isinstance(data.get(key, {}), dict):
                    raise ValueError('Unexpected MCP structure: ' + str(path))
        for app in apps:
            server = {'type': 'stdio', 'command': sys.executable,
                      'args': [str(root / 'tools/copilot_apps/bridge.py'), '--app', app, '--workspace', str(root)],
                      'env': {'CREATIVE_' + app.upper() + '_EXE': report['apps'][app]['executable']}}
            merge(root / '.vscode/mcp.json', 'servers', 'creative-' + app, server)
            merge(root / '.mcp.json', 'mcpServers', 'creative-' + app, dict(server, tools=['*']))
        atomic_json(root / 'creative-machine.json', report)
        git = subprocess.run(['git', '-C', str(root), 'rev-parse', '--git-path', 'info/exclude'],
                             capture_output=True, text=True)
        if git.returncode == 0:
            exclude = Path(git.stdout.strip())
            if not exclude.is_absolute():
                exclude = root / exclude
            text = exclude.read_text(encoding='utf-8') if exclude.exists() else ''
            rules = ['/.creative-runs/', '/native-acceptance.json', '/creative-machine.json', '/*.bak',
                     '/.vscode/*.bak', '/tools/copilot_apps/__pycache__/']
            missing = [rule for rule in rules if rule not in text.splitlines()]
            if missing:
                exclude.parent.mkdir(parents=True, exist_ok=True)
                with exclude.open('a', encoding='utf-8') as stream:
                    stream.write(('\n' if text and not text.endswith('\n') else '') + '\n'.join(missing) + '\n')
        print('Configured repository MCP servers. Sign in on this PC using the official Copilot client.')
    return 2 if report.get('parity', {}).get('mismatches') else 0


if __name__ == '__main__':
    raise SystemExit(main())
