// Usage: node native/tests/import.test.mjs
import assert from 'node:assert/strict';
import {webcrypto} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {createInkscapeAdapter} from '../copilot-bridge.mjs';
const image=new Uint8Array(await readFile(new URL('../samples/public-duck.jpg',import.meta.url)));
let files=new Map(),heap=new Uint8Array(1000),actions=[];
const module={HEAPU8:heap,_malloc:()=>0,_free:()=>{},FS:{writeFile:(p,b)=>files.set(p,b),readFile:p=>files.get(p),stat:p=>{if(!files.has(p))throw Object.assign(Error('missing'),{code:'ENOENT'});return{};},unlink:p=>files.delete(p)},_inkscape_run_actions:()=>{
 const s=new TextDecoder().decode(heap.subarray(0,heap.indexOf(0)));actions.push(s);
 if(s.startsWith('export-filename:'))files.set(s.slice(16).split(';')[0],new TextEncoder().encode('<svg/>'));
}};
class Parser{parseFromString(){return {querySelector:()=>null,querySelectorAll:()=>[],documentElement:{getAttribute:n=>n==='width'?'1024':n==='height'?'693':'0 0 1024 693'}};}}
const win={crypto:webcrypto,btoa:s=>Buffer.from(s,'binary').toString('base64'),DOMParser:Parser};
const make=fetchImage=>createInkscapeAdapter({win,doc:{},module,ready:Promise.resolve(),sync:async()=>{},setCurrent:()=>{},fetchImage});
const adapter=make(async(url,options)=>{assert(url.href.endsWith('/native/samples/public-duck.jpg'));assert.equal(options.credentials,'omit');assert.equal(options.redirect,'error');return new Response(image);});
const r=await adapter.request('import',{name:'public-duck.jpg'});
const svg=files.get('/tmp/copilot-public-photo.svg');assert(svg.includes('id="Public_Duck_Photo"'));
assert.deepEqual(new Uint8Array(Buffer.from(svg.match(/base64,([^"\s]+)/)[1],'base64')),image);
assert.equal(r.document.width,'1024');assert.equal(r.bytes,image.length);assert(actions.includes('file-open:/tmp/copilot-public-photo.svg'));
await assert.rejects(adapter.request('import',{name:'../secret'}),/Unknown public sample/);
const count=actions.length;
await assert.rejects(make(async()=>new Response(new Uint8Array([1,2,3]))).request('import',{name:'public-duck.jpg'}),/checksum mismatch/);
assert.equal(actions.length,count);
console.log('PASS: exact JPEG embedded without model transcription; checksum mismatch blocks native import');
