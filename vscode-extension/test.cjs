// Usage: node vscode-extension/test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const crypto = require('node:crypto').webcrypto;
let open, disposed, receive, html, createCount = 0, revealCount = 0;
const tools = new Map(), commands = [], sent = [];
class Part { constructor(value) { this.value = value; } }
class Markdown { constructor() { this.value = ''; } appendText(text) { this.value += text; return this; } appendCodeblock(text) { this.code = text; return this; } }
const vscode = {
  ViewColumn: { One: 1 },
  LanguageModelTextPart: Part, LanguageModelToolResult: Part,
  LanguageModelDataPart: { image: (bytes, mime) => ({ bytes, mime }) }, MarkdownString: Markdown,
  lm: { registerTool: (name, tool) => { tools.set(name, tool); return {}; } },
  commands: {
    registerCommand: (_id, callback) => { open = callback; return {}; },
    executeCommand: async (...args) => commands.push(args),
  },
  window: {
    createWebviewPanel: (_type, _title, _column, options) => {
      assert.equal(options.enableScripts, true); assert.equal(options.localResourceRoots.length, 0); createCount++;
      return { reveal: () => revealCount++, onDidDispose: callback => { disposed = callback; }, dispose: () => disposed(),
        webview: { set html(value) { html = value; }, postMessage: async message => { sent.push(message); return true; },
          onDidReceiveMessage: handler => { receive = handler; return {}; } } };
    },
    showErrorMessage: value => { throw new Error(value); },
  },
};
const extension = { exports: {} };
vm.runInNewContext(fs.readFileSync(`${__dirname}/extension.js`, 'utf8'), {
  require: name => { assert.equal(name, 'vscode'); return vscode; }, exports: extension.exports,
  crypto, setTimeout, clearTimeout, atob,
});
extension.exports.activate({ subscriptions: [] });
open(); open(); assert.equal(createCount, 1); assert.equal(revealCount, 1);
assert.equal(tools.size, 7);
const manifest=JSON.parse(fs.readFileSync(`${__dirname}/package.json`));
for(const name of ['browser_inkscape_save','browser_inkscape_open']) {
 const pattern=manifest.contributes.languageModelTools.find(t=>t.name===name).inputSchema.properties.name.pattern;
 assert(new RegExp(pattern).test('photo-test.svg')); assert(!new RegExp(pattern).test('photo-test.blend'));
}
const script = html.match(/<script nonce="[^"]+">([\s\S]*?)<\/script>/)[1];
const channel = script.match(/const channel = '([^']+)'/)[1];
const forwarded = [], childMessages = [], source = { postMessage: (...args) => childMessages.push(args) };
const elements = { inkscape: { contentWindow: source }, status: {}, copilot: {} };
let windowReceive;
vm.runInNewContext(script, {
  document: { getElementById: id => elements[id] }, window: { addEventListener: (_type, handler) => { windowReceive = handler; } },
  acquireVsCodeApi: () => ({ postMessage: message => forwarded.push(message) }),
});
assert.equal(elements.inkscape.src, 'https://bgrubbs1.github.io/inkscape/native/?editor=0.1.0');
elements.inkscape.onload(); assert.equal(childMessages[0][1], 'https://bgrubbs1.github.io');
const event = { origin: 'https://bgrubbs1.github.io', source, data: { type: 'inkscape-bridge-connection', channel, connected: true } };
windowReceive({ ...event, origin: 'https://other.test' });
windowReceive({ ...event, source: {} });
windowReceive({ ...event, data: { ...event.data, channel: 'wrong' } });
assert.equal(forwarded.length, 0);
windowReceive(event); assert.equal(forwarded.length, 1);
windowReceive({ ...event, data: { type: 'inkscape-bridge-ready' } });
assert.equal(childMessages.at(-1)[0].type, 'inkscape-bridge-hello');
windowReceive({ data: { type: 'inkscape-call', channel, id: 'test' }, source: null });
assert.equal(childMessages.length, 3);
(async () => {
  const inspect = tools.get('browser_inkscape_inspect');
  await assert.rejects(inspect.invoke({ input: {} }), /Connect Copilot/);
  await receive({ type: 'inkscape-bridge-connection', channel: 'wrong', connected: true });
  await assert.rejects(inspect.invoke({ input: {} }), /Connect Copilot/);
  await receive(event.data);
  const resultPromise = inspect.invoke({ input: {} });
  const call = sent.at(-1); assert.equal(call.operation, 'inspect');
  await receive({ type: 'inkscape-response', channel, id: call.id, ok: true, result: { objects: ['Cube'] } });
  const result = await resultPromise; assert.equal(JSON.parse(result.value[0].value).objects[0], 'Cube');
  const screenshotPromise = tools.get('browser_inkscape_view').invoke({ input: {} });
  await receive({ type: 'inkscape-response', channel, id: sent.at(-1).id, ok: true, result: { image: 'iVBORw==' } });
  const imageResult = await screenshotPromise; assert.equal(imageResult.value[0].mime, 'image/png');
  assert.deepEqual([...imageResult.value[0].bytes], [137,80,78,71]);
  const confirmation = tools.get('browser_inkscape_actions').prepareInvocation({ input: { actions: 'select-all' } });
  assert.equal(confirmation.confirmationMessages.message.code, 'select-all');
  const waiting = inspect.invoke({ input: {} }); disposed(); await assert.rejects(waiting, /closed/);
  await receive({ type: 'show-copilot' }); assert(commands.some(args => args[0] === 'workbench.action.chat.open'));
  open(); assert.equal(createCount, 2);
  extension.exports.deactivate();
  console.log('PASS: seven official tools, origin/channel checks, request/results, images, confirmation, disconnect and Chat');
})().catch(error => { console.error(error); process.exitCode = 1; });
