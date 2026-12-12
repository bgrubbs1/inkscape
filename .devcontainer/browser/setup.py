"""Prepare document storage without adding documents to source control.

Usage (Codespaces/Linux): python3 .devcontainer/browser/setup.py
"""
from pathlib import Path
import subprocess


def prepare(root):
    root = Path(root).resolve()
    projects = root / '.browser-projects'
    projects.mkdir(exist_ok=True)
    note = projects / 'READ-ME.txt'
    if not note.exists():
        note.write_text('Save projects here. Download backups before deleting this codespace.\n', encoding='utf-8')
    exclude = Path(subprocess.check_output(
        ['git', '-C', str(root), 'rev-parse', '--git-path', 'info/exclude'], text=True).strip())
    if not exclude.is_absolute():
        exclude = root / exclude
    text = exclude.read_text(encoding='utf-8') if exclude.exists() else ''
    rule = '/.browser-projects/'
    if rule not in text.splitlines():
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open('a', encoding='utf-8') as stream:
            stream.write(('\n' if text and not text.endswith('\n') else '') + rule + '\n')
    for generated in ('/.creative-runs/', '/native-acceptance.json', '/creative-machine.json', '/*.bak', '/.vscode/*.bak', '/tools/copilot_apps/__pycache__/'):
        if generated not in text.splitlines():
            with exclude.open('a', encoding='utf-8') as stream:
                stream.write(generated + '\n')
    print('Documents: /workspace/.browser-projects (excluded from Git)')


if __name__ == '__main__':
    prepare(Path(__file__).resolve().parents[2])
