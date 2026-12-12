"""Native app entry pages. Usage: import render_entry for personal static launch pages."""
from html import escape


ENTRY_SCRIPT = ''''use strict';
const entry = document.querySelector('[data-editor-url]');
const assistant = document.getElementById('open-assistant');
if (assistant) assistant.addEventListener('click', (event) => {
  event.preventDefault();
  window.open(assistant.href, '_blank', 'popup,width=440,height=720,resizable=yes,scrollbars=yes,noopener,noreferrer');
});
if (entry && entry.dataset.autoOpen === 'true') window.location.replace(entry.dataset.editorUrl);
'''


def render_entry(name, editor, *, resume=None, assistant=None, repository=None, manual=False):
    app, target = escape(name, quote=True), escape(editor, quote=True)
    resume_link = f'<a href="{escape(resume, quote=True)}" target="_blank" rel="noopener noreferrer">Start / resume session</a>' if resume else ''
    assistant_link = f'<a id="open-assistant" href="{escape(assistant, quote=True)}" target="_blank" rel="noopener noreferrer">Open Copilot window</a>' if assistant else ''
    repository_link = f'<a href="{escape(repository, quote=True)}">Repository &amp; setup</a>' if repository else ''
    automatic = 'false' if manual else 'true'
    status = f'Open {app}' if manual else f'Opening {app}…'
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"><meta name="referrer" content="no-referrer"><meta name="description" content="Open the native {app} browser editor."><title>{app}</title><style>
:root{{font:14px/1.5 system-ui,sans-serif;color-scheme:dark;background:#252525;color:#ddd}}*{{box-sizing:border-box}}body{{margin:0;min-height:100dvh;display:grid;place-items:center}}main{{width:min(440px,100%);padding:28px}}h1{{font-size:18px;font-weight:500;margin:0 0 12px}}p{{color:#aaa;margin:12px 0}}nav{{display:flex;gap:12px;flex-wrap:wrap}}a{{color:#ddd;text-underline-offset:3px}}.open{{display:inline-block;padding:8px 14px;background:#494949;border:1px solid #777;border-radius:4px;text-decoration:none;margin:0 0 16px}}a:focus-visible{{outline:2px solid #8db9ff;outline-offset:4px}}small{{font-size:12px}}
</style><script src="./entry.js" defer></script></head><body><main data-editor-url="{target}" data-auto-open="{automatic}"><h1>{status}</h1><a class="open" href="{target}">Open {app}</a><nav>{resume_link}{assistant_link}{repository_link}<a href="./start.html">Connection help</a></nav><p>The application opens directly with its native interface.</p><p><small>If the editor is unavailable, start its session, wait for it to connect, then open the app again. Copilot uses its own sign-in and opens only when requested.</small></p></main></body></html>
'''
