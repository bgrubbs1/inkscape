"""Attach a small assistant launcher to the image's own native browser client.

Usage (container build): python3 /opt/creative/web-ui/install.py
Usage (container startup): python3 /opt/creative/web-ui/install.py --configure
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
from urllib.parse import urlsplit


ROOT = Path('/usr/share/selkies/web')
SOURCE = Path(__file__).resolve().parent
MARKER = '<!-- native-assistant -->'


def assistant_url(value):
    if not value:
        return ''
    if any(c.isspace() or ord(c) < 32 for c in value) or any(c in value for c in '\\?#'):
        raise ValueError('Invalid assistant URL')
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        raise ValueError('Invalid assistant host or port') from None
    local = parsed.hostname in ('localhost', '127.0.0.1', '::1')
    if not parsed.hostname or parsed.username is not None or parsed.password is not None or port == 0:
        raise ValueError('Invalid assistant address')
    if parsed.scheme != 'https' and not (local and parsed.scheme == 'http'):
        raise ValueError('Remote assistants require HTTPS')
    return value


def configure(root):
    # This stays behind the existing app authentication. Never include tokens.
    value = assistant_url(os.environ.get('CREATIVE_ASSISTANT_URL', ''))
    (root / 'native-assistant.json').write_text(json.dumps({'assistant_url': value}) + '\n', encoding='utf-8')


def install(root, source=SOURCE):
    index = root / 'index.html'
    original = index.read_text(encoding='utf-8')
    if MARKER not in original:
        if original.lower().count('</body>') != 1:
            raise ValueError('Expected the image native browser client with one body')
        addition = (MARKER + '\n<link rel="stylesheet" href="./native-assistant.css">\n'
                    '<script src="./native-assistant.js" defer></script>\n')
        position = original.lower().rfind('</body>')
        index.write_text(original[:position] + addition + original[position:], encoding='utf-8')
    for name in ('native-assistant.css', 'native-assistant.js'):
        shutil.copyfile(source / name, root / name)
    configure(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configure', action='store_true')
    args = parser.parse_args()
    if args.configure:
        try:
            configure(ROOT)
        except ValueError:
            print('Optional assistant URL is invalid; assistant connection disabled.', file=sys.stderr)
            (ROOT / 'native-assistant.json').write_text('{"assistant_url":""}\n', encoding='utf-8')
    else:
        install(ROOT)


if __name__ == '__main__':
    main()
