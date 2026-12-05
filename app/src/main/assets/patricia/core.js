// Menjalankan Patricia (WASM) dengan WASI mini. Dipakai di Web Worker maupun Node.
(function(root){
async function createPatricia(wasmBytes,netsBytes,stride,onLine){
 const mod=await WebAssembly.compile(wasmBytes);let mem=null,acc='';
 const dec=new TextDecoder(),enc=new TextEncoder(),now=()=>typeof performance!=='undefined'?performance.now():Date.now();
 const flush=()=>{let i;while((i=acc.indexOf('\n'))>=0){const l=acc.slice(0,i).replace(/\r$/,'');acc=acc.slice(i+1);if(l)onLine(l)}};
 const dv=()=>new DataView(mem.buffer);
 const W={
  args_sizes_get:(a,b)=>{const v=dv();v.setUint32(a,0,true);v.setUint32(b,0,true);return 0},args_get:()=>0,
  environ_sizes_get:(a,b)=>{const v=dv();v.setUint32(a,0,true);v.setUint32(b,0,true);return 0},environ_get:()=>0,
  clock_time_get:(id,pr,out)=>{const ns=BigInt(Math.round((id==0?Date.now():now())*1e6));dv().setBigUint64(out,ns,true);return 0},
  clock_res_get:(id,out)=>{dv().setBigUint64(out,1000n,true);return 0},
  fd_write:(fd,iov,n,nw)=>{const v=dv();let t=0;for(let i=0;i<n;i++){const p=v.getUint32(iov+i*8,true),l=v.getUint32(iov+i*8+4,true);if(fd==1||fd==2)acc+=dec.decode(new Uint8Array(mem.buffer,p,l),{stream:true});t+=l}v.setUint32(nw,t,true);flush();return 0},
  fd_read:(fd,iov,n,nr)=>{dv().setUint32(nr,0,true);return 0},
  fd_close:()=>0,fd_seek:()=>70,fd_sync:()=>0,
  fd_fdstat_get:(fd,out)=>{if(fd>2)return 8;const v=dv();v.setUint8(out,2);v.setUint16(out+2,0,true);v.setBigUint64(out+8,0xffffffffn,true);v.setBigUint64(out+16,0xffffffffn,true);return 0},
  fd_fdstat_set_flags:()=>0,fd_prestat_get:()=>8,fd_prestat_dir_name:()=>8,
  random_get:(p,l)=>{const u=new Uint8Array(mem.buffer,p,l);for(let i=0;i<l;i++)u[i]=Math.random()*256;return 0},
  sched_yield:()=>0,proc_exit:c=>{throw new Error('proc_exit '+c)}
 };
 const imp={wasi_snapshot_preview1:{}};
 for(const i of WebAssembly.Module.imports(mod))if(i.module=='wasi_snapshot_preview1')imp.wasi_snapshot_preview1[i.name]=W[i.name]||(()=>52);
 const inst=await WebAssembly.instantiate(mod,imp),x=inst.exports;mem=x.memory;
 if(x._initialize)x._initialize();
 const p=x.pat_nets_alloc(netsBytes.length);new Uint8Array(x.memory.buffer,p,netsBytes.length).set(netsBytes);x.pat_nets_set(stride);
 x.pat_init();flush();
 return{cmd(s){const b=enc.encode(s),bp=x.pat_buf(),m=new Uint8Array(x.memory.buffer,bp,16384),n=Math.min(b.length,16383);m.set(b.subarray(0,n));m[n]=0;x.pat_cmd();flush()}}
}
root.createPatricia=createPatricia;
})(typeof self!=='undefined'?self:globalThis);
