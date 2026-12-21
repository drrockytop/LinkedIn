"""Self-contained HTML dashboard: `loose-ends sample --html dashboard.html`.

No external requests. The page replays the log shift by shift: each problem is
a line that ends in a closing tick or trails off as a dashed line. Every number
comes from the same analysis as the text report.
"""
from __future__ import annotations

import html
import json

from .core import Result, last_sentence

MAX_QUIET, MAX_OTHER = 11, 24


def build_data(r: Result, source: str, cmd: str, synthetic: bool = False) -> dict:
    def at(ts) -> float:
        return round((ts - r.start).total_seconds() / 3600 / r.shift_hours, 3)

    def lane(t) -> dict:
        return {"tag": t.tag, "kind": t.kind, "status": t.status, "at": [at(m.ts) for m in t.mentions],
                "n": t.writeups, "silent": t.silent, "last": last_sentence(t.mentions[-1].text)}

    loose = r.loose
    quiet = sorted(loose[:MAX_QUIET], key=lambda t: t.mentions[0].ts)
    other = sorted((t for t in r.threads if t.status != "quiet"), key=lambda t: t.mentions[0].ts)[:MAX_OTHER]
    feed = []
    for t in r.threads:
        for i, m in enumerate(t.mentions):
            feed.append([at(m.ts), "closed" if m.closes else "again" if i else "new", t.tag, m.text])
        if t.status == "quiet":
            feed.append([at(t.mentions[-1].ts) + r.quiet_shifts, "quiet", t.tag,
                         f"{t.kind}: no mention for {r.quiet_shifts} shifts, never closed"])
    return {
        "source": source, "cmd": cmd, "synthetic": synthetic, "start": r.start.isoformat(), "shifts": r.shifts,
        "hours": r.shift_hours, "quiet_shifts": r.quiet_shifts,
        "kpi": {"entries": r.entries, "threads": len(r.threads), "closed": len(r.by("closed")), "active": len(r.by("active")),
                "quiet": len(loose), "share": round(r.share), "median": r.median_close},
        "quiet": [lane(t) for t in quiet], "other": [lane(t) for t in other],
        "hidden": len(r.threads) - len(quiet) - len(other),
        "ranked": [lane(t) for t in loose[:4]], "endings": r.endings[:4],
        "back": [{"tag": t.tag, "kind": t.kind, "gap": t.longest_gap} for t in r.came_back[:3]],
        "feed": sorted(feed),
    }


def render_html(r: Result, source: str, cmd: str, synthetic: bool = False) -> str:
    data = build_data(r, source, cmd, synthetic)
    blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")   # log text must not end the script
    return PAGE.replace("__TITLE__", html.escape(f"Loose End Finder - {source}")).replace("__DATA__", blob)


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{--bg:#121417;--panel:#1B1E22;--line:#2A2E33;--ink:#EEEBE4;--mute:#959BA2;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:12px 18px 8px;display:grid;gap:8px}.mono,.cmd,.feed{font-family:"DejaVu Sans Mono",Menlo,monospace}.mute{color:var(--mute)}
.bar{display:flex;justify-content:space-between;align-items:center}.brand{display:flex;gap:10px;align-items:center}.brand b{font-size:18px}
.logo{width:30px;height:30px;border-radius:8px;background:var(--hot);display:grid;place-items:center;font:700 13px/1 "DejaVu Sans Mono",monospace;color:#121417}
.chip{font-size:12.5px;padding:3px 9px;border:1px solid var(--line);border-radius:99px;color:var(--mute);max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pill{font:600 12.5px/1 "DejaVu Sans Mono",monospace;padding:7px 11px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center;min-width:206px;justify-content:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}
.cmd{font-size:13.5px;line-height:1;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:10px 12px;display:flex;justify-content:space-between;white-space:pre;overflow:hidden}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:9px 16px;min-width:0}
.card h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:7px;display:flex;justify-content:space-between}
.card h3 .n{text-transform:none;letter-spacing:0;font-weight:500}
.kpis{display:grid;grid-template-columns:1fr 1fr 1fr 1.55fr;gap:11px}.kpi .v{font-size:40px;font-weight:700;letter-spacing:-.5px;line-height:1.1}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:1px}
.gauge{display:flex;gap:16px;align-items:center;padding-top:6px;padding-bottom:6px}.gauge .v{font-size:50px;color:var(--hot)}
.feed{font-size:12.5px;line-height:1;height:43px;overflow:hidden;margin-top:5px;border-top:1px solid var(--line);padding-top:4px}
.feed div{display:flex;gap:10px;align-items:center;height:19px;color:var(--mute);white-space:nowrap}.feed .t{color:var(--ink);width:78px}
.bd{font:600 10px/1 Inter,Arial,sans-serif;padding:3px 0;width:78px;text-align:center;border-radius:99px;letter-spacing:.04em;text-transform:uppercase;border:1px solid var(--gray);color:var(--mute);flex:none}
.bd.quiet{background:var(--hot);border-color:var(--hot);color:#121417}.bd.closed{color:var(--ink);border-color:var(--ink)}
.row3{display:grid;grid-template-columns:1.25fr 1.1fr .8fr;gap:11px}.item{display:flex;justify-content:space-between;font-size:13.5px;padding:2px 0;white-space:nowrap}
.call{display:flex;align-items:center;gap:22px;padding:8px 22px;border:1px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:66px;line-height:1;font-weight:800;color:var(--hot);letter-spacing:-2px;white-space:nowrap}.call .txt{font-size:25px;font-weight:700;line-height:1.2}
.call .sub{font-size:17px;font-weight:500;color:var(--mute);margin-top:3px}
svg{display:block}svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">LE</div><b>Loose End Finder</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Log entries</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Problems</div><div class="v" id="k2">0</div><div class="s">written up</div></div>
<div class="card kpi"><div class="l">Closed</div><div class="v" id="k3">0</div><div class="s">in writing</div></div>
<div class="card kpi gauge"><svg width="78" height="78" viewBox="0 0 78 78"><circle cx="39" cy="39" r="32" fill="none" stroke="#24282D" stroke-width="10"/>
<circle id="ring" cx="39" cy="39" r="32" fill="none" stroke="#E07A5F" stroke-width="10" transform="rotate(-90 39 39)" stroke-dasharray="0 202"/></svg>
<div><div class="l">Never closed</div><div class="v" id="k4">&ndash;</div></div></div></div>
<div class="card"><h3><span>Every problem, shift by shift</span><span class="n" id="key"></span></h3><svg id="tl" width="864" height="266" style="margin:0 -9px"></svg><div class="feed" id="feed"></div></div>
<div class="card"><h3><span>Loose ends</span><span class="n">times written up, then silence, then the last thing the log says</span></h3><svg id="rk" width="832" height="96"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Last words before silence</h3><svg id="lw" width="300" height="80"></svg></div>
<div class="card"><h3>Went quiet, then came back</h3><div id="bk"></div></div><div class="card"><h3>When it was closed</h3><div id="cl"></div></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div><div class="txt" id="callt"></div><div class="sub" id="calls"></div></div></div>
<div class="foot" id="foot"></div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id),HOT="#E07A5F",GRAY="#7D838A",INK="#EEEBE4",MUTE="#959BA2";
const el=(p,n,a,tx)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(tx!==undefined)e.textContent=tx;p.appendChild(e);return e};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])),pl=(n,w)=>n+" "+w+(n==1?"":"s"),cut=(s,n)=>s.length>n?s.slice(0,n-1)+"…":s;
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const T0=new Date(D.start),MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],k=D.kpi;
const fmt=s=>{const d=new Date(T0.getTime()+s*D.hours*36e5);return MON[d.getMonth()]+" "+String(d.getDate()).padStart(2,"0")};
$("src").textContent=D.source;$("foot").textContent=(D.synthetic?"Synthetic sample data. ":"")+"Advisory only: silence in a log proves nothing either way. Go and look.";
$("key").innerHTML='<span style="color:#EEEBE4">&#9679;</span> written up &nbsp; <span style="color:#EEEBE4">&#10003;</span> closed &nbsp; <span style="color:#E07A5F">&#9476;&#9476;&#9476;</span> <span style="color:#EEEBE4">silent, never closed</span>'+(D.hidden>0?" &nbsp; (+"+D.hidden+" not drawn)":"");
const tl=$("tl"),X0=172,X1=852,sx=(X1-X0)/D.shifts,X=s=>X0+Math.min(s,D.shifts)*sx,QH=16.2,nq=D.quiet.length,no=D.other.length,TOP=2,SPLIT=TOP+nq*QH+6,BOT=249,OH=Math.min(9,(BOT-SPLIT)/Math.max(1,no));
const step=Math.max(1,Math.ceil(D.shifts/8/(24/D.hours)))*(24/D.hours);
for(let s=0;s<D.shifts;s+=step){el(tl,"line",{x1:X(s),x2:X(s),y1:0,y2:BOT,stroke:"#24282D"});el(tl,"text",{x:X(s),y:263,"font-size":11.5,fill:MUTE},fmt(s))}
if(no)el(tl,"text",{x:X0-10,y:(SPLIT+BOT)/2+4,"font-size":12.5,fill:MUTE,"text-anchor":"end"},k.closed+" closed, "+k.active+" still active");
const lanes=[];
function lane(L,y,big){const q=L.status=="quiet",g=el(tl,"g",{}),o={L,y,big,q};
 if(big)o.lab=el(g,"text",{x:X0-10,y:y+4.5,"font-size":13.5,"text-anchor":"end",fill:MUTE},L.tag+" "+L.kind);
 if(q)o.dash=el(g,"line",{x1:X(L.at[L.n-1]),x2:X(L.at[L.n-1]),y1:y,y2:y,stroke:HOT,"stroke-width":2.5,"stroke-dasharray":"5 4"});
 o.line=el(g,"line",{x1:X(L.at[0]),x2:X(L.at[0]),y1:y,y2:y,stroke:GRAY,"stroke-width":big?3:2});
 o.pts=L.at.map((a,i)=>{const end=L.status=="closed"&&i==L.n-1,x=X(a),e=end?el(g,"path",{d:`M${x-1} ${y-.5}l3 3l5 -7`,fill:"none",stroke:INK,"stroke-width":1.8}):el(g,"circle",{cx:x,cy:y,r:big?4:2,fill:big?INK:GRAY});el(e,"title",{},L.tag+" "+L.kind+", "+fmt(a));return[a,e]});lanes.push(o)}
D.quiet.forEach((L,i)=>lane(L,TOP+i*QH+QH/2,true));D.other.forEach((L,i)=>lane(L,SPLIT+i*OH+OH/2,false));
const cur=el(tl,"line",{y1:0,y2:BOT,stroke:INK,"stroke-width":1.5});
const rk=$("rk"),RH=24,mx=Math.max(1,...D.ranked.map(a=>a.n)),rows=D.ranked.map((a,i)=>{const y=i*RH;el(rk,"text",{x:0,y:y+16,"font-size":14,"font-weight":i?500:700},a.tag+" "+a.kind);
 el(rk,"rect",{x:160,y:y+4,width:190,height:16,rx:4,fill:"#24282D"});const r=el(rk,"rect",{x:160,y:y+4,width:0,height:16,rx:4,fill:i?GRAY:HOT}),g=el(rk,"g",{opacity:0});
 el(g,"text",{x:360,y:y+16,"font-size":13.5},pl(a.n,"write-up"));el(g,"text",{x:446,y:y+16,"font-size":13.5},"silent "+pl(a.silent,"shift"));el(g,"text",{x:570,y:y+16,"font-size":13.5,fill:MUTE},"“"+cut(a.last,34)+"”");return[r,g,190*a.n/mx]});
if(!D.ranked.length)el(rk,"text",{x:0,y:16,"font-size":14,fill:MUTE},"None. Every problem was closed or is still being talked about.");
const lw=$("lw"),em=Math.max(1,...D.endings.map(e=>e[1])),ends=D.endings.map((e,i)=>{const y=i*20;el(lw,"text",{x:0,y:y+14,"font-size":13},e[0]);const r=el(lw,"rect",{x:158,y:y+4,width:0,height:12,rx:3,fill:i?GRAY:HOT}),v=el(lw,"text",{y:y+14.5,x:164+110*e[1]/em,"font-size":13,"font-weight":700,opacity:0},e[1]);return[r,v,110*e[1]/em]});
$("bk").innerHTML=D.back.map(b=>`<div class="item"><span>${esc(b.tag)} ${esc(b.kind)}</span><span class="mute">after ${pl(b.gap,"shift")}</span></div>`).join("")||'<div class="mute">none</div>';
$("cl").innerHTML=k.median===null?'<div class="mute">none closed</div>':`<div style="font-size:26px;font-weight:700;line-height:1.15">${pl(k.median,"shift")}</div><div class="mute" style="font-size:12.5px">typical time from first write-up to closed</div>`;
$("callt").textContent="problems were written up, then never mentioned again.";
$("calls").textContent=D.endings.length?"Most common last words: “"+D.endings[0][0]+"” ("+D.endings[0][1]+" of "+k.quiet+").":"";
function render(t){const c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*clamp(t/.9)));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;$("app").style.opacity=span(t,0,.35);
 $("done").textContent=t>1?"✓ "+k.threads+" problems · "+k.quiet+" never closed":"";
 const p=clamp((t-1.1)/5),now=p*D.shifts;let i=0,opened=0,closed=0;while(i<D.feed.length&&D.feed[i][0]<=now){if(D.feed[i][1]=="new")opened++;if(D.feed[i][1]=="closed")closed++;i++}
 const run=t>1.1&&p<1;cur.setAttribute("x1",X(now));cur.setAttribute("x2",X(now));cur.setAttribute("opacity",run?.85:0);
 lanes.forEach(o=>{const L=o.L,last=L.at[L.n-1],gone=o.q&&now>=last+D.quiet_shifts,live=L.status=="active"&&now>last;
  o.line.setAttribute("x2",X(Math.max(L.at[0],Math.min(now,live?D.shifts:last))));o.line.setAttribute("opacity",now>=L.at[0]?1:0);
  o.pts.forEach(([a,e])=>e.setAttribute("opacity",now>=a?1:0));
  if(o.dash){o.dash.setAttribute("x2",X(Math.max(last,now)));o.dash.setAttribute("opacity",now>last?(gone?1:.35):0)}
  if(o.lab){o.lab.setAttribute("fill",gone?INK:MUTE);o.lab.setAttribute("opacity",now>=L.at[0]?1:.3);o.lab.setAttribute("font-weight",gone?600:400)}});
 $("feed").innerHTML=D.feed.slice(Math.max(0,i-2),i).reverse().map(e=>`<div><span class="t">${fmt(e[0])}</span><span class="bd ${e[1]}">${{new:"new",again:"again",closed:"closed",quiet:"gone quiet"}[e[1]]}</span><span>${esc(cut(e[1]=="quiet"?e[2]+" "+e[3]:e[3],78))}</span></div>`).join("");
 $("clock").textContent=t<1.1?"STARTING":run?"REPLAY "+fmt(now):"LIST READY";$("dot").style.opacity=run&&(t*2|0)%2?.25:1;
 $("k1").textContent=Math.round(k.entries*p).toLocaleString();$("k1s").textContent=run?"reading…":pl(D.shifts,"shift");$("k2").textContent=opened;$("k3").textContent=closed;
 const s4=span(t,6.2,7.4);$("ring").setAttribute("stroke-dasharray",201.06*k.share/100*s4+" 202");$("ring").setAttribute("opacity",s4?1:0);$("k4").textContent=s4?Math.round(k.share*s4)+"%":"–";
 rows.forEach(([r,g,w],j)=>{const s=span(t,6.8+j*.16,7.7+j*.16);r.setAttribute("width",w*s);g.setAttribute("opacity",clamp(s*4-3))});
 const s5=span(t,8.3,9.2);$("row3").style.opacity=.25+.75*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;ends.forEach(([r,v,w])=>{r.setAttribute("width",w*s5);v.setAttribute("opacity",s5>.95?1:0)});
 const s6=span(t,9.4,10.4);$("call").style.opacity=.12+.88*s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;$("callv").textContent=Math.round(k.quiet*s6)+" of "+k.threads}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<13)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
