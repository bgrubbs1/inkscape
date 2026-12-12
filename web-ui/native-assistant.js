'use strict';
(() => {
  if (document.getElementById('native-assistant-launcher')) return;
  const source = new URL(document.currentScript.src);
  const launcher = document.createElement('button');
  launcher.id = 'native-assistant-launcher';
  launcher.type = 'button';
  launcher.textContent = 'Copilot';
  launcher.setAttribute('aria-expanded', 'false');
  launcher.setAttribute('aria-controls', 'native-assistant-panel');
  launcher.setAttribute('aria-label', 'Open assistant panel');
  const panel = document.createElement('section');
  panel.id = 'native-assistant-panel';
  panel.hidden = true;
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-label', 'Connected assistant');
  const header = document.createElement('header');
  const heading = document.createElement('h2');
  heading.textContent = 'Copilot';
  const close = document.createElement('button');
  close.id = 'native-assistant-close';
  close.type = 'button';
  close.textContent = '×';
  close.setAttribute('aria-label', 'Close assistant panel');
  header.append(heading, close);
  const body = document.createElement('div');
  body.className = 'native-assistant-body';
  const description = document.createElement('p');
  description.textContent = 'Open your connected Copilot workspace in a small window beside the editor.';
  const open = document.createElement('a');
  open.className = 'native-assistant-open';
  open.textContent = 'Open Copilot window';
  open.target = '_blank';
  open.rel = 'noopener noreferrer';
  const fallback = document.createElement('a');
  fallback.textContent = 'Open in a regular tab';
  fallback.target = '_blank';
  fallback.rel = 'noopener noreferrer';
  const note = document.createElement('p');
  note.className = 'native-assistant-note';
  note.textContent = 'Uses the official client and its sign-in. No message is sent automatically.';
  body.append(description, open, fallback, note);
  panel.append(header, body);
  document.body.append(launcher, panel);

  function safeAssistantURL(value) {
    if (typeof value !== 'string' || !value || /[\s\\?#]/.test(value)) return null;
    try {
      const url = new URL(value);
      const local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname);
      if (url.username || url.password || (url.protocol !== 'https:' && !(local && url.protocol === 'http:'))) return null;
      return url.href;
    } catch (_) { return null; }
  }
  const match = location.hostname.match(/^([a-z0-9-]+)-3000\.app\.github\.dev$/);
  let endpoint = match ? `https://${match[1]}.github.dev/` : null;
  let configured = false;
  let loading = null;
  function applyEndpoint() {
    if (endpoint) {
      open.href = endpoint;
      fallback.href = endpoint;
      open.hidden = fallback.hidden = false;
      description.textContent = configured ? 'Open your configured assistant beside the editor.' : 'Open your connected Copilot workspace in a small window beside the editor.';
    } else {
      open.hidden = fallback.hidden = true;
      description.textContent = 'An assistant has not been connected to this deployment. The editor works normally.';
    }
  }
  function closePanel() {
    panel.hidden = true;
    launcher.setAttribute('aria-expanded', 'false');
    launcher.focus();
  }
  launcher.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    launcher.setAttribute('aria-expanded', String(!panel.hidden));
    applyEndpoint();
    if (!panel.hidden) close.focus();
    if (!loading) loading = fetch(new URL('native-assistant.json', source), {credentials: 'same-origin'})
      .then(response => response.ok ? response.json() : {})
      .then(config => {
        const custom = safeAssistantURL(config.assistant_url);
        if (custom) {
          endpoint = custom;
          configured = true;
          heading.textContent = launcher.textContent = 'Assistant';
          open.textContent = 'Open assistant window';
        }
        applyEndpoint();
      }).catch(() => applyEndpoint());
  });
  close.addEventListener('click', closePanel);
  // The streaming client can move keyboard focus to its hidden input. Handle
  // this one panel shortcut before the native keyboard capture sees it.
  window.addEventListener('keydown', event => {
    if (!panel.hidden && event.key === 'Escape') {
      event.preventDefault();
      event.stopImmediatePropagation();
      closePanel();
    }
  }, true);
  launcher.addEventListener('keydown', event => event.stopPropagation());
  launcher.addEventListener('keyup', event => event.stopPropagation());
  panel.addEventListener('keydown', event => {
    event.stopPropagation();
    if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closePanel(); }
  });
  panel.addEventListener('keyup', event => event.stopPropagation());
  open.addEventListener('click', event => {
    if (!endpoint) return;
    event.preventDefault();
    window.open(endpoint, '_blank', 'popup,width=440,height=720,resizable=yes,scrollbars=yes,noopener,noreferrer');
  });
})();
