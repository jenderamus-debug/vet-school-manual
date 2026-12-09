/* Shared page behavior: phone header hides while scrolling down, back-to-top button. */
(()=>{
  const hd=document.querySelector("header");if(!hd)return;
  const phone=matchMedia("(max-width:860px)");
  const top=document.createElement("button");
  top.id="totop";top.type="button";top.setAttribute("aria-label","Back to top");
  top.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 15l6-6 6 6"/></svg>';
  top.onclick=()=>window.scrollTo({top:0,behavior:"smooth"});
  document.body.appendChild(top);
  let lastY=window.scrollY,acc=0,ticking=false;
  function upd(){
    ticking=false;
    const b=document.body;if(b.classList.contains("nav-open")){lastY=window.scrollY;return}
    const y=Math.max(0,window.scrollY),dy=y-lastY;lastY=y;
    top.classList.toggle("on",y>900);
    secUpd();
    const typing=hd.contains(document.activeElement)&&/INPUT|TEXTAREA/.test(document.activeElement.tagName);
    if(!phone.matches||y<hd.offsetHeight||typing){hd.classList.remove("hid");acc=0;return}
    if((dy>0)!==(acc>0))acc=0;
    acc+=dy;
    if(acc>24)hd.classList.add("hid");else if(acc<-24)hd.classList.remove("hid");
    secPos();
  }
  /* phone: current-section bar on entry pages, tap for a list of sections */
  const bar=document.createElement("div");bar.id="secbar";bar.setAttribute("role","button");bar.setAttribute("aria-label","Sections on this page");
  bar.innerHTML='<span class="lab"><small>Section</small><span class="t"></span></span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>';
  const sheet=document.createElement("div");sheet.id="sheet";sheet.innerHTML='<div class="bg"></div><div class="pane"><div class="hd">On this page</div><div class="ls"></div></div>';
  document.body.appendChild(bar);document.body.appendChild(sheet);
  let heads=[],cur=-1,art=null;
  const hText=h=>{const c=h.cloneNode(true);c.querySelectorAll(".bk").forEach(x=>x.remove());return c.textContent.trim()};
  function secPos(){bar.style.setProperty("--hdr",hd.classList.contains("hid")?"0px":hd.offsetHeight+"px")}
  function secUpd(){
    const a=document.querySelector("article");
    if(a!==art){art=a;heads=a?[...a.querySelectorAll("h2[id]")]:[];cur=-1}
    if(!phone.matches||heads.length<2){bar.classList.remove("on");return}
    const lim=Math.max(124,(hd.classList.contains("hid")?0:hd.offsetHeight)+60);
    let i=-1;for(let k=0;k<heads.length;k++){if(heads[k].getBoundingClientRect().top<=lim)i=k;else break}
    if(i>=0&&innerHeight+scrollY>=document.documentElement.scrollHeight-4)i=heads.length-1;
    if(i<0){bar.classList.remove("on");return}
    if(i!==cur){cur=i;bar.querySelector(".t").textContent=hText(heads[i])}
    secPos();bar.classList.add("on");
  }
  function closeSheet(){document.body.classList.remove("sheet-open")}
  bar.onclick=()=>{
    const ls=sheet.querySelector(".ls");ls.innerHTML="";
    heads.forEach((h,k)=>{const a=document.createElement("a");a.href="#";a.textContent=hText(h);if(k===cur)a.className="cur";
      a.onclick=ev=>{ev.preventDefault();closeSheet();const go=()=>h.scrollIntoView({behavior:"instant",block:"start"});go();setTimeout(go,300);setTimeout(go,900)};ls.appendChild(a)});
    document.body.classList.add("sheet-open");
    const c=ls.querySelector(".cur");if(c)c.scrollIntoView({block:"center"});
  };
  sheet.querySelector(".bg").onclick=closeSheet;
  window.addEventListener("hashchange",closeSheet);
  /* phone: tables with 4+ columns get labels so they can stack */
  function stackTables(){
    document.querySelectorAll("article table:not([data-st])").forEach(t=>{
      t.dataset.st="1";
      const hr=t.querySelector("tr");if(!hr)return;
      const labs=[...hr.querySelectorAll("th")].map(x=>x.textContent.trim());
      if(labs.length<4)return;
      t.classList.add("stack");if(!hr.closest("thead"))hr.classList.add("hdr");
      t.querySelectorAll("tbody tr").forEach(r=>[...r.children].forEach((c,k)=>{if(labs[k])c.dataset.label=labs[k]}));
    });
  }
  const mainEl=document.getElementById("main");
  if(mainEl&&document.body.classList.contains("ch"))new MutationObserver(()=>{stackTables();art=null;requestAnimationFrame(upd)}).observe(mainEl,{childList:true});
  window.addEventListener("scroll",()=>{if(!ticking){ticking=true;requestAnimationFrame(upd)}},{passive:true});
  hd.addEventListener("focusin",()=>hd.classList.remove("hid"));
})();
