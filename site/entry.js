'use strict';
const entry = document.querySelector('[data-editor-url]');
const assistant = document.getElementById('open-assistant');
if (assistant) assistant.addEventListener('click', (event) => {
  event.preventDefault();
  window.open(assistant.href, '_blank', 'popup,width=440,height=720,resizable=yes,scrollbars=yes,noopener,noreferrer');
});
if (entry && entry.dataset.autoOpen === 'true') window.location.replace(entry.dataset.editorUrl);
