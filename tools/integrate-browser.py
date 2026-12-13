#!/usr/bin/env python3
"""Usage: python3 tools/integrate-browser.py browser-build-artifact"""
from pathlib import Path
import shutil
import hashlib
import re
import sys

target = Path(sys.argv[1])
repo = Path(__file__).resolve().parents[1]
loader = target / 'loader.js'
text = loader.read_text()

def replace_once(old, new):
    global text
    if text.count(old) != 1:
        raise RuntimeError(f'Pinned loader changed: expected one {old[:70]!r}')
    text = text.replace(old, new, 1)

replace_once("'use strict';", """'use strict';
import {installInkscapeBridge, createInkscapeAdapter} from './copilot-bridge.mjs';
const copilotBridge = installInkscapeBridge(window, document);""")
replace_once('const fsLoaded = new Promise(res => m.FS.syncfs(true, res));',
             'const fsLoaded = new Promise((resolve, reject) => m.FS.syncfs(true, error => error ? reject(error) : resolve()));')
replace_once('syncChain = syncChain.then(() => new Promise(res => m.FS.syncfs(false, res)));',
             'syncChain = syncChain.then(() => new Promise((resolve, reject) => m.FS.syncfs(false, error => error ? reject(error) : resolve())));')
replace_once('window.__fs_flushed = syncChain;', 'window.__fs_flushed = syncChain;\n  return syncChain;')
replace_once('const ptr = m._malloc(actions.length + 1);\n  m.HEAPU8.set(new TextEncoder().encode(actions), ptr);\n  m.HEAPU8[ptr + actions.length] = 0;',
             'const bytes = new TextEncoder().encode(actions);\n  const ptr = m._malloc(bytes.length + 1);\n  m.HEAPU8.set(bytes, ptr);\n  m.HEAPU8[ptr + bytes.length] = 0;')
text += """
fsLoaded.then(() => {
  copilotBridge.start(createInkscapeAdapter({
    win: window, doc: document, module: m, ready: fsLoaded, sync: flush,
    setCurrent(path, opened) { docPath = path; docOpened = opened; window.__doc_path = path; },
  }));
}).catch(error => {
  document.getElementById('copilot-status').textContent = 'Project storage failed: ' + error.message;
});
"""
loader.write_text(text)
html = target / 'index.html'
page = html.read_text().replace('<title>Inkscape WASM</title>', '<title>Inkscape | Browser Editor</title>')
# Tell GTK the usable height, keeping its own status bar above our controls.
broadway = target / 'broadway.js'
client = broadway.read_text()
if client.count('h = window.innerHeight;') != 2:
    raise RuntimeError('Pinned Broadway viewport code changed')
client = client.replace('h = window.innerHeight;', 'h = Math.max(1, window.innerHeight - 30); // Reserve the connection bar.')
broadway.write_text(client)
version = hashlib.sha256(broadway.read_bytes()).hexdigest()[:12]
page = re.sub(r'src="broadway.js\?v=[^"]+"', f'src="broadway.js?v={version}"', page)

if page.count('</body>') != 1:
    raise RuntimeError('Pinned HTML changed')
page = page.replace('</body>', '''<footer id="copilot-bar" style="position:fixed;bottom:0;left:0;right:0;height:30px;z-index:2147483647;display:flex;align-items:center;gap:12px;padding:0 10px;background:#23272d;color:#eee;font:12px system-ui">
<button id="connect-copilot" disabled>Connect Copilot</button>
<span id="copilot-status" role="status">Starting Inkscape. Personal Copilot stays disconnected.</span>
</footer>
</body>''')
html.write_text(page)
shutil.copyfile(repo / 'native/copilot-bridge.mjs', target / 'copilot-bridge.mjs')
shutil.copytree(repo / 'native/samples', target / 'samples', dirs_exist_ok=True)
shutil.copyfile(repo / 'vscode-extension/LICENSE', target / 'LICENSE')
shutil.copyfile(repo / 'native/THIRD-PARTY.md', target / 'THIRD-PARTY.md')
print('Integrated explicit Copilot connection and durable project storage callbacks')
