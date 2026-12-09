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
    const typing=hd.contains(document.activeElement)&&/INPUT|TEXTAREA/.test(document.activeElement.tagName);
    if(!phone.matches||y<hd.offsetHeight||typing){hd.classList.remove("hid");acc=0;return}
    if((dy>0)!==(acc>0))acc=0;
    acc+=dy;
    if(acc>24)hd.classList.add("hid");else if(acc<-24)hd.classList.remove("hid");
  }
  window.addEventListener("scroll",()=>{if(!ticking){ticking=true;requestAnimationFrame(upd)}},{passive:true});
  hd.addEventListener("focusin",()=>hd.classList.remove("hid"));
})();
