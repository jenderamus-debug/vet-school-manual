// Vet School Manual: static assets plus /api/ask (question rewriting and answers from retrieved excerpts).
// Backend order: Anthropic API if ANTHROPIC_API_KEY is set, otherwise Cloudflare Workers AI (binding "AI").
const HITS=new Map();
function limited(ip){
  const now=Date.now(),a=(HITS.get(ip)||[]).filter(t=>now-t<600000);
  a.push(now);HITS.set(ip,a);
  if(HITS.size>500)for(const[k,v]of HITS)if(!v.length||now-v[v.length-1]>600000)HITS.delete(k);
  return a.length>40;
}
const json=(o,s=200)=>new Response(JSON.stringify(o),{status:s,headers:{"content-type":"application/json","cache-control":"no-store"}});

const EXPAND=`You turn a veterinary student's question into search keywords for her own lecture notes. Reply with ONE line of 6 to 14 lowercase keywords or short phrases separated by spaces: the key clinical terms, proper medical synonyms (for example epistaxis for nosebleed), standard abbreviations and their long forms, and the main species. No punctuation other than hyphens, no explanation.`;
const ANSWER=`You help a veterinary student look things up in her own notes. Answer the question using ONLY the numbered excerpts provided, which come from her lecture notes, Anki cards and study guides. If the excerpts do not contain the answer, say her notes do not cover it and mention what they do cover that is closest. Be direct and organized. Use short bullet lines, one idea per line, and use plain medical shorthand where natural. Cite the excerpt numbers in square brackets after each point, like [2] or [1][4]. Do not use em dashes. Do not add facts that are not in the excerpts.`;

async function claude(env,system,user,max,model){
  const r=await fetch("https://api.anthropic.com/v1/messages",{method:"POST",headers:{"x-api-key":env.ANTHROPIC_API_KEY,"anthropic-version":"2023-06-01","content-type":"application/json"},
    body:JSON.stringify({model,max_tokens:max,system,messages:[{role:"user",content:user}]})});
  if(!r.ok)throw new Error("claude "+r.status+" "+(await r.text()).slice(0,200));
  const j=await r.json();return(j.content||[]).map(c=>c.text||"").join("");
}
async function workersAI(env,system,user,max,model){
  const j=await env.AI.run(model,{messages:[{role:"system",content:system},{role:"user",content:user}],max_tokens:max});
  return(j&&(j.response||j.result&&j.result.response))||"";
}
async function llm(env,system,user,max,kind){
  if(env.ANTHROPIC_API_KEY){
    const model=kind==="expand"?(env.CLAUDE_FAST_MODEL||"claude-haiku-5-5"):(env.CLAUDE_MODEL||"claude-sonnet-5-5");
    return claude(env,system,user,max,model);
  }
  if(env.AI){
    const model=kind==="expand"?(env.AI_FAST_MODEL||"@cf/meta/llama-3.1-8b-instruct"):(env.AI_MODEL||"@cf/meta/llama-3.3-70b-instruct-fp8-fast");
    return workersAI(env,system,user,max,model);
  }
  throw new Error("no model configured");
}

export default{
  async fetch(req,env){
    const url=new URL(req.url);
    if(url.pathname!=="/api/ask")return env.ASSETS.fetch(req);
    if(req.method==="GET")return json({ok:true,backend:env.ANTHROPIC_API_KEY?"claude":env.AI?"workers-ai":"none"});
    if(req.method!=="POST")return json({error:"method"},405);
    const o=req.headers.get("origin");
    if(o&&new URL(o).host!==url.host)return json({error:"origin"},403);
    if(limited(req.headers.get("cf-connecting-ip")||"x"))return json({error:"rate_limited"},429);
    let b;try{b=await req.json()}catch(e){return json({error:"bad request"},400)}
    const q=String(b.question||"").slice(0,600).trim();
    if(!q)return json({error:"empty"},400);
    try{
      if(b.mode==="expand"){
        const t=await llm(env,EXPAND,q,80,"expand");
        return json({terms:t.replace(/[^a-zA-Z0-9\- ]/g," ").replace(/\s+/g," ").trim().slice(0,300)});
      }
      const ex=(Array.isArray(b.excerpts)?b.excerpts:[]).slice(0,12);
      if(!ex.length)return json({answer:"Your notes do not seem to cover that."});
      let ctx="";ex.forEach((e,i)=>{ctx+="["+(i+1)+"] ("+String(e.title||"").slice(0,160)+")\n"+String(e.text||"").slice(0,2600)+"\n\n"});
      const a=await llm(env,ANSWER,"Excerpts:\n"+ctx+"Question: "+q,900,"answer");
      return json({answer:a.trim()});
    }catch(e){
      return json({error:"model",detail:String(e.message||e).slice(0,160)},502);
    }
  }
};
