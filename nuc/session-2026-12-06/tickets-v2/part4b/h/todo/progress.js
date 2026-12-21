// Ramp 10 -> 1: red -> orange -> yellow -> blue. Each pair (background, text) is >= 4.5:1. 0 = done (green, check).
const RAMP={10:["#8e1b1b","#fff"],9:["#b3261e","#fff"],8:["#bf360c","#fff"],7:["#f57c00","#1b1830"],
6:["#f9a825","#1b1830"],5:["#fdd835","#1b1830"],4:["#c5e1f5","#1b1830"],3:["#90caf9","#1b1830"],
2:["#1e6fd9","#fff"],1:["#0d47a1","#fff"],0:["#2e7d32","#fff"]};
const COLS=[
 {k:"id",label:"No.",dflt:1,get:r=>r.id},
 {k:"sec",label:"Security",dflt:-1,get:r=>r.sec},
 {k:"pri",label:"Priority",dflt:-1,get:r=>r.pri},
 {k:"title",label:"Ticket",dflt:1,get:r=>r.title.toLowerCase()},
 {k:"prog",label:"Progress",dflt:-1,get:r=>r.progress.pct},
 {k:"area",label:"Domain",dflt:1,get:r=>r._dn},
 {k:"tags",label:"Tags",dflt:1,get:r=>r.tags[0]},
 {k:"machine",label:"Machine",dflt:1,get:r=>(r.groups.machine[0]||"~")}];
const DEF=[["sec",-1],["pri",-1]];
let DATA=[],SORT=DEF.map(x=>[...x]),LIMIT=200,lastBtn=null;
const $=id=>document.getElementById(id);
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
function badge(n,kind){const [bg,fg]=RAMP[n];const s=el("span","sc");s.style.background=bg;s.style.color=fg;
 const icon=kind==="sec"?(n===0?"\u2713":"\u{1F6E1}\uFE0E"):"\u26A1\uFE0E";s.textContent=icon+" "+(n===0?"done":n);
 s.setAttribute("aria-label",(kind==="sec"?"Security ":"Priority ")+(n===0?"done":n+" of 10"));return s}
function bar(p){const w=el("div","pg");const b=el("div","bar");b.setAttribute("role","img");
 b.setAttribute("aria-label",p.done+" of "+p.total+" parts, "+p.pct+" percent");const f=el("div","fill");
 f.style.width=p.pct+"%";f.style.background="var(--"+p.color+")";b.append(f);
 for(let i=1;i<p.total;i++){const t=el("div","tick");t.style.left="calc("+(100*i/p.total)+"% - 1px)";b.append(t)}
 w.append(b,el("span","pc",p.done+"/"+p.total+" "+p.pct+"%"));return w}
// Domains (4a): a example.com ticket's domain is its subdomain/page (address[1]); others use their area
// (PC, NUC, Backups ...). Numbered by ticket count, most tickets = 1, so the busiest domains get the low numbers.
const SUBS=new Set(["peewee","bloodline","studio","tandoor","dj","homebox","llm","dashboard","cloud","office","n8n",
 "watch","push","media","go","grab","abyss","sandbox","torrent","drop","nights","collage","test","tour","help","msdee"]);
const MACH=new Set(["PC","NUC","Pi","NAS"]);
function domKey(r){const a=r.address;return a[0]==="example.com"&&a[1]?a[1]:a[0]}
// Web domain = any example.com page. Its link: the subdomain if Caddy has one, else the path on the main site
// (sign-in lives at /auth/, checked 12-06: /auth/ 302, /sign-in 404). Non-web areas return null (badge filters).
const PATHS={"sign-in":"/auth/","todo":"/todo/progress"};
function domUrl(k,web){if(!web)return null;const w=k.split(" ")[0];if(k.startsWith("/"))return "https://example.com/";
 if(SUBS.has(w))return "https://"+w+".example.com/";if(w==="todo")return PATHS.todo;
 return "https://example.com"+(PATHS[w]||"/"+w+"/")}
const NS="http://www.w3.org/2000/svg";
function svg(parts){const s=document.createElementNS(NS,"svg");s.setAttribute("viewBox","0 0 20 20");s.setAttribute("aria-hidden","true");
 parts.forEach(([t,a])=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);s.append(e)});return s}
// Space glyphs: ringed planet = web domain, satellite = machine, star = any other area. Hue per domain number.
function glyph(k,n,web){const h=(n*47)%360,c="hsl("+h+" 70% 55%)";
 if(web)return svg([["circle",{cx:10,cy:10,r:5.5,fill:c}],["ellipse",{cx:10,cy:10,rx:9,ry:3,fill:"none",stroke:c,"stroke-width":1.4,transform:"rotate(-20 10 10)"}]]);
 if(MACH.has(k))return svg([["rect",{x:7,y:7,width:6,height:6,rx:1,fill:c}],["rect",{x:1,y:8,width:5,height:4,fill:c,opacity:.7}],["rect",{x:14,y:8,width:5,height:4,fill:c,opacity:.7}]]);
 return svg([["path",{d:"M10 1.5l2.3 5.6 6 .5-4.6 3.9 1.4 5.9L10 14.3l-5.1 3.1 1.4-5.9L1.7 7.6l6-.5z",fill:c}]])}
let DOMS=new Map();   // key -> {n, count}
function numberDomains(){const c=new Map();DATA.forEach(r=>{const k=domKey(r);c.set(k,(c.get(k)||0)+1)});
 [...c.entries()].sort((a,b)=>b[1]-a[1]||(a[0]<b[0]?-1:1)).forEach(([k,v],i)=>DOMS.set(k,{n:i+1,count:v}));
 DATA.forEach(r=>{r._dk=domKey(r);r._dn=DOMS.get(r._dk).n})}
function domBadge(r){const d=DOMS.get(r._dk),web=r._dk!==r.address[0],u=domUrl(r._dk,web);const a=el("a","dom");a.append(glyph(r._dk,d.n,web),String(d.n));
 const where=(web?"example.com \u203A ":"")+r._dk;
 a.title=d.n+" \u00B7 "+where+" ("+d.count+" tickets)"+(u?" \u2014 opens the site":" \u2014 shows only this domain");
 a.setAttribute("aria-label","Domain "+d.n+": "+where);
 if(u){a.href=u;if(!u.startsWith("/")){a.target="_blank";a.rel="noopener"}}
 else{a.href="?q="+encodeURIComponent("@"+d.n);a.onclick=e=>{e.preventDefault();setQ("@"+d.n)}}return a}
function hay(r){return (r.name+" "+r.title+" "+r.address.join(" ")+" "+r.tags.join(" ")+" "+r.status+" "+r.problem).toLowerCase()}
function filt(){const q=$("q").value.trim().toLowerCase();if(!q)return DATA;const ws=q.split(/\s+/);
 return DATA.filter(r=>ws.every(w=>w.startsWith("#")?r.tags.includes(w):/^@\d+$/.test(w)?r._dn===+w.slice(1):/^\d+$/.test(w)?r.id===+w:r._h.includes(w)))}
const COLBY=Object.fromEntries(COLS.map(c=>[c.k,c]));
function cmp(a,b){for(const [k,d] of SORT){const c=COLBY[k];const x=c.get(a),y=c.get(b);
 if(x<y)return -d;if(x>y)return d}return a.name<b.name?-1:1}
function head(){const h=$("hdr");h.replaceChildren();COLS.forEach(c=>{const th=el("th");th.scope="col";
 const i=SORT.findIndex(s=>s[0]===c.k);if(i===0)th.setAttribute("aria-sort",SORT[0][1]>0?"ascending":"descending");
 const b=el("button");b.type="button";b.append(el("span",null,c.label));
 if(i>=0){b.append(el("span",null,SORT[i][1]>0?"\u25B2":"\u25BC"));const o=el("span","ord",String(i+1));
  o.setAttribute("aria-label","sort "+(i+1));b.append(o)}
 b.onclick=()=>{const j=SORT.findIndex(s=>s[0]===c.k);if(j<0)SORT.push([c.k,c.dflt]);else SORT[j][1]*=-1;
  if(SORT.length>4)SORT.shift();draw();focusHead(c.k)};th.append(b);h.append(th)})}
function focusHead(k){const i=COLS.findIndex(c=>c.k===k);const b=$("hdr").children[i].querySelector("button");if(b)b.focus()}
function gapLabel(r){const k=SORT[0][0],c=COLS.find(x=>x.k===k),v=c.get(r);
 if(k==="id")return null;if(k==="sec")return v===0?"Security: done":"Security "+v;if(k==="pri")return "Priority "+v;
 if(k==="prog")return v>=100?"Done":v>=50?"Half or more":v>0?"Started":"Not started";
 if(k==="area")return r._dn+" \u00B7 "+r._dk;if(k==="machine")return v==="~"?"No machine":v;if(k==="tags")return r.tags[0];return null}
const ROWS=new Map();   // name -> <tr>, built once; sorting and searching only reorder (WebKit sort was 217 ms)
function draw(){head();const rows=filt().sort(cmp);const tb=$("tb");const frag=document.createDocumentFragment();let last=null;
 rows.slice(0,LIMIT).forEach(r=>{const g=gapLabel(r);if(g&&g!==last){const tr=el("tr","gap");const td=el("td",null,g);
   td.colSpan=COLS.length;tr.append(td);frag.append(tr);last=g}
  frag.append(rowEl(r))});
 tb.replaceChildren(frag);
 $("shown").textContent=rows.length+" of "+DATA.length+" tickets"+(rows.length>LIMIT?" (first "+LIMIT+" shown)":"");
 $("more").hidden=rows.length<=LIMIT}
function rowEl(r){if(ROWS.has(r.name))return ROWS.get(r.name);
  const tr=el("tr");const n=el("td","num",String(r.id||"\u2014"));const a=el("td","c-sec");a.append(badge(r.sec,"sec"));const b=el("td","c-pri");b.append(badge(r.pri,"pri"));
  const t=el("td","c-ttl");const btn=el("button","tt");btn.type="button";btn.append(el("span","t1",r.title),el("span","t2",r.name));
  btn.title=r.where+(r.problem?" \u2014 "+r.problem:"");btn.onclick=()=>openT(r,btn);t.append(btn);
  const p=el("td","c-prg");p.append(bar(r.progress));const ar=el("td","area c-dom");ar.append(domBadge(r),el("span","dtx",r._dk));
  const tg=el("td","tags");r.tags.slice(0,3).forEach(x=>{const l=el("a",null,x);l.href="?q="+encodeURIComponent(x);
   l.onclick=e=>{e.preventDefault();setQ(x)};tg.append(l)});
  const m=el("td","area c-mach",r.groups.machine.join(" ")||"\u2014");tr.append(n,a,b,t,p,ar,tg,m);ROWS.set(r.name,tr);return tr}
function setQ(q){$("q").value=q;LIMIT=200;history.replaceState(null,"","?q="+encodeURIComponent(q));draw();$("q").focus()}
async function openT(r,btn){lastBtn=btn;$("dtitle").textContent=r.title;$("dcase").hidden=!r.id;$("dcase").href="/todo/t/"+r.id;$("dbody").textContent="Loading\u2026";$("dlg").showModal();
 try{const x=await fetch("/todo/api/ticket/"+encodeURIComponent(r.name));$("dbody").textContent=x.ok?await x.text():"Could not load."}
 catch(e){$("dbody").textContent="Could not load."}}
$("dclose").onclick=()=>$("dlg").close();$("dlg").addEventListener("close",()=>{if(lastBtn)lastBtn.focus()});
$("reset").onclick=()=>{SORT=DEF.map(x=>[...x]);$("msort").value="sec";draw()};
$("msort").onchange=e=>{const k=e.target.value;SORT=k==="sec"?DEF.map(x=>[...x]):[[k,COLBY[k].dflt]];draw()};$("more").onclick=()=>{LIMIT+=300;draw()};
let tmr;$("q").addEventListener("input",()=>{clearTimeout(tmr);tmr=setTimeout(()=>{LIMIT=200;
 history.replaceState(null,"",$("q").value?"?q="+encodeURIComponent($("q").value):location.pathname);draw()},120)});
fetch("/todo/api/progress").then(r=>r.json()).then(d=>{DATA=d;numberDomains();DATA.forEach(r=>r._h=hay(r)+" "+r._dk.toLowerCase());
 const hi=d.filter(r=>r.sec>=8).length,un=d.filter(r=>r.tags.includes("#unfinished")).length;
 let pd=0,pt=0;d.forEach(r=>{pd+=r.progress.done;pt+=r.progress.total});
 $("kpi").replaceChildren();[["open",d.length],["security 8+",hi],["unfinished",un],["parts done",pd+"/"+pt]]
  .forEach(([k,v],i)=>{if(i)$("kpi").append(" \u00B7 ");$("kpi").append(el("b",null,String(v))," "+k)});
 const u=new URLSearchParams(location.search).get("q")||(location.hash.length>1?"#"+decodeURIComponent(location.hash.slice(1)):"");
 if(u)$("q").value=u;draw()}).catch(()=>{$("shown").textContent="Could not load the list."});
