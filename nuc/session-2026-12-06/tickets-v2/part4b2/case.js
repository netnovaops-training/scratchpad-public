
"use strict";
const $=id=>document.getElementById(id);
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function chip(label,val){const c=el("span","chip");c.append(label+" ",el("b",null,String(val)));return c}
function empty(t){return el("p","empty",t)}
const TABS=["Overview","Steps","Notes","Docs","Sources","Pictures"];
function tabs(panels){
  const tl=$("tabs"),pw=$("panels");
  TABS.forEach((name,i)=>{
    const b=el("button",null,name);b.setAttribute("role","tab");b.id="tab-"+i;b.setAttribute("aria-controls","p-"+i);
    const p=panels[i];p.setAttribute("role","tabpanel");p.id="p-"+i;p.setAttribute("aria-labelledby",b.id);p.tabIndex=0;
    b.onclick=()=>pick(i,true);tl.append(b);pw.append(p)});
  tl.addEventListener("keydown",e=>{const n=TABS.length,cur=+document.activeElement.id.split("-")[1];
    let j=null;if(e.key==="ArrowRight")j=(cur+1)%n;else if(e.key==="ArrowLeft")j=(cur+n-1)%n;else if(e.key==="Home")j=0;else if(e.key==="End")j=n-1;
    if(j!=null){e.preventDefault();pick(j,true);$("tab-"+j).focus()}});
  const h=location.hash.slice(1).toLowerCase(),start=Math.max(0,TABS.findIndex(t=>t.toLowerCase()===h));pick(start,false);
}
function pick(i,push){TABS.forEach((_,j)=>{const b=$("tab-"+j),on=i===j;b.setAttribute("aria-selected",on);b.tabIndex=on?0:-1;$("p-"+j).hidden=!on});
  if(push)history.replaceState(null,"","#"+TABS[i].toLowerCase())}
function dl(pairs){const d=el("dl");pairs.forEach(([k,v])=>{if(!v)return;d.append(el("dt",null,k),el("dd",null,v))});return d}
function logList(rows){const u=el("ul","log");rows.forEach(r=>u.append(el("li",null,r.text)));return u}
function stopwatch(start,closed){
  if(!start)return null;const s=chip("Clock","");const b=s.querySelector("b");b.className="watch";
  const t0=new Date(start+"T00:00:00");
  function tick(){let m=Math.max(0,Math.floor((Date.now()-t0)/60000));const d=Math.floor(m/1440);m-=d*1440;
    b.textContent=(d?d+"d ":"")+Math.floor(m/60)+"h "+String(m%60).padStart(2,"0")+"m"+(closed?" (closed)":"")}
  tick();if(!closed)setInterval(tick,30000);s.title="Since work started "+start+" (day precision: History lines carry dates only)";return s}
async function post(url,body,type){const r=await fetch(url,{method:"POST",headers:{"Content-Type":type||"application/json"},
  body:type?body:JSON.stringify(body)});let j={};try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j.error||("HTTP "+r.status));return j}
function reloadTo(tab){location.hash=tab;location.reload()}
// Technician notes (4b, owner-only: todo_api refuses anyone but Jason). Saved as one History line "(Jason) text".
function noteForm(c){const f=el("form","note");f.noValidate=true;
  const lab=el("label",null,"Add a technician note (1\u20132 sentences; a link is fine)");lab.htmlFor="nt-text";
  const ta=el("textarea");ta.id="nt-text";ta.maxLength=c.note_max;ta.required=true;
  const kl=el("label",null,"Counts as");kl.htmlFor="nt-kind";const ks=el("select");ks.id="nt-kind";
  ks.append(new Option("just a note",""));c.note_kinds.forEach(k=>ks.append(new Option(k==="problem"?"problem hit":"scope added: "+k,k)));
  const b=el("button","btn","Save note");b.type="submit";const st=el("span","small");st.setAttribute("role","status");
  const left=el("span","small");const upd=()=>left.textContent=(c.note_max-ta.value.length)+" left";ta.oninput=upd;upd();
  const r1=el("div","row");r1.append(kl,ks);const r2=el("div","row");r2.append(b,left,st);f.append(lab,ta,r1,r2);
  f.onsubmit=async e=>{e.preventDefault();if(!ta.value.trim()){st.textContent="Write something first.";ta.focus();return}
    b.disabled=true;st.textContent="Saving\u2026";
    try{await post("/todo/api/case/"+c.id+"/note",{text:ta.value,kind:ks.value});reloadTo("notes")}
    catch(er){st.textContent="Not saved: "+er.message;b.disabled=false}};
  return f}
// Pictures (4b). The server checks the type from the file's first bytes; accept= only filters the picker.
function picsTab(c){const w=el("div");
  if(c.pics.length){const g=el("div","grid");c.pics.forEach((p,i)=>{const fg=el("figure");const a=el("a");
      a.href="/todo/api/case/"+c.id+"/pic/"+p.file;a.target="_blank";a.rel="noopener";const im=el("img");im.src=a.href;
      im.alt="Picture "+(i+1)+" for ticket #"+c.id;im.loading="lazy";a.append(im);
      const cap=el("figcaption");const rm=el("button",null,"Remove");rm.type="button";rm.setAttribute("aria-label","Remove picture "+(i+1));
      rm.onclick=async()=>{if(rm.dataset.sure!=="1"){rm.dataset.sure="1";rm.textContent="Sure? Remove";return}
        rm.textContent="Removing\u2026";try{await post("/todo/api/case/"+c.id+"/pic-remove",{file:p.file});reloadTo("pictures")}
        catch(er){rm.textContent="Failed: "+er.message}};
      cap.append(el("span",null,"#"+(i+1)+" \u00B7 "+p.kb+" KB"),rm);fg.append(a,cap);g.append(fg)});w.append(g)}
  else w.append(empty("No pictures yet."));
  const lab=el("label","btn ghost","Add pictures");const inp=el("input");inp.type="file";inp.multiple=true;
  inp.accept="image/png,image/jpeg,image/webp,image/gif";inp.id="pic-in";lab.htmlFor="pic-in";
  inp.style.cssText="position:absolute;width:1px;height:1px;opacity:0";const st=el("span","small");st.setAttribute("role","status");
  inp.onchange=async()=>{const fs=[...inp.files];let n=0;for(const f of fs){st.textContent="Uploading "+(++n)+" of "+fs.length+"\u2026";
      if(f.size>8*1024*1024){st.textContent=f.name+" is over 8 MB.";return}
      try{await post("/todo/api/case/"+c.id+"/pic",f,f.type||"application/octet-stream")}catch(er){st.textContent=f.name+": "+er.message;return}}
    reloadTo("pictures")};
  const r=el("div","row");lab.style.cssText="display:inline-flex;align-items:center;cursor:pointer;border:1px solid var(--line);border-radius:8px;padding:6px 14px;min-height:36px";
  r.append(lab,inp,el("span","small","PNG, JPEG, WebP or GIF, up to 8 MB each."),st);w.append(r);return w}
async function load(){
  const id=(location.pathname.match(/\/t\/(\d+)/)||[])[1];
  let c;try{const r=await fetch("/todo/api/case/"+id);if(!r.ok)throw new Error(r.status===404?"No ticket with that number.":"Could not load.");c=await r.json()}
  catch(e){$("title").textContent=e.message;return}
  document.title="#"+c.id+" "+c.title;$("no").textContent="#"+c.id+" · "+c.name;$("title").textContent=c.title;
  const f=c.fields,m=$("meta");
  m.append(chip("Status",c.closed?"Verified":f["Status"]),chip("Security",c.badges.sec+"/10"),chip("Priority",c.badges.pri+"/10"),
    chip("Parts",c.progress.done+"/"+c.progress.total));
  const sw=stopwatch(c.started,c.closed);if(sw)m.append(sw);
  const sc=Object.entries(c.scope).filter(([,v])=>v).map(([k,v])=>k+" "+v).join(", ");
  m.append(chip("Added after start",sc||"none"),chip("Problems hit",c.problems));
  // Overview
  const ov=el("div");ov.append(dl([["Address",f["Address"]],["Area",f["Area"]],["Priority",f["Priority / Category"]],
    ["Effort",f["Effort / Need / Difficulty"]],["Device",f["Target Device / Env"]],["Issue",f["Issue"]],
    ["Reproduce",f["Reproduction Steps"]],["Done when",f["Acceptance Criteria"]],["Plan",f["Plan"]],["Gate",f["Verification Gate"]],
    ["Tags",c.tags.join(" ")],["Created",c.created],["Started",c.started||"not started"]]));
  if(c.questions.length){ov.append(el("h2",null,"Questions for Jason"));const u=el("ul","log");
    c.questions.forEach(q=>{const li=el("li",null,q.q);li.append(el("div","small",q.a?"Answer: "+q.a:"Not answered"));u.append(li)});ov.append(u)}
  // Steps
  const st=el("div");
  if(c.parts.length){const o=el("ol","steps");c.parts.forEach(p=>{const li=el("li");
      const mk=el("span","mk"+(p.mark==="x"?" x":p.mark==="!"?" err":""),p.mark==="x"?"✓":String(p.n));mk.setAttribute("aria-hidden","true");
      const body=el("div");const word={" ":"not started","~":"started","x":"finished","-":"skipped","!":"error"}[p.mark];
      body.append(el("div",null,"Part "+p.n+"/"+p.of+" · "+p.phase+" ("+p.effort+"): "+p.text),
        el("div","small",word+(p.skills.length?" · skills: "+p.skills.join(" "):"")));
      li.append(mk,body);o.append(li)});st.append(o)}
  else st.append(empty("No parts yet. `tickets.py parts` scaffolds them."));
  // Notes: AI-assisted version on top, Jason's notes at the bottom (Jason 12-06)
  const nt=el("div");nt.append(el("h2",null,"AI-assisted log ("+c.ai.length+")"),c.ai.length?logList(c.ai):empty("None."),
    el("h2",null,"Jason's notes ("+c.jason.length+")"),c.jason.length?logList(c.jason):empty("None yet."));
  nt.append(noteForm(c));
  // Docs
  const dc=el("div");dc.append(el("h2",null,"Commits ("+c.commits.length+")"));
  if(c.commits.length){const u=el("ul","log");c.commits.forEach(k=>u.append(el("li",null,k.hash+"  "+k.date+"  "+k.subject)));dc.append(u)}
  else dc.append(empty("No nuc-homelab commit names this ticket yet."));
  dc.append(el("h2",null,"Files"),dl([["Code notes",c.docs.code_file||"none"],["Affected files",c.docs.affected||"not recorded"]]));
  // Sources
  const so=el("div");
  if(c.sources.length){const u=el("ul","log");c.sources.forEach(s=>{if(!/^https?:\/\//.test(s))return;const a=el("a",null,s);a.href=s;a.rel="noopener noreferrer";a.target="_blank";const li=el("li");li.append(a);u.append(li)});so.append(u)}
  else so.append(empty("No links recorded in this ticket yet."));
  const pi=picsTab(c);
  tabs([ov,st,nt,dc,so,pi]);
}
load();
