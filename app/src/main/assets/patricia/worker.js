importScripts('core.js');
let P=null,q=[];
const base=self.location.href.replace(/[^/]*$/,'');
async function boot(){
 const simd=WebAssembly.validate(new Uint8Array([0,97,115,109,1,0,0,0,1,5,1,96,0,1,123,3,2,1,0,10,10,1,8,0,65,0,253,15,253,98,11]));
 const [w,n,j]=await Promise.all([fetch(base+(simd?'patricia-simd.wasm':'patricia.wasm')).then(r=>r.arrayBuffer()),fetch(base+'nets.bin').then(r=>r.arrayBuffer()),fetch(base+'nets.json').then(r=>r.json())]);
 P=await createPatricia(new Uint8Array(w),new Uint8Array(n),j.stride,l=>postMessage(l));
 postMessage('patricia ready');
 for(const c of q)P.cmd(c);q=[];
}
onmessage=e=>{const c=String(e.data);if(P)P.cmd(c);else q.push(c)};
boot().catch(e=>postMessage('error '+(e&&e.message||e)));
