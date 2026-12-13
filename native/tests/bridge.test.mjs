// Usage: node native/tests/bridge.test.mjs
import assert from 'node:assert/strict';
import {webcrypto} from 'node:crypto';
import {installInkscapeBridge,projectPath,validateActions,validateSVG,createInkscapeAdapter} from '../copilot-bridge.mjs';
const settle = () => new Promise(resolve => setImmediate(resolve));
for (const name of ['../test.svg','/test.svg','test;quit.svg','test.svg\n','.hidden.svg','test.png']) assert.throws(()=>projectPath(name));
assert.equal(projectPath('Test 1.svg'),'/home/web_user/documents/Test 1.svg');
assert.equal(validateActions('select-by-id:rect1;object-set-property:fill,#ef3322'),'select-by-id:rect1;object-set-property:fill,#ef3322');
for (const actions of ['file-open:/tmp/a','export-filename:evil','document-save','quit','select-all\n','select-all;']) assert.throws(()=>validateActions(actions));
assert.throws(()=>validateSVG('<!DOCTYPE svg><svg/>',class {}),/document types/);

const messages=[];let receive;
const parent={postMessage:(message,origin)=>messages.push({message,origin})};
const controls={'connect-copilot':{disabled:true},'copilot-status':{}};
const win={parent,addEventListener:(_,handler)=>{receive=handler;}};
const bridge=installInkscapeBridge(win,{getElementById:id=>controls[id]});
const channel=webcrypto.randomUUID(),origin='https://abc123.assets.github.dev';
const event=(data,extra={})=>({source:parent,origin,data,...extra});
receive(event({type:'inkscape-bridge-hello',channel},{origin:'https://foreign.test'}));
assert.equal(messages.length,1);
receive(event({type:'inkscape-bridge-hello',channel}));
assert.equal(controls['connect-copilot'].disabled,true);
let calls=0;
bridge.start({request:async()=>{calls++;return {elements:[{tag:'rect'}]};}});
assert.equal(controls['connect-copilot'].disabled,false);
const call={type:'inkscape-call',channel,id:webcrypto.randomUUID(),operation:'inspect',input:{}};
receive(event(call));await settle();assert.equal(calls,0);assert.equal(messages.at(-1).message.ok,false);
controls['connect-copilot'].onclick();assert.equal(messages.at(-1).message.connected,true);
receive(event({...call,channel:webcrypto.randomUUID()}));await settle();assert.equal(calls,0);
receive(event(call,{source:{}}));await settle();assert.equal(calls,0);
receive(event(call));await settle();assert.equal(calls,1);assert.equal(messages.at(-1).message.result.elements[0].tag,'rect');
controls['connect-copilot'].onclick();receive(event({...call,id:webcrypto.randomUUID()}));await settle();assert.equal(calls,1);

// Export must create a fresh temporary output: failed native exports cannot
// report an old project as a successful save or overwrite the old project.
const files=new Map([['/home/web_user/documents/Keep.svg',new TextEncoder().encode('original')]]);
let heap=new Uint8Array(20000),failExport=false,exports=0,syncs=0;
const missing=()=>Object.assign(Error('missing'),{code:'ENOENT'});
const module={HEAPU8:heap,_malloc:()=>0,_free:()=>{},FS:{
  stat:file=>{if(!files.has(file))throw missing();return {size:files.get(file).length};},
  readFile:file=>{if(!files.has(file))throw missing();return files.get(file);},
  writeFile:(file,bytes)=>files.set(file,bytes),unlink:file=>files.delete(file),
  rename:(a,b)=>{files.set(b,files.get(a));files.delete(a);},
  readdir:()=>['Keep.svg'],
},_inkscape_run_actions:ptr=>{
  exports++;if(failExport)return;
  const text=new TextDecoder().decode(heap.subarray(ptr,heap.indexOf(0,ptr)));
  const file=text.match(/^export-filename:([^;]+);export-do$/)[1];
  files.set(file,new TextEncoder().encode('<svg xmlns="http://www.w3.org/2000/svg"/>'));
}};
const adapter=createInkscapeAdapter({win:{crypto:webcrypto},doc:{},module,ready:Promise.resolve(),sync:async()=>{syncs++;},setCurrent:()=>{}});
await assert.rejects(adapter.request('save',{name:'Keep.svg'}),/already exists/);assert.equal(exports,0);
const saved=await adapter.request('save',{name:'Keep.svg',overwrite:true});assert.equal(saved.bytes,41);assert.equal(syncs,1);
assert.equal([...files.keys()].filter(k=>k.startsWith('/tmp/')).length,0);
const previous=files.get('/home/web_user/documents/Keep.svg');failExport=true;
await assert.rejects(adapter.request('save',{name:'Keep.svg',overwrite:true}),/missing/);
assert.equal(files.get('/home/web_user/documents/Keep.svg'),previous);assert.equal(syncs,1);
console.log('PASS: explicit connection, origin/source/channel checks, disconnect, paths/actions, overwrite guard and fresh native exports');
