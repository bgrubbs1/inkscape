// Usage: installInkscapeBridge(window, document).start(adapter) after native startup.
const EDITOR_ORIGIN = /^https:\/\/[a-z0-9]+\.assets\.github\.dev$/;
const ID = /^[a-f0-9-]{36}$/;
const OPS = new Set(['inspect', 'screenshot', 'actions', 'svg', 'projects', 'save', 'open', 'import']);

export function installInkscapeBridge(win, doc) {
  const button = doc.getElementById('connect-copilot');
  const status = doc.getElementById('copilot-status');
  let adapter, peer, connected = false, halted = false, queued = 0;
  let serial = Promise.resolve();
  const send = data => peer && win.parent.postMessage({...data, channel: peer.channel}, peer.origin);
  const connection = () => send({type:'inkscape-bridge-connection', connected:connected && !!adapter && !halted});
  const announce = () => {
    if (win.parent !== win) win.parent.postMessage({type:'inkscape-bridge-ready'}, '*');
  };
  button.onclick = () => {
    if (!adapter || !peer || halted) return;
    connected = !connected;
    button.textContent = connected ? 'Disconnect Copilot' : 'Connect Copilot';
    status.textContent = connected ? 'Personal Copilot can use approved document tools.' : 'Copilot disconnected.';
    connection();
  };
  win.addEventListener('message', event => {
    const message = event.data;
    if (event.source !== win.parent || !EDITOR_ORIGIN.test(event.origin)) return;
    if (message?.type === 'inkscape-bridge-hello' && typeof message.channel === 'string' && ID.test(message.channel)) {
      if (peer && (peer.origin !== event.origin || peer.channel !== message.channel)) return;
      peer = {origin:event.origin, channel:message.channel};
      button.disabled = !adapter || halted;
      connection();
      return;
    }
    if (!peer || event.origin !== peer.origin || message?.channel !== peer.channel || message.type !== 'inkscape-call' || !ID.test(message.id || '')) return;
    if (queued >= 8) { send({type:'inkscape-response',id:message.id,ok:false,error:'Too many queued requests.'}); return; }
    queued++;
    const run = async () => {
      let timer;
      try {
        if (!connected || !adapter || halted) throw Error('Launch browser Inkscape and choose Connect Copilot first.');
        if (!OPS.has(message.operation)) throw Error('Unknown Inkscape operation.');
        if (JSON.stringify(message.input || {}).length > 220000) throw Error('Tool input is too large.');
        const result = await Promise.race([
          adapter.request(message.operation, message.input || {}),
          new Promise((_, reject) => {timer = setTimeout(() => {
            halted = true; connected = false; button.disabled = true;
            status.textContent = 'Inkscape timed out. Reload before retrying; an operation may still finish.';
            connection(); reject(Error(status.textContent));
          }, 45000);}),
        ]);
        if (connected) send({type:'inkscape-response',id:message.id,ok:true,result});
      } catch (error) {send({type:'inkscape-response',id:message.id,ok:false,error:String(error.message)});}
      finally {clearTimeout(timer); queued--;}
    };
    serial = serial.then(run, run);
  });
  announce();
  return {start(runtime) {adapter = runtime; button.disabled = !peer; status.textContent = 'Choose Connect Copilot to enable document tools.'; announce(); connection();}};
}

const PROJECTS = '/home/web_user/documents';
const NAME = /^[A-Za-z0-9][A-Za-z0-9 _.-]{0,79}\.svg$/;
export function projectPath(name) {
  if (typeof name !== 'string' || !NAME.test(name)) throw Error('Use an SVG file name without folders, at most 84 characters.');
  return `${PROJECTS}/${name}`;
}

export function validateActions(actions) {
  if (typeof actions !== 'string' || !actions.length || actions.length > 16000) throw Error('Actions must contain 1 to 16000 characters.');
  for (const action of actions.split(';')) {
    const name = action.split(':', 1)[0].trim();
    if (!/^[a-z][a-z0-9-]*$/.test(name) || /^(file-|export-|document-(save|open|close|new|revert)|quit$|extension-|shell$)/.test(name)) throw Error('File, export and application-lifecycle actions use separate tools.');
    if (/[\x00-\x1f]/.test(action)) throw Error('Action control characters are not supported.');
  }
  return actions;
}

export function validateSVG(svg, Parser) {
  if (typeof svg !== 'string' || !svg.length || svg.length > 200000) throw Error('SVG must contain 1 to 200000 characters.');
  if (/<!DOCTYPE|<!ENTITY/i.test(svg)) throw Error('SVG document types and entities are not supported.');
  const tree = new Parser().parseFromString(svg, 'image/svg+xml');
  if (tree.querySelector('parsererror') || tree.documentElement.localName !== 'svg' || tree.documentElement.namespaceURI !== 'http://www.w3.org/2000/svg') throw Error('Provide a valid SVG document.');
  for (const node of tree.querySelectorAll('*')) {
    if (['script', 'foreignobject', 'iframe', 'object', 'embed', 'link'].includes(node.localName.toLowerCase())) throw Error('Executable or external SVG content is not supported.');
    for (const attr of node.attributes) {
      if (/^on/i.test(attr.localName)) throw Error('SVG event handlers are not supported.');
      if (attr.localName === 'href' && !/^#/.test(attr.value) && !/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(attr.value)) throw Error('Embed images in SVG; external references are not supported.');
      if (attr.localName === 'base') throw Error('SVG base URLs are not supported.');
      if (/\\|@import|expression\s*\(/i.test(attr.value)) throw Error('Escaped or external SVG style content is not supported.');
      if (/url\s*\(/i.test(attr.value.replace(/url\(\s*['"]?#[A-Za-z0-9_.:-]+['"]?\s*\)/gi, ''))) throw Error('SVG paint references must point inside the document.');
    }
    if (node.localName === 'style' && /\\|@import|url\s*\(|expression\s*\(/i.test(node.textContent)) throw Error('Use inline styles and internal paint references.');
  }
  return tree;
}

export function createInkscapeAdapter({win, doc, module:m, ready, sync, setCurrent, fetchImage = (...args) => win.fetch(...args)}) {
  let capturing = 0;
  const originalExport = win.__on_wasm_export;
  win.__on_wasm_export = name => {if (!capturing) originalExport?.(name);};
  const exists = file => {try {m.FS.stat(file); return true;} catch(error) {if (error.errno === 44 || error.code === 'ENOENT') return false; throw error;}};
  function actions(text) {
    const bytes = new TextEncoder().encode(text);
    const ptr = m._malloc(bytes.length + 1);
    try {m.HEAPU8.set(bytes, ptr); m.HEAPU8[ptr + bytes.length] = 0; m._inkscape_run_actions(ptr);}
    finally {m._free(ptr);}
  }
  async function exportSVG() {
    const file = `/tmp/copilot-export-${win.crypto.randomUUID()}.svg`;
    capturing++;
    try {actions(`export-filename:${file};export-do`); return m.FS.readFile(file);}
    finally {capturing--;if (exists(file)) m.FS.unlink(file);}
  }
  async function snapshot() {
    const bytes = await exportSVG();
    const tree = new win.DOMParser().parseFromString(new TextDecoder().decode(bytes), 'image/svg+xml');
    if (tree.querySelector('parsererror')) throw Error('Inkscape did not export a valid document.');
    const nodes = [...tree.querySelectorAll('*')];
    const result = {version:'1.4.4', width:tree.documentElement.getAttribute('width'), height:tree.documentElement.getAttribute('height'), viewBox:tree.documentElement.getAttribute('viewBox'), elementCount:nodes.length,truncated:nodes.length>200,elements:nodes.slice(0,200).map(node => ({tag:node.localName,attributes:Object.fromEntries([...node.attributes].slice(0,24).map(attr => [attr.name,/^data:/i.test(attr.value)?'[embedded data]':attr.value.slice(0,800)])),...(node.localName === 'text' ? {text:node.textContent.slice(0,1000)} : {})}))};
    while (JSON.stringify(result).length > 200000) {result.elements.pop();result.truncated=true;}
    return result;
  }
  async function fileResult(file) {
    const bytes = m.FS.readFile(file);
    const sha256 = [...new Uint8Array(await win.crypto.subtle.digest('SHA-256', bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
    return {name:file.split('/').pop(),bytes:bytes.length,sha256};
  }
  function screenshot() {
    const canvas = doc.createElement('canvas');
    const ratio = Math.min(1,1280/win.innerWidth,900/win.innerHeight);
    canvas.width = Math.max(1,Math.round(win.innerWidth*ratio));canvas.height = Math.max(1,Math.round(win.innerHeight*ratio));
    const context = canvas.getContext('2d');context.fillStyle='#202020';context.fillRect(0,0,canvas.width,canvas.height);
    let count = 0;
    for (const source of doc.querySelectorAll('canvas')) {
      const rect = source.getBoundingClientRect();
      if (rect.width && rect.height && source.width && source.height && win.getComputedStyle(source).visibility !== 'hidden') {
        context.drawImage(source,rect.x*ratio,rect.y*ratio,rect.width*ratio,rect.height*ratio);count++;
      }
    }
    if (!count) throw Error('No native Inkscape canvas is available.');
    const image = canvas.toDataURL('image/png').split(',')[1];
    if (image.length > 2800000) throw Error('The viewport image is too large.');
    return {image,width:canvas.width,height:canvas.height};
  }
  return {async request(operation,input) {
    await ready;
    if (operation === 'import') {
      if(input.name!=='public-duck.jpg')throw Error('Unknown public sample.');
      const response=await fetchImage(new URL('./samples/public-duck.jpg',import.meta.url),{credentials:'omit',redirect:'error',signal:AbortSignal.timeout(20000)});
      if(!response.ok)throw Error('Public sample download failed: '+response.status);
      const bytes=new Uint8Array(await response.arrayBuffer());
      const sha256=[...new Uint8Array(await win.crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
      if(sha256!=='d5a4bf466265ad6abed79a622bb2db634920250bfcd647c3e0aa26f82e2af423')throw Error('Public sample checksum mismatch.');
      let binary='';for(const value of bytes)binary+=String.fromCharCode(value);
      const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="693" viewBox="0 0 1024 693"><image id="Public_Duck_Photo" width="1024" height="693" href="data:image/jpeg;base64,${win.btoa(binary)}"/></svg>`;
      const file='/tmp/copilot-public-photo.svg';m.FS.writeFile(file,svg);actions(`file-open:${file}`);setCurrent(null,false);
      return {name:input.name,bytes:bytes.length,sha256,document:await snapshot()};
    }
    if (operation === 'inspect') return snapshot();
    if (operation === 'screenshot') return screenshot();
    if (operation === 'projects') return {projects:m.FS.readdir(PROJECTS).filter(name => NAME.test(name)).slice(0,200).map(name=>({name,bytes:m.FS.stat(projectPath(name)).size}))};
    if (operation === 'actions') {actions(validateActions(input.actions)); return snapshot();}
    if (operation === 'svg') {
      validateSVG(input.svg,win.DOMParser);
      const file = '/tmp/copilot-input.svg';m.FS.writeFile(file,input.svg);actions(`file-open:${file}`);setCurrent(null,false);return snapshot();
    }
    if (operation === 'save') {
      const file = projectPath(input.name);
      if (exists(file) && input.overwrite !== true) throw Error('Project already exists; choose another name or explicitly enable overwrite.');
      const bytes = await exportSVG();
      m.FS.writeFile(`${file}.pending`,bytes);m.FS.rename(`${file}.pending`,file);
      await sync();setCurrent(file,false);return fileResult(file);
    }
    if (operation === 'open') {
      const file = projectPath(input.name);if (!exists(file)) throw Error('Saved project was not found.');
      actions(`file-open:${file}`);setCurrent(file,true);return {...await fileResult(file),document:await snapshot()};
    }
    throw Error('Unknown Inkscape operation.');
  }};
}
