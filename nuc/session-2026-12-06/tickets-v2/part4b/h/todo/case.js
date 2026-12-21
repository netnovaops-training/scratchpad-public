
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
  nt.append(el("p","small","Technician notes editor: not built yet (later 4b slice)."));
  // Docs
  const dc=el("div");dc.append(el("h2",null,"Commits ("+c.commits.length+")"));
  if(c.commits.length){const u=el("ul","log");c.commits.forEach(k=>u.append(el("li",null,k.hash+"  "+k.date+"  "+k.subject)));dc.append(u)}
  else dc.append(empty("No nuc-homelab commit names this ticket yet."));
  dc.append(el("h2",null,"Files"),dl([["Code notes",c.docs.code_file||"none"],["Affected files",c.docs.affected||"not recorded"]]));
  // Sources
  const so=el("div");
  if(c.sources.length){const u=el("ul","log");c.sources.forEach(s=>{if(!/^https?:\/\//.test(s))return;const a=el("a",null,s);a.href=s;a.rel="noopener noreferrer";a.target="_blank";const li=el("li");li.append(a);u.append(li)});so.append(u)}
  else so.append(empty("No links recorded in this ticket yet."));
  const pi=el("div");pi.append(empty("No pictures yet."));
  tabs([ov,st,nt,dc,so,pi]);
}
load();
