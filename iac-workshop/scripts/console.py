#!/usr/bin/env python3
"""The workshop in a browser: http://127.0.0.1:4100 (localhost only, Python standard library).

A thin skin over scripts/step.py: every button runs the same beat as `make step-<id>`, and the page shows
the real command and the real config lines. Keys: Enter runs the beat, → / ← move, r shows the recorded run.
It opens on a "Start here" screen (the orientation); → skips the optional ✂ beats, which stay one click away in the map.
"""

import atexit
import html
import json
import os
import secrets
import signal
import pathlib
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import step  # noqa: E402
import startpage  # noqa: E402
from steps import BEATS, BOOKENDS, ORDER, ORIENTATION, OUTCOME, STANDIN, STANDIN_FOOT, STANDIN_HEAD, START, STEPS  # noqa: E402

PORT = 4100
LOCK = threading.Lock()
TOKEN = secrets.token_urlsafe(24)  # new each start; only this page knows it, so other sites cannot run beats
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
ROOT = pathlib.Path(__file__).resolve().parent.parent
# Files the Start here screen links to, served read-only from this repo (a fixed list: nothing else is served).
FILES = {"LAB-GUIDE.md": ("LAB-GUIDE.md", "text/plain"),
         "RESOURCES.md": ("RESOURCES.md", "text/plain"), "platform-landing.md": ("docs/platform-landing.md", "text/plain"),
         "showback.md": ("docs/showback.md", "text/plain"), "README.md": ("README.md", "text/plain"),
         "roic-playbook.html": ("docs/roic-playbook.html", "text/html"),
         "lab-light.svg": ("docs/diagrams/lab-light.svg", "image/svg+xml"), "lab-dark.svg": ("docs/diagrams/lab-dark.svg", "image/svg+xml"),
         "lab.html": ("docs/diagrams/lab.html", "text/html")}


def registry():
    out = []
    for s in STEPS:
        beats = []
        for b in s["beats"]:
            cfg = []
            for path, anchor, n in b["config"]:
                start, lines = step.config_excerpt(path, anchor, n)
                cfg.append({"file": path, "start": start, "lines": lines})
            beats.append({k: b.get(k) for k in ("id", "title", "cmd", "what", "proof", "expect", "boundary", "mutates", "slow", "notes", "ask", "inputs", "show", "cut",
                                                 "before", "onplatform", "tone", "more")}
                         | {"config": cfg, "make": f"make step-{b['id']}"})
        out.append({k: s.get(k) for k in ("id", "title", "need", "owner", "value", "needs")} | {"beats": beats})
    return out


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>ROIC workshop console</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#F1F1F9;--card:#FBFBFE;--ink:#22232E;--ink2:#5C5F78;--rule:#D0D2E6;--rule2:#E3E4F1;--accent:#2E5F5A;--ok:#1d6b3a;--bad:#8D3731;--warn:#8A681E;
--ai:#1E5468;--ai-bg:#D8DEE8;--gov:#8A681E;--gov-bg:#E5E1DF;--risk:#8D3731;--risk-bg:#E5DBE1;--tint:#E4E5F3;--sig:#A57C2C;
--mono:"IBM Plex Mono",Menlo,Consolas,monospace}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:21px/1.4 "Avenir Next",Inter,"Helvetica Neue",sans-serif}
.wrap{display:grid;grid-template-columns:270px minmax(0,1fr);min-height:100vh}@media(max-width:900px){.wrap{grid-template-columns:1fr}nav{max-height:150px;overflow:auto}main{padding:14px 16px}}
nav{background:#22232E;color:#e9e9f3;padding:18px 14px;font-size:15px;position:sticky;top:0;max-height:100vh;overflow:auto}
nav h1{font-size:17px;margin:0 0 14px;color:#fff}nav .s{margin:10px 0 2px;font-weight:600;color:#b9bcd3}
nav a{display:block;color:#d9dbea;text-decoration:none;padding:3px 8px;border-radius:4px;cursor:pointer}
nav a.cur{background:var(--accent);color:#fff}nav a.done::after{content:" ✓";color:#7DB5AE}nav a.cut{color:#8f92ab}nav a.cut::before{content:"✂ "}
main{padding:20px 30px 6px;max-width:1660px}
.where{color:var(--ink2);font-size:15px;letter-spacing:.04em;text-transform:uppercase}
h2{font-size:30px;margin:4px 0 4px}.need{color:var(--ink2);margin-bottom:14px}
.lbl{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--ink2);margin:14px 0 4px}
pre{font:19px/1.45 var(--mono);margin:0;padding:10px 14px;background:var(--card);border:1px solid var(--rule);border-radius:4px;white-space:pre-wrap;word-break:break-word}
pre.cfg .n{color:#9a9db5;user-select:none}pre.cmd{background:#22232E;color:#f2e7c9}
pre.out{min-height:120px;max-height:420px;overflow:auto}
.proof{display:block;background:#dcefe3;color:var(--ok);font-weight:700;margin:0 -14px;padding:0 14px;border-left:5px solid var(--ok)}.proof.red{background:#f6dedb;color:var(--bad);border-left-color:var(--bad)}.proof.yel{background:#fbf1dc;color:var(--warn);border-left-color:var(--warn)}.lr,.ly{display:block;margin:0 -14px;padding:0 14px;border-left:5px solid transparent}.lr{background:#fbecea;color:var(--bad)}.ly{background:#fcf5e6;color:var(--warn)}.more{font-size:14px;color:var(--ink2);margin-top:6px}.more a{color:var(--accent);text-decoration:none}
.bar{display:flex;gap:10px;align-items:center;margin-top:14px}
button{font:600 17px "Avenir Next",Inter,sans-serif;padding:9px 18px;border-radius:5px;border:1px solid var(--accent);background:var(--accent);color:#fff;cursor:pointer}
button.sec{background:#fff;color:var(--accent)}button:disabled{opacity:.5}
.timer{font:600 17px var(--mono);color:var(--ink2)}.what{color:var(--ink);font-size:15px;letter-spacing:0;text-transform:none}
.saw{margin-top:12px;font-size:19px;color:var(--ok);font-weight:600}.saw.bad{color:var(--bad)}
.bnd{color:var(--ink2);font-size:16px;margin-top:4px}
.rec{display:inline-block;background:var(--warn);color:#fff;font-weight:700;padding:2px 10px;border-radius:3px;margin-bottom:6px}
.chg{color:var(--bad);font-weight:600}.will{color:var(--ink2);margin-top:10px}.outcome{background:#22232E;color:#f2e7c9;padding:8px 14px;border-radius:4px;margin-bottom:12px;font-size:18px}
.notes{display:none;background:#fff8e6;border:1px solid #e8d9a8;padding:10px 14px;margin-top:12px;font-size:17px}.notes.on{display:block}
pre.cfg .hl{background:#fff1c2}
.bfr{margin-top:10px;padding:6px 14px;border-left:5px solid var(--accent);background:#e9f1f0;font-size:19px}
.bfr b{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--accent);margin-right:8px}.onplatform{color:var(--accent);font-size:17px;margin-top:4px;font-weight:600}
.cards{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}.card{background:var(--card);border:1px solid var(--rule);border-left:5px solid var(--accent);border-radius:4px;padding:8px 14px;font-size:19px}
.card b{display:block;color:var(--accent)}.card.wide{grid-column:1/-1}
table.st{border-collapse:collapse;width:100%;margin-top:12px;background:var(--card);font-size:17px}table.st th,table.st td{border:1px solid var(--rule);padding:5px 10px;text-align:left;vertical-align:top}
table.st th{font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:var(--ink2);background:#e7e8f3}table.st td:first-child{font-weight:700;color:var(--accent)}.foot{color:var(--ink2);font-size:14px;margin-top:6px}
.cards{grid-template-columns:repeat(3,minmax(0,1fr))}.card{font-size:17px;line-height:1.35}@media(max-width:900px){.cards{grid-template-columns:1fr}}
.sp{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);gap:26px;margin-top:10px}@media(max-width:900px){.sp{grid-template-columns:1fr}}
.sp h3{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--ink2);margin:0 0 8px;font-weight:600}
.path{list-style:none;margin:0;padding:0;border-top:1px solid var(--rule)}.path li{display:grid;grid-template-columns:38px minmax(0,1fr) auto;gap:0 12px;align-items:baseline;padding:2px 2px;border-bottom:1px solid var(--rule2)}
.path .num{grid-row:span 2;align-self:center;width:30px;height:30px;border-radius:50%;background:var(--accent);color:#fff;font:600 16px/30px "Avenir Next",sans-serif;text-align:center}
.path b{font-size:19px}.path .own{font-size:14px;color:var(--ai);background:var(--ai-bg);border-radius:4px;padding:1px 8px;white-space:nowrap}.path .nd{grid-column:2/4;font-size:15px;color:var(--ink2)}.cat{display:inline-block;font:600 12px/1.5 "Avenir Next",sans-serif;letter-spacing:.03em;color:var(--sig);background:var(--gov-bg);border-radius:4px;padding:0 7px;margin-left:4px}.needs3{font-size:15px;color:var(--ink2);margin:2px 0 0}
.read{display:flex;flex-wrap:wrap;gap:6px;align-items:stretch;margin-top:8px}#intro .keys{margin-top:6px}#intro .bar{margin-top:10px}.read div{flex:1;min-width:0;background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:5px 9px;font-size:13px;line-height:1.25;color:var(--ink2)}
.read div b{display:block;font-size:14px;color:var(--ink);overflow-wrap:anywhere}.read div.pf{background:#dcefe3;border-color:var(--ok)}.read div.pf b{color:var(--ok)}.read .ar{flex:none;min-width:0;border:0;background:none;padding:0;align-self:center;color:var(--ink2)}
.kc{display:grid;grid-template-columns:1fr 1fr;gap:0 16px}
.keep{background:var(--card);border:1px solid var(--rule);border-radius:8px;padding:10px 16px}.keep a{display:block;color:var(--accent);text-decoration:none;font-size:15px;padding:2px 0;line-height:1.3}.keep a:hover{text-decoration:underline}
.keep .grp{font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--ink2);margin:8px 0 2px}.keep .grp:first-child{margin-top:0}
.summary{margin-top:10px;border:2px solid var(--sig);border-radius:8px;padding:10px 16px;background:var(--card)}.summary h3{color:var(--sig)}.summary dl{display:grid;grid-template-columns:1fr 1fr;gap:6px 16px;margin:0}.summary dt{font-weight:600;font-size:15px;color:var(--ink)}.summary dd{margin:1px 0 0;font-size:14px;color:var(--ink2);line-height:1.3}
table.st{font-size:18px}table.st td{padding:9px 12px;line-height:1.35}table.st tr:nth-child(even) td{background:#F6F6FB}table.st td:first-child{width:12%}table.st td:last-child{width:28%}
.chip{display:inline-block;font:600 13px/1.5 "Avenir Next",sans-serif;letter-spacing:.04em;border-radius:4px;padding:0 8px;margin:0 6px 3px 0}.chip.same{background:#dcefe3;color:var(--ok)}.chip.chg{background:var(--gov-bg);color:var(--gov)}.chip.cf{background:var(--risk-bg);color:var(--risk)}
.st .cfw{color:var(--risk);font-weight:600}.tri{color:var(--ok)}
#yt .box{margin-top:14px;padding:10px 14px;border:2px solid #8A3FA0;border-radius:4px;background:#fbf4fd}
#yt .box b{color:#8A3FA0;letter-spacing:.06em}#yt label{display:inline-block;margin:6px 18px 0 0;font-size:19px}
#yt select,#yt input{font:19px var(--mono);padding:4px 6px;margin-left:6px}#yt input{width:min(640px,90vw)}.keys{color:var(--ink2);font-size:14px;margin-top:18px}
</style></head><body><div class="wrap"><nav><h1>ROIC · LiteLLM workshop</h1><div id="map"></div></nav>
<main><div id="intro" hidden></div><div id="beat"><div class="outcome" id="outcome"></div><div class="where" id="where"></div><h2 id="title"></h2><div class="need" id="need"></div>
<div class="lbl">Config it relies on</div><div id="cfg"></div>
<div class="lbl">Command <span id="mk" style="text-transform:none;letter-spacing:0"></span></div><pre class="cmd" id="cmd"></pre>
<div class="bfr" id="bfr"></div><div id="yt"></div><div class="bar"><button id="run">Run ⏎</button><button class="sec" id="rep">Recorded run (r)</button>
<button class="sec" id="prev" hidden>←</button><button class="sec" id="next" hidden>→</button><span class="timer" id="timer"></span><span class="chg" id="chg"></span></div>
<div class="lbl">Output</div><pre class="out" id="out"></pre><div class="saw" id="saw"></div><div class="bnd" id="bnd"></div><div class="onplatform" id="onplatform"></div><div class="more" id="more"></div>
<div class="notes" id="notes"></div><div class="keys" id="keys">Enter run · → next · ← back · r recorded run · n facilitator notes. Every button is the make target shown; nothing here works only in the browser.</div>
</div></main></div>
<script>
const TOKEN='__TOKEN__';let S=[],B=[],O=[],D={},i=0,done=new Set(),busy=false,tick=null,notesOn=false;
const $=id=>document.getElementById(id),esc=s=>s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
fetch('/api/steps').then(r=>r.json()).then(d=>{D=d;$('outcome').textContent=d.outcome;S=d.steps;O=d.orientation;S.forEach(s=>s.beats.forEach(b=>B.push([s,b])));i=-O.length;draw()});
function cls(k){return (k==i?'cur ':'')+(k>=0&&B[k][1].cut?'cut ':'')+(k>=0&&done.has(B[k][1].id)?'done':'')}
function move(d){if(busy)return;let k=i+d;while(k>=0&&k<B.length&&B[k][1].cut)k+=d;if(k<-O.length||k>=B.length)return;i=k;draw()}
function tri(h){return h.replace(/▶/g,'<span class="tri">▶\uFE0E</span>')}
function cfw(t){return esc(t).replace(/(confirm)/gi,'<span class="cfw">$1</span>')}
function chips(r){const last=r[r.length-1],same=/^Same/.test(last);return '<span class="chip '+(same?'same">Same':'chg">Changes')+'</span>'+(/confirm/i.test(r.join(' '))?'<span class="chip cf">Confirm</span>':'')+'<br>'+cfw((x=>x.charAt(0).toUpperCase()+x.slice(1))(last.replace(/^(Same software\\.|Different:)\\s*/,'')))}
function startPage(o){const st=D.start,n=O.length,k=O.indexOf(o)+1;
 return '<div class="outcome">'+esc(D.outcome)+'</div><div class="where">Start here · '+k+' of '+n+' · before the first command</div><h2>Eight steps: need, owner at ROIC, live proof</h2><div class="needs3">The customer&#39;s three needs: <span class="cat">Governance</span> <span class="cat">Security and compliance</span> <span class="cat">Tokenomics</span>, all answered by LiteLLM</div>'+
  '<div class="sp"><div><ol class="path">'+S.map(s=>'<li><span class="num">'+esc(s.id)+'</span><b>'+esc(s.title)+'</b><span class="own">'+esc(s.owner)+'</span><span class="nd">'+esc(s.need)+(s.needs?' <span class="cat">'+esc(s.needs)+'</span>':'')+'</span></li>').join('')+'</ol>'+
  '<h3 style="margin-top:10px">How to read every run</h3><div class="read">'+st.read.map((r,j)=>(j?'<div class="ar">→</div>':'')+'<div'+(/Proof/.test(r[0])?' class="pf"':'')+'><b>'+tri(esc(r[0]))+'</b>'+esc(r[1])+'</div>').join('')+'</div>'+
  '<div class="summary"><h3>Summary</h3><dl>'+st.summary.map(h=>'<div><dt>'+esc(h[0])+'</dt><dd>'+esc(h[1])+'</dd></div>').join('')+'</dl></div></div>'+
  '<div>'+
  '<div class="keep"><h3>Yours to keep</h3><div class="kc"><div><div class="grp">Documents</div>'+st.links.filter(l=>l[1][0]=='/').map(l=>'<a href="'+esc(l[1])+'" target="_blank" rel="noopener">'+esc(l[0])+'</a>').join('')+
  '</div><div><div class="grp">Screens on this laptop</div>'+st.links.filter(l=>l[1][0]!='/').map(l=>'<a href="'+esc(l[1])+'" target="_blank" rel="noopener">'+esc(l[0])+'</a>').join('')+'</div></div></div>'+
  '</div></div>'}
function bl(a){return '<ul>'+(a||[]).map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>'}
function intro(o){const st=D.standin,n=O.length,k=O.indexOf(o)+1;
 $('intro').innerHTML=(o.kind=='start'?startPage(o):'<div class="where">Start here · '+k+' of '+n+' · before the first command</div><h2>'+esc(o.title)+'</h2>'+
  '<div class="cards">'+o.cards.map((c,k)=>'<div class="card'+(k==o.cards.length-1&&o.cards.length%2?' wide':'')+'"><b>'+tri(esc(c[0]))+'</b>'+tri(esc(c[1]))+'</div>').join('')+'</div>'+
  (o.table?'<table class="st"><tr>'+st.head.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr>'+st.rows.map(r=>'<tr>'+r.map((x,j)=>'<td>'+(j==r.length-1?chips(r):cfw(x))+'</td>').join('')+'</tr>').join('')+'</table><div class="foot">'+esc(st.foot)+'</div>':''))+
  '<div class="bar"><button id="go">Next →</button></div><div class="notes'+(notesOn?' on':'')+'"><b>Facilitator notes</b>'+bl(o.notes)+'</div>'+
  '<div class="keys">Enter or → next · ← back · n facilitator notes.</div>';
 $('go').onclick=()=>move(1);}
function draw(){
 $('map').innerHTML='<div class="s">Start here</div>'+O.map((o,k)=>'<a data-k="'+(k-O.length)+'" class="'+cls(k-O.length)+'">'+esc(o.title)+'</a>').join('')+
  S.map(x=>'<div class="s">'+x.id+'. '+esc(x.title)+'</div>'+x.beats.map(y=>{const k=B.findIndex(z=>z[1].id==y.id);
  return '<a data-k="'+k+'" class="'+cls(k)+'">'+y.id+' '+esc(y.title)+'</a>'}).join('')).join('');
 document.querySelectorAll('nav a').forEach(a=>a.onclick=()=>{if(busy)return;i=+a.dataset.k;draw()});
 $('intro').hidden=i>=0;$('beat').hidden=i<0;if(i<0){intro(O[i+O.length]);return}
 const [s,b]=B[i];
 $('where').textContent='Step '+s.id+' · '+s.title+' · run '+b.id;$('title').textContent=b.title;
 $('need').textContent='Need: '+s.need+' · Owner: '+s.owner+(b.cut?' · ✂ optional, off the main path':'');
 $('bfr').innerHTML=b.before?'<b>Before you run</b>'+esc(b.before):'';$('bfr').style.display=b.before?'':'none';$('onplatform').textContent='';
 $('cfg').innerHTML=b.config.map(c=>'<pre class="cfg"><span class="n">'+esc(c.file)+':'+c.start+'</span>\\n'+
   c.lines.map((l,k)=>'<span class="'+(k==0?'hl':'')+'"><span class="n">'+String(c.start+k).padStart(4)+'  </span>'+esc(l)+'</span>').join('\\n')+'</pre>').join('');
 $('cmd').textContent='$ '+b.cmd;$('mk').innerHTML='· same as '+esc(b.make)+(b.what?' <span class="what">· '+esc(b.what)+'</span>':'');$('mk').style.color='#8a8da3';
 $('outcome').style.display=b.id=='7b'?'':'none';$('keys').style.display=b.id=='0a'?'':'none';
 $('chg').textContent=b.mutates?'changes the platform: no recorded run':'';$('rep').disabled=!!b.mutates;
 $('yt').innerHTML=b.inputs?'<div class="box"><b>YOUR TURN</b> · the room picks; the command receives the picks as named values'+
  b.inputs.map(x=>'<br><label>'+esc(x.label)+(x.choices?'<select data-n="'+x.name+'">'+x.choices.map(o=>'<option'+(o==x.default?' selected':'')+'>'+esc(o)+'</option>').join('')+'</select>'
   :'<input data-n="'+x.name+'" maxlength="500" value="'+esc(x.default).replace(/"/g,'&quot;')+'">')+'</label>').join('')+'</div>':'';
 $('notes').className='notes'+(notesOn?' on':'');
 $('notes').innerHTML='<b>Facilitator notes</b>'+bl(b.notes)+(b.onplatform?'<b>On the platform line</b> appears under the output after a good run.<br>':'')+(b.ask||[]).map(q=>'<b>Q:</b> '+esc(q[0])+' <b>See:</b> '+esc(q[1])).join('<br>');
 $('out').innerHTML='';$('saw').textContent='';$('bnd').textContent='';$('timer').textContent='';$('more').innerHTML='';}
function show(r,b){let h='';if(r.error){$('out').innerHTML=esc(r.error);return}
 if(!r.live)h+='<span class="rec">RECORDED '+esc(r.at)+', not live</span>\\n';
 h+=r.output.split('\\n').map(l=>{const k=shade(l);return l===r.proof?'<span class="proof'+(b.tone=='red'||k=='lr'?' red':k=='ly'?' yel':'')+'">▶\uFE0E '+esc(l)+'</span>':(k?'<span class="'+k+'">'+esc(l)+'</span>':esc(l))}).join('\\n');
 $('out').innerHTML=h;const p=$('out').querySelector('.proof');if(p)p.scrollIntoView({block:'nearest'});
 $('saw').className='saw'+(r.ok?'':' bad');
 $('saw').textContent=r.ok?'You just saw: '+b.expect:'The proof line did not appear. Press r for the recorded run.';
 $('bnd').textContent='Boundary: '+b.boundary+(b.show?'  ▣ Switch screens: '+b.show:'');$('onplatform').textContent=r.ok&&b.onplatform?b.onplatform:'';$('more').innerHTML=r.ok&&b.more?'Learn more: '+b.more.map(m=>'<a href="'+esc(m[1])+'" target="_blank" rel="noopener">'+esc(m[0])+' ↗</a>').join(' · '):'';if(r.ok&&r.live)done.add(b.id);
 if(r.seconds!==undefined)$('timer').textContent=r.seconds+' s'+(r.live?'':' (recorded)');}
async function go(kind){if(busy)return;if(i<0){if(kind=='run')move(1);return}const [s,b]=B[i];if(kind=='replay'&&b.mutates)return;busy=true;$('run').disabled=true;
 const t0=Date.now();$('out').textContent=kind=='run'?'running…':'';$('saw').textContent='';
 if(kind=='run')tick=setInterval(()=>$('timer').textContent=((Date.now()-t0)/1000).toFixed(0)+' s',250);
 try{const r=await fetch('/api/'+kind+'/'+b.id,{method:'POST',headers:{'X-Console-Token':TOKEN,'Content-Type':'application/json'},body:JSON.stringify(vals())}).then(x=>x.json());show(r,b);}
 catch(e){$('out').textContent='console error: '+e+'\\nUse the terminal: '+b.make;}
 clearInterval(tick);busy=false;$('run').disabled=false;draw2();}
function shade(l){return /HTTP (4\\d\\d|5\\d\\d)\\b|UNREACHABLE|^FAIL|CHECKS FAILED|REFUSED|BLOCKED|Content blocked|not available for this API key/.test(l)?'lr':/_REDACTED\\]|masked by the gateway/.test(l)?'ly':''}
function vals(){const v={};document.querySelectorAll('#yt [data-n]').forEach(e=>v[e.dataset.n]=e.value);return v}
function draw2(){document.querySelectorAll('nav a').forEach(a=>{a.className=cls(+a.dataset.k)})}
$('run').onclick=()=>go('run');$('rep').onclick=()=>go('replay');
$('next').onclick=()=>move(1);$('prev').onclick=()=>move(-1);
document.onkeydown=e=>{const typing=/INPUT|SELECT|TEXTAREA/.test(e.target.tagName);if(typing&&e.key!='Enter')return;if(e.key=='Enter'){e.preventDefault();go('run')}else if(e.key=='ArrowRight')$('next').click();
 else if(e.key=='ArrowLeft')$('prev').click();else if(e.key=='r')go('replay');else if(e.key=='n'){notesOn=!notesOn;document.querySelectorAll('.notes').forEach(x=>x.classList.toggle('on',notesOn))}};
</script><style>
#bkx .bk-in{max-width:1180px;margin:0 auto;padding:6vh 48px 40px;color:var(--ink)}
#bkx .bk-k{font:600 22px "Avenir Next",sans-serif;letter-spacing:.14em;color:var(--ink2)}#bkx .bk-k::before{content:"";display:block;width:64px;height:6px;background:var(--sig);margin-bottom:18px}
#bkx h1{font-size:64px;line-height:1.05;margin:14px 0 10px}#bkx .bk-sub{font:500 32px/1.25 "Avenir Next",sans-serif;color:var(--ink2);margin:0 0 30px}#bkx h2{font-size:38px;margin:0 0 18px}
#bkx .bk-n{display:flex;gap:14px;flex-wrap:wrap;margin:10px 0 30px}#bkx .bk-n span{font:600 26px "Avenir Next",sans-serif;padding:10px 20px;border-radius:8px;background:var(--card);border:2px solid var(--rule)}
#bkx .bk-live{font-size:30px;color:var(--ink2)}#bkx .bk-live b{color:var(--ok)}
#bkx table{width:100%;border-collapse:collapse;font-size:21px}#bkx td{padding:9px 12px;border-bottom:1px solid var(--rule2);vertical-align:top}
#bkx td:first-child{white-space:nowrap;font-weight:600;width:30%}#bkx td:nth-child(2){color:var(--ink2)}
#bkx .bk-h{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:24px}#bkx .bk-h div{background:var(--card);border:2px solid var(--rule);border-radius:8px;padding:12px 18px;font-size:20px;line-height:1.45}
#bkx .bk-h b{display:block;color:var(--sig);letter-spacing:.06em;font-size:16px;margin-bottom:4px}
#bkx .bk-go{margin-top:34px;font:600 18px "Avenir Next",sans-serif;padding:10px 18px;border-radius:8px;border:2px solid var(--accent);background:var(--card);color:var(--accent);cursor:pointer}
#vis{margin:14px 0 10px}#vis:empty{display:none}
#vis .rp{display:flex;align-items:stretch;gap:6px;flex-wrap:wrap}
#vis .nd{flex:1;min-width:120px;padding:10px 10px;border-radius:8px;border:1.5px solid #d5d7e6;background:#fff;text-align:center;font-size:15px;color:#555a72;transition:all .25s}
#vis .nd b{display:block;font-size:17px;color:#1d1e27}
#vis .nd.ok{background:#e3f3e8;border-color:#1d6b3a;color:#1d6b3a}#vis .nd.ok b{color:#1d6b3a}
#vis .nd.no{background:#fbe6e4;border-color:#9b2c25;color:#9b2c25}#vis .nd.no b{color:#9b2c25}
#vis .nd.warn{background:#fbf1dc;border-color:#8A681E;color:#8A681E}#vis .nd.warn b{color:#8A681E}
#vis .ar{align-self:center;color:#8f92ab;font-size:20px}
#vis .why{margin:8px 2px 0;font-size:17px;color:#1d1e27}#vis .why b{color:#2E5F5A}
#vis .tiles{display:grid;grid-template-columns:repeat(22,1fr);gap:4px;margin:6px 0}
#vis .tl{height:26px;border-radius:5px;background:#e3f3e8;border:1px solid #1d6b3a}#vis .tl.r{background:#fbe6e4;border-color:#9b2c25}#vis .tl.idle{background:#eef0f6;border-color:#d5d7e6}
#vis .grp{font-size:14px;color:#555a72;margin-top:6px}
#vis .bars{display:grid;grid-template-columns:230px 1fr 90px;gap:6px 10px;align-items:center;font-size:15px}
#vis .bar{height:20px;border-radius:4px;background:#2E5F5A}#vis .bar.tool{background:#8A681E}
#vis .badge{display:inline-block;padding:6px 14px;border-radius:8px;background:#e3f3e8;color:#1d6b3a;font-weight:700;font-size:20px}
#vis .ba{display:grid;grid-template-columns:1fr 1fr;gap:10px}#vis .ba div{border:1.5px solid #d5d7e6;border-radius:8px;padding:10px 12px;background:#fff;font-size:17px}
#vis .ba .lb{font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:#555a72;margin-bottom:4px;border:0;padding:0}
#vis mark{background:#fbe6e4;color:#9b2c25;padding:0 3px;border-radius:3px}#vis mark.m{background:#e3f3e8;color:#1d6b3a}
#vis .lg{font-size:13px;color:#555a72;margin-top:6px}
</style>
<script>
// Opening and closing screens: before Start here and after the last main-path beat. The arrow keys reach both.
const VIS_ON=true;
(()=>{const BK=__BOOK__,BX=document.createElement('div');BX.id='bkx';
BX.style.cssText='position:fixed;inset:0;z-index:2147483000;background:var(--bg);display:none;overflow:auto';document.body.appendChild(BX);
let bk=null;try{bk=sessionStorage.getItem('roic-bk')}catch(e){}if(bk===null)bk='open';
const zw=()=>(document.querySelector('.wrap')||document.body).style.zoom||1;
function showBk(){BX.style.display=bk?'block':'none';if(bk){BX.innerHTML='<div class="bk-in" style="zoom:'+zw()+'">'+BK[bk]+'</div>';
 const g=BX.querySelector('.bk-go');if(g)g.onclick=()=>window.bkSet('')}try{sessionStorage.setItem('roic-bk',bk||'')}catch(e){}}
window.bkGet=()=>bk;window.bkSet=v=>{bk=v||'';showBk()};
function lastMain(){for(let k=B.length-1;k>=0;k--)if(!B[k][1].cut)return k;return -1}
const _mv=move;move=function(d){if(busy)return;const b=window.bkGet();
 if(b==='open'){if(d>0)window.bkSet('');return}
 if(b==='close'){if(d<0)window.bkSet('');return}
 if(d<0&&i===-O.length){window.bkSet('open');return}
 if(d>0&&i>=0&&i>=lastMain()){window.bkSet('close');return}
 return _mv(d)};
const _g=go;go=function(k){const b=window.bkGet();if(b){if(b==='open'&&k==='run')window.bkSet('');return}return _g(k)};
setTimeout(showBk,0);})();
// Visual layer: a picture of each result, drawn from the same output the console shows (request path, check tiles, spend bars).
(()=>{if(!VIS_ON)return;
const vis=document.createElement('div');vis.id='vis';
function place(){const o=document.getElementById('out');if(o&&!vis.parentNode)o.previousElementSibling.parentNode.insertBefore(vis,o.previousElementSibling)}
const E = s => String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
  const NODES = [['Team machine', 'sends with a key'], ['Key check', 'models, tools, limits'], ['Guardrail', 'PII, injection'], ['Model or tool', 'local only'], ['Spend log', 'priced, recorded']];
  const STRIP = new Set(['1a','1b','1c','1d','2a','2b','2c','2d','3a','3b','3c','3d','4a','4b','4c','4d','5b']);
  const strip = (s, why) => '<div class="rp">' + NODES.map((n, k) => (k ? '<span class="ar">→</span>' : '') +
    '<div class="nd ' + (s[k] || '') + '"><b>' + n[0] + '</b>' + (s[k + 5] || n[1]) + '</div>').join('') + '</div>' + (why ? '<div class="why">' + why + '</div>' : '');
  const TEAM = ['model server by name unreachable','model server by IP unreachable','ticket server by name unreachable','ticket server by IP unreachable','gateway answers','no key refused',
    'app-dev key on a model its team may not use is refused','data-science key on the same model is allowed','2 requests/min: 200, 200, 429','ops sees ticket and status tools','app-dev sees docs only',
    'ticket endpoint: ops allowed, app-dev refused','app-dev tool call refused','ops tool call runs','SSN blocked','card number blocked','injection blocked','email passes','card in a response masked',
    'SSN in a tool call blocked','key budget enforced','team budget enforced'];
  const AUD = ['charged at the rate card','email masked before the model','response card masked','ticket tool charged at its price','Langfuse trace of the email call','app-dev team profile'];
  function board(out, idle) {
    const fails = (out || '').split('\\n').filter(l => /^FAIL/.test(l));
    const redT = new Set(), redA = new Set();
    fails.forEach(l => { if (/AUDIT/.test(l)) { if (/G2/.test(l)) redA.add(5); else redA.add(0) } else if (/G2/.test(l)) redT.add(6); else redT.add(0) });
    const t = (arr, red) => arr.map((x, k) => '<div class="tl' + (idle ? ' idle' : red.has(k) ? ' r' : '') + '" title="' + E(x) + '"></div>').join('');
    const pass = /ALL CHECKS PASSED/.test(out || '');
    return '<div class="grp">Team-side checks, 22</div><div class="tiles">' + t(TEAM, redT) + '</div><div class="grp">Auditor checks, 6</div><div class="tiles" style="grid-template-columns:repeat(22,1fr)">' + t(AUD, redA) + '</div>' +
      (idle ? '<div class="why">28 checks against the live gateway: gray until the tests run, then green or red.</div>' : '<div class="why">' + (pass ? '<b>All 28 green.</b> Back to baseline.' : '<b>' + fails.length + ' red.</b> One wrong grant: the call that must be refused now succeeds, and the team record changed.') + '</div>');
  }
  function finance(out) {
    const rows = (out || '').split('\\n').map(l => l.match(/^(model|tool)\\s+(\\S+)\\s+(\\S+)\\s+(\\d+)\\s+(\\d+)\\s+\\d+\\s+\\d+\\s+[\\d.]+\\s+[\\d.]+\\s+([\\d.]+)/)).filter(Boolean)
      .map(m => ({ type: m[1], name: m[3], total: +m[6] })).filter(r => r.total > 0).sort((a, b) => b.total - a.total);
    if (!rows.length) return '';
    const max = rows[0].total;
    return '<div class="bars">' + rows.map(r => '<div>' + E(r.name) + '</div><div><div class="bar ' + r.type + '" style="width:' + Math.max(2, r.total / max * 100) + '%"></div></div><div>$' + r.total.toFixed(4) + '</div>').join('') +
      '</div><div class="lg">Ops spend in dollars. Teal: model calls, billed by tokens. Gold: tool calls, billed per call.</div>';
  }
  function typedSaw(typed, saw) {
    const hl = s => E(s).replace(/([\\w.+-]+@[\\w-]+\\.[\\w.]+)/g, '<mark>$1</mark>').replace(/\\[(EMAIL_REDACTED|[A-Z_]+_REDACTED)\\]/g, '<mark class="m">[$1]</mark>');
    return '<div class="ba"><div><div class="lb">You typed</div>' + hl(typed) + '</div><div><div class="lb">The model saw</div>' + hl(saw) + '</div></div>';
  }
  function gatewayState(out) {
    const g = (out.match(/^GATEWAY.*$/m) || [''])[0];
    if (/SERVED/.test(g)) return /\\[EMAIL_REDACTED\\]|_REDACTED\\]/.test(out) ? ['ok', 'ok', 'warn', 'ok', 'ok', '', '', 'masked', '', ''] : ['ok', 'ok', 'ok', 'ok', 'ok'];
    if (/403/.test(g)) return ['ok', 'no', '', '', '', '', '403 not allowed'];
    if (/429/.test(g)) return ['ok', 'warn', '', '', '', '', '429 over the limit'];
    if (/400/.test(g) && /block/i.test(out)) return ['ok', 'ok', 'no', '', '', '', '', 'blocked, 400'];
    if (/400/.test(g)) return ['ok', 'ok', 'ok', 'no', '', '', '', '', '400 from the model server'];
    return ['ok'];
  }
  const cost = out => { const m = out.match(/response-cost:\\s*\\$?([\\d.e-]+)/) || out.match(/cost \\$([\\d.]+)/); return m ? '$' + (+m[1]).toFixed(6) : 'recorded'; };
  function vdraw(id, r) {
    const out = r ? (r.output || '') : '', ok = r && r.ok;
    if (id === '7a' || id === '7b') { vis.innerHTML = board(out, !r || r.error); return; }
    if (id === '5a') { vis.innerHTML = ok ? finance(out) : ''; return; }
    if (id === '5c') { vis.innerHTML = ok ? '<span class="badge">' + E((out.match(/^MATCH:.*$/m) || ['MATCH'])[0]) + '</span><div class="lg">Every spend row recomputed from the rate card.</div>' : ''; return; }
    if (!STRIP.has(id)) { vis.innerHTML = ''; return; }
    if (!ok) { vis.innerHTML = strip([], ''); return; }
    let s = [], why = '';
    const say = (t) => why = t;
    switch (id) {
      case '1a': case '2a': s = ['ok', 'ok']; say('The key decides which model names this team sees.'); break;
      case '1b': s = ['ok', 'ok', 'ok', 'ok', 'ok', '', '', '', 'ollama, local', cost(out)]; say('Served by the local model server; <b>priced and recorded</b>.'); break;
      case '1d': s = ['ok', 'ok', 'ok', 'ok', 'ok', '', '', '', 'OpenAI-style backend', 'recorded']; say('A second backend type, behind the same door.'); break;
      case '1c': s = ['no', '', '', '', '', 'not found by name']; say('<b>The team machine cannot even find the model server by name.</b> The gateway is the door.'); break;
      case '2b': s = ['ok', 'no', '', '', '', '', '403 not allowed']; say('<b>Refused at the key check.</b> The model never got the call.'); break;
      case '2c': s = ['ok', 'warn', '', '', '', '', '200, 200, 429']; say('Allowed, allowed, then <b>429: over the per-minute limit</b>.'); break;
      case '2d': case '4d': s = gatewayState(out); {
        const y = out.match(/prompt "(.*)"\\s*$/m), m = out.match(/^model saw\\s+"(.*?)"/m);
        why = (out.match(/^GATEWAY.*$/m) || [''])[0];
        vis.innerHTML = strip(s, E(why)) + (id === '4d' && y && m ? '<div style="margin-top:10px">' + typedSaw(y[1], m[1]) + '</div>' : ''); return; }
      case '3a': s = ['ok', 'ok', 'ok', 'ok', 'ok', '', 'tools granted', '', 'tool called', 'recorded']; say('The gateway decided <b>which tools this agent can see</b>, then logged the call.'); break;
      case '3b': s = ['ok', 'ok', '', '', '', '', 'docs tool only']; say('Same agent, different key: one tool only.'); break;
      case '3c': s = ['ok', 'no', '', '', '', '', 'app dev: 403']; say('Same ticket server: <b>ops allowed, app dev refused</b> at the key check.'); break;
      case '3d': s = ['ok', 'ok', 'ok', 'ok', 'ok', '', '', '', 'ticket tool', '$0.005 · MATCH']; say('One tool call, <b>charged to ops at its price</b>, recomputed: MATCH.'); break;
      case '4a': s = ['ok', 'ok', 'no', '', '', '', '', 'SSN: blocked, 400']; say('<b>Blocked at the guardrail</b>, before any model saw it.'); break;
      case '4b': { s = ['ok', 'ok', 'warn', 'ok', 'ok', '', '', 'email masked'];
        const c = (B[i] && B[i][1].cmd.match(/"content":"(.*?)"/)) || [], m = out.match(/^model saw\\s+\\[\\{.*"content": "(.*?)"/m);
        vis.innerHTML = strip(s, '<b>Masked at the guardrail.</b> The call went through; the model got the masked text.') + (c[1] && m ? '<div style="margin-top:10px">' + typedSaw(c[1], m[1]) + '</div>' : ''); return; }
      case '4c': s = ['ok', 'ok', 'warn', '', '', '', '', 'compact 400 · spaced 200']; say('Compact IBAN blocked; <b>spaced IBAN gets through</b>: a pattern filter matches formats.'); break;
      case '5b': s = ['ok', 'ok', 'ok', 'ok', 'ok', '', '', '', '', 'person on the record']; say('The person is on the spend record.'); break;
    }
    vis.innerHTML = strip(s, why);
  }

function visDraw(id,r){place();try{vdraw(id,r)}catch(e){vis.innerHTML=''}}
const _d=draw;draw=function(){_d();const id=i<0?null:(B[i]?B[i][1].id:null);if(id)visDraw(id,null);else vis.innerHTML=''};
const _s=show;show=function(r,b){_s(r,b);visDraw(b.id,r)};})();
</script></body></html>"""

def bookends_html():
    """The opening and closing screens as HTML, from steps.BOOKENDS."""
    e = html.escape
    o, c = BOOKENDS["open"], BOOKENDS["close"]
    op = (f'<div class="bk-k">{e(o["kicker"])}</div><h1>{e(o["title"])}</h1><div class="bk-sub">{e(o["sub"])}</div>'
          '<div class="bk-n">' + "".join(f"<span>{e(x)}</span>" for x in o["chips"]) + "</div>"
          f'<div class="bk-live"><b>●</b> {e(o["live"])}</div><button class="bk-go">Begin →</button>')
    cl = (f'<div class="bk-k">{e(c["kicker"])}</div><h2>{e(c["title"])}</h2><table>'
          + "".join(f"<tr><td>{e(r)}</td><td>{e(p)}</td></tr>" for r, p in c["rows"]) + "</table>"
          f'<div class="bk-h"><div><b>YOURS TO KEEP</b>{e(c["keep"])}</div><div><b>NEXT STEP</b>{e(c["next"])}</div></div>')
    return {"open": op, "close": cl}


PAGE = PAGE.replace("__BOOK__", json.dumps(bookends_html()).replace("</", "<\\/"))



class H(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json"):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS:
            return self.send(403, json.dumps({"error": "wrong host"}))
        if self.path == "/":
            return self.send(200, PAGE.replace("__TOKEN__", TOKEN), "text/html")
        if self.path == "/start":
            return self.send(200, startpage.page(), "text/html")
        if self.path == "/api/steps":
            return self.send(200, json.dumps({"outcome": OUTCOME, "steps": registry(), "orientation": ORIENTATION, "start": START,
                                              "standin": {"head": STANDIN_HEAD, "rows": STANDIN, "foot": STANDIN_FOOT}}))
        name = self.path[len("/files/"):] if self.path.startswith("/files/") else None
        if name in FILES:
            rel, ctype = FILES[name]
            data = (ROOT / rel).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""))
            self.send_header("Content-Length", str(len(data)))
            if name.endswith(".pptx"):
                self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.end_headers()
            self.wfile.write(data)
            return
        self.send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        origin = self.headers.get("Origin")
        if (self.headers.get("Host") not in HOSTS or self.headers.get("X-Console-Token") != TOKEN
                or (origin and origin.split("//", 1)[-1] not in HOSTS)):
            return self.send(403, json.dumps({"error": "refused: open the console from http://127.0.0.1:4100"}))
        parts = self.path.strip("/").split("/")
        if len(parts) != 3 or parts[0] != "api" or parts[1] not in ("run", "replay") or parts[2] not in BEATS:
            return self.send(404, json.dumps({"error": "unknown beat"}))
        if parts[1] == "replay":
            return self.send(200, json.dumps(step.replay(parts[2])))
        if not LOCK.acquire(blocking=False):
            return self.send(409, json.dumps({"error": "another beat is still running"}))
        try:
            n = int(self.headers.get("Content-Length") or 0)
            given = json.loads(self.rfile.read(n) or b"{}") if 0 < n <= 4096 else {}
            given = {k: str(v) for k, v in given.items()} if isinstance(given, dict) else {}
            return self.send(200, json.dumps(step.run_tracked(parts[2], given=given)))
        finally:
            LOCK.release()

    def log_message(self, fmt, *args):
        sys.stderr.write("console: " + html.escape(fmt % args) + "\n")


def on_exit():
    """Revert the break beat if no proven repair followed it (wait briefly for a running beat to finish)."""
    got = LOCK.acquire(timeout=60)
    try:
        msg = step.repair_if_dirty()
        if msg:
            print(msg, flush=True)
    finally:
        if got:
            LOCK.release()


if __name__ == "__main__":
    atexit.register(on_exit)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(129))
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    except OSError:
        sys.exit(f"Port {PORT} is in use: the console is probably already running. Open http://127.0.0.1:{PORT}/start "
                 f"(start page) or http://127.0.0.1:{PORT}/ (workshop). To restart it, press Ctrl-C in the terminal that runs it.")
    print(f"ROIC workshop console: http://127.0.0.1:{PORT}  (Ctrl-C to stop; {len(ORDER)} beats)")
    print("Leave this running. Use a second terminal for make check, make up and the other commands.")
    print(f"Start page: http://127.0.0.1:{PORT}/start  (roadmap, architecture, every command, what is in the repo)")
    if os.environ.get("OPEN"):   # make start: open the start page in the default browser, if there is one
        import webbrowser
        threading.Timer(0.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}{os.environ['OPEN']}")).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
