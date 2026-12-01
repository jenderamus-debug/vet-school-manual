/* Shared meaning-based search helpers: abbreviation/lay-term expansion plus LSA vectors. */
window.Sem=(function(){
  const STOP=new Set("a an and are as at be by for from has in is it its of on or that the to was were with this these those which what when how do does if not can will may than then also into other such more most".split(" "));
  const tok=s=>(s.toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>!STOP.has(w));
  let meta=null,ab=null,T=null,vi=null,rev=null,loading=null;const D={};
  async function load(){
    if(loading)return loading;
    loading=(async()=>{
      const [m,a,tb]=await Promise.all([fetch("data/sem.meta.json").then(r=>r.json()),fetch("data/abbr.json").then(r=>r.json()),fetch("data/sem.terms.bin").then(r=>r.arrayBuffer())]);
      meta=m;ab=a;T=new Int8Array(tb);vi=new Map();m.vocab.forEach((w,i)=>vi.set(w,i));
      rev=[];for(const k in a){if(/^[a-z0-9:]{2,7}$/.test(k)&&a[k].length&&a[k][0].split(" ").length>=2)a[k].forEach(p=>rev.push([" "+p+" ",k]))}
    })().catch(e=>{loading=null;throw e});
    return loading;
  }
  /* extra query tokens from abbreviations, long forms and lay wording: Map(token -> weight) */
  function expand(q){
    const ex=new Map();if(!ab)return ex;
    const ql=" "+q.toLowerCase().replace(/[^a-z0-9: -]/g," ").replace(/\s+/g," ").trim()+" ";
    const qt=new Set(tok(q));
    const add=(txt,w)=>tok(txt).forEach(t=>{if(!qt.has(t)&&(ex.get(t)||0)<w)ex.set(t,w)});
    for(const k in ab){
      const hit=k.indexOf(" ")>=0?ql.indexOf(" "+k+" ")>=0:qt.has(k);
      if(hit)ab[k].forEach(p=>add(p,.7));
    }
    rev.forEach(([p,k])=>{if(ql.indexOf(p)>=0&&!qt.has(k))ex.set(k,.8)});
    return ex;
  }
  function vec(q,minFrac){
    if(!meta)return null;
    const K=meta.k,z=new Float32Array(K);let any=false,known=0;const tt=tok(q);
    tt.forEach(w=>{const i=vi.get(w);if(i===undefined)return;known++;any=true;const o=i*K,wt=meta.idf[i];for(let j=0;j<K;j++)z[j]+=wt*T[o+j]});
    if(!any||known/tt.length<(minFrac||.7))return null;
    let n=0;for(let j=0;j<K;j++)n+=z[j]*z[j];n=Math.sqrt(n)||1;for(let j=0;j<K;j++)z[j]/=n;return z;
  }
  async function docs(name){
    if(D[name])return D[name];
    return D[name]=fetch("data/sem."+name+".bin").then(r=>r.arrayBuffer()).then(b=>new Int8Array(b));
  }
  /* cosine of every doc with query vector z (0 for blank docs) */
  function scores(z,B){
    const K=meta.k,n=B.length/K,out=new Float32Array(n);
    for(let d=0,o=0;d<n;d++,o+=K){let s=0;for(let j=0;j<K;j++)s+=z[j]*B[o+j];out[d]=s/127}
    return out;
  }
  /* reciprocal-rank blend of a keyword ranking (array of doc ids, best first) and semantic scores */
  function blend(kw,sc,opts){
    opts=opts||{};const w=opts.w===undefined?.45:opts.w,minc=opts.min||.55,top=opts.top||40;
    const idx=[];for(let i=0;i<sc.length;i++)if(sc[i]>=minc&&(!opts.ok||opts.ok(i)))idx.push(i);
    idx.sort((a,b)=>sc[b]-sc[a]);
    const s=new Map();
    kw.forEach((d,r)=>s.set(d,(s.get(d)||0)+1/(60+r)));
    idx.slice(0,top).forEach((d,r)=>s.set(d,(s.get(d)||0)+w/(60+r)));
    return [...s.entries()].sort((a,b)=>b[1]-a[1]).map(x=>x[0]);
  }
  return{load,expand,vec,docs,scores,blend,tok};
})();
