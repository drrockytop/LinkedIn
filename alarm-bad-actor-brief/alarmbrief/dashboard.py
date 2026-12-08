"""Self-contained HTML dashboard for a Brief: `alarm-brief journal.csv --html out.html`.

The page has no external requests. It plays a short replay of the journal
(alarms per hour, live event ticker, bad-actor Pareto) and then holds on the
final brief. Every number comes from the same analysis as the text report.
"""
from __future__ import annotations

import html
import json
from collections import Counter

from .core import Brief, Event


def build_data(b: Brief, events: list[Event], source: str = "", top: int = 6) -> dict:
    grid = b.start.replace(hour=0, minute=0, second=0, microsecond=0)
    hours = max(1, int((b.end - grid).total_seconds() // 3600) + 1)
    alarms = [e for e in events if e.state == "ALM"]
    per_hour = Counter(int((a.ts - grid).total_seconds() // 3600) for a in alarms)
    off = lambda ts: int((ts - grid).total_seconds())  # noqa: E731
    return {
        "source": source,
        "cmd": f"alarm-brief {source.split(' ')[0] or 'journal.csv'} --html dashboard.html",
        "start": grid.isoformat(),
        "hours": hours,
        "per_hour": [per_hour.get(h, 0) for h in range(hours)],
        "events": [[off(a.ts), a.tag, a.priority] for a in alarms],
        "kpi": {"total": b.total, "avg": round(b.avg_per_10min, 2), "peak": b.peak_10min,
                "tags": b.tags, "per_hour_avg": round(b.total / hours, 1), "days": round((b.end - b.start).total_seconds() / 86400, 1)},
        "actors": [{"tag": s.tag, "desc": s.description, "count": s.count,
                    "share": round(s.share, 1), "cum": round(s.cum_share, 1), "note": s.notes[0]}
                   for s in b.bad_actors[:top]],
        "floods": [{"s": off(s), "e": off(e), "n": n, "lead": lead[:2]} for s, e, n, lead in b.floods],
        "standing": [{"tag": t, "desc": d, "h": round(dur.total_seconds() / 3600, 1)}
                     for t, d, _, dur in b.standing[:3]],
        "chatter": [{"tag": t, "n": n} for t, n in b.chattering[:3]],
        "conseq": [{"a": a, "b": c, "r": round(r * 100)} for a, c, r, _ in b.consequential[:2]],
        "mix": {p: round(v) for p, v in b.priority_mix.items()},
    }


def render_html(b: Brief, events: list[Event], source: str = "") -> str:
    data = json.dumps(build_data(b, events, source), separators=(",", ":"))
    return PAGE.replace("__TITLE__", html.escape(f"Alarm Bad-Actor Brief - {source}")).replace("__DATA__", data)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{--bg:#121417;--panel:#1B1E22;--line:#2A2E33;--track:#24282D;--ink:#EEEBE4;--mute:#959BA2;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:14px 18px;display:grid;gap:9px}.mono{font-family:"DejaVu Sans Mono",Menlo,monospace}.mute{color:var(--mute)}
.bar{display:flex;justify-content:space-between;align-items:center}.brand{display:flex;gap:10px;align-items:center}
.logo{width:30px;height:30px;border-radius:8px;background:var(--hot);display:grid;place-items:center;font:700 13px/1 "DejaVu Sans Mono",monospace;color:#121417}
.brand b{font-size:18px}.chip{font-size:12.5px;padding:3px 9px;border:1px solid var(--line);border-radius:99px;color:var(--mute)}
.pill{font:600 12.5px/1 "DejaVu Sans Mono",monospace;padding:7px 11px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center;min-width:206px;justify-content:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}
.cmd{font:13.5px/1 "DejaVu Sans Mono",monospace;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:10px 12px;display:flex;justify-content:space-between;white-space:pre}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:13px 16px}
.card h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:8px;display:flex;justify-content:space-between}
.kpis{display:grid;grid-template-columns:1fr 1fr 1fr 1.25fr;gap:11px}.kpi .v{font-size:42px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.1}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:2px}
.gauge{display:flex;gap:12px;align-items:center}.gauge .v{font-size:30px}
.tick{font:12.5px/1 "DejaVu Sans Mono",monospace;height:68px;overflow:hidden;margin-top:6px;border-top:1px solid var(--line);padding-top:5px}
.tick div{display:flex;gap:12px;align-items:center;height:21px;color:var(--mute)}.tick .t{color:var(--ink);width:118px}.tick .g{width:88px;color:var(--ink)}
.bd{font:600 10px/1 Inter,Arial,sans-serif;padding:3px 7px;border-radius:99px;letter-spacing:.04em;text-transform:uppercase}
.bd.High{background:var(--hot);color:#121417}.bd.Medium{border:1px solid var(--hot);color:var(--hot)}.bd.Low{border:1px solid var(--gray);color:var(--mute)}
.row3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:11px}.item{display:flex;justify-content:space-between;font-size:15px;padding:2px 0}
.call{display:flex;align-items:center;gap:16px;padding:12px 18px;border:1px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:36px;font-weight:800;color:var(--hot);letter-spacing:-.5px}.call .txt{font-size:18px;font-weight:600;line-height:1.3}
svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">AB</div><b>Alarm Bad-Actor Brief</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Alarms</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Avg / 10 min</div><div class="v" id="k2">&ndash;</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Peak 10 min</div><div class="v" id="k3">&ndash;</div><div class="s">alarms in one window</div></div>
<div class="card kpi gauge"><svg width="78" height="78" viewBox="0 0 78 78"><circle cx="39" cy="39" r="32" fill="none" stroke="#24282D" stroke-width="9"/>
<circle id="ring" cx="39" cy="39" r="32" fill="none" stroke="#E07A5F" stroke-width="9" stroke-linecap="round" transform="rotate(-90 39 39)" stroke-dasharray="0 201"/></svg>
<div><div class="l">Top 2 tags</div><div class="v" id="k4">&ndash;</div><div class="s">of all alarms</div></div></div></div>
<div class="card"><h3><span>Alarms per hour</span><span id="flabel" style="text-transform:none;letter-spacing:0;color:var(--ink)"></span></h3><svg id="tl" width="826" height="116"></svg><div class="tick" id="tick"></div></div>
<div class="card"><h3><span>Bad actors</span><span style="text-transform:none;letter-spacing:0">count &middot; share &middot; cumulative</span></h3><svg id="pa" width="826" height="156"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Standing &gt; 24 h</h3><div id="st"></div></div>
<div class="card"><h3>Chattering / paired</h3><div id="ch"></div></div><div class="card"><h3>Priority mix vs target</h3><svg id="mx" width="232" height="92"></svg></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div class="txt">of every alarm comes from two tags,<br><span class="mute" style="font-weight:500">while the average rate reads acceptable.</span></div></div>
<div class="foot">Synthetic sample data. Advisory only: review every change through operations and MOC.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id);
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const T0=new Date(D.start),DAY=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"],p2=n=>String(n).padStart(2,"0");
const fmt=s=>{const d=new Date(T0.getTime()+s*1000);return DAY[d.getDay()]+" "+p2(d.getHours())+":"+p2(d.getMinutes())};
$("src").textContent=D.source;
const flood=new Set();D.floods.forEach(f=>{for(let h=Math.floor(f.s/3600);h<Math.ceil(f.e/3600);h++)flood.add(h)});
const tl=$("tl"),W=826,H=116,B=H-18,bw=W/D.hours,mx=Math.max(...D.per_hour),sy=(B-8)/mx,bars=[];
for(let d=0;d<D.hours/24;d++){if(d)el(tl,"line",{x1:d*24*bw,x2:d*24*bw,y1:0,y2:B,stroke:"#2A2E33"});el(tl,"text",{x:d*24*bw+4,y:H-3,"font-size":11.5,fill:"#959BA2"}).textContent=fmt(d*86400).slice(0,3)}
const avgY=B-D.kpi.per_hour_avg*sy,avg=el(tl,"g",{opacity:0});el(avg,"line",{x1:0,x2:W,y1:avgY,y2:avgY,stroke:"#EEEBE4","stroke-dasharray":"3 4","stroke-width":1,opacity:.55});
el(tl,"line",{x1:W-96,x2:W-74,y1:H-7,y2:H-7,stroke:"#EEEBE4","stroke-dasharray":"3 4",opacity:.7});el(tl,"text",{x:W,y:H-3,"text-anchor":"end","font-size":11.5,fill:"#959BA2"}).textContent="avg "+D.kpi.per_hour_avg+" / h";
D.per_hour.forEach((c,h)=>{const r=el(tl,"rect",{x:h*bw+.6,width:Math.max(1,bw-1.2),y:B,height:0,rx:1.5,fill:flood.has(h)?"#E07A5F":"#7D838A"});
 el(r,"title",{}).textContent=fmt(h*3600)+": "+c+" alarms";bars.push([r,c*sy])});
const fl=D.floods[0],fx=fl?(Math.floor(fl.s/3600)+.5)*bw:0,fpk=fl?Math.max(...D.per_hour.slice(Math.floor(fl.s/3600),Math.ceil(fl.e/3600)))*sy:0;
const ring1=el(tl,"circle",{cx:fx,cy:B-fpk,r:0,fill:"none",stroke:"#E07A5F","stroke-width":2,opacity:0});
const cur=el(tl,"line",{y1:0,y2:B,stroke:"#EEEBE4","stroke-width":1.5});
const pa=$("pa"),N=D.actors.length,rowh=156/N,maxc=D.actors[0].count,X0=118,BW=420,pbars=[];
D.actors.forEach((a,i)=>{const y=i*rowh,hot=i<2;el(pa,"text",{x:0,y:y+rowh/2+5,"font-size":13,fill:"#959BA2"}).textContent=i+1;
 el(pa,"text",{x:20,y:y+rowh/2+5,"font-size":14.5,"font-weight":hot?700:400,style:"font-family:DejaVu Sans Mono,monospace"}).textContent=a.tag;
 el(pa,"rect",{x:X0,y:y+5,height:rowh-10,width:BW,rx:5,fill:"#24282D"});
 const r=el(pa,"rect",{x:X0,y:y+5,height:rowh-10,width:0,rx:5,fill:hot?"#E07A5F":"#7D838A"});el(r,"title",{}).textContent=a.tag+" "+a.desc+": "+a.count;
 const v=el(pa,"text",{x:X0+BW+12,y:y+rowh/2+5,"font-size":13.5,opacity:0});v.textContent=a.count+" · "+a.share+"% · "+a.cum+"%";
 const n=el(pa,"text",{x:X0+10,y:y+rowh/2+5,"font-size":12.5,"font-weight":600,fill:"#121417",opacity:0});n.textContent=hot?a.note.split(":")[0]:"";pbars.push([r,v,n,BW*a.count/maxc])});
const st=$("st");st.innerHTML=D.standing.map(s=>`<div class="item"><span class="mono">${s.tag}</span><span class="mono" data-h="${s.h}">0 h</span></div><div class="mute" style="font-size:12.5px;margin-bottom:5px">${s.desc}</div>`).join("")||"<div class=mute>none</div>";
$("ch").innerHTML=D.chatter.map(c=>`<div class="item"><span class="mono">${c.tag}</span><span>${c.n} bursts</span></div>`).join("")+D.conseq.map(c=>`<div class="item"><span class="mono">${c.a}&rarr;${c.b}</span><span>${c.r}%</span></div>`).join("");
const mxs=$("mx"),TG={Low:80,Medium:15,High:5},mb=[];Object.keys(TG).forEach((p,i)=>{const y=i*30;el(mxs,"text",{x:0,y:y+17,"font-size":13.5}).textContent=p;
 el(mxs,"rect",{x:66,y:y+6,height:14,width:80,rx:4,fill:"#24282D"});
 const r=el(mxs,"rect",{x:66,y:y+6,height:14,width:0,rx:4,fill:D.mix[p]>TG[p]+5?"#E07A5F":"#7D838A"});el(mxs,"line",{x1:66+TG[p]*.8,x2:66+TG[p]*.8,y1:y+2,y2:y+24,stroke:"#EEEBE4","stroke-width":2});
 const v=el(mxs,"text",{x:154,y:y+17,"font-size":12.5,opacity:0});v.textContent=D.mix[p]+"% vs "+TG[p]+"%";mb.push([r,v,D.mix[p]*.8])});
const k=D.kpi,ev=D.events,END=D.hours*3600,top2=D.actors.length>1?D.actors[1].cum:0;
function render(t){const ty=clamp(t/0.9),c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*ty));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1.0?"✓ "+k.total+" alarms · "+k.tags+" tags · "+k.days+" days":"";
 const rp=span(t,1.1,6.1),now=rp*END;let n=0;while(n<ev.length&&ev[n][0]<=now)n++;
 $("app").style.opacity=span(t,0,.35);cur.setAttribute("x1",now/3600*bw);cur.setAttribute("x2",now/3600*bw);cur.setAttribute("opacity",t>1.1&&rp<1?.85:0);
 bars.forEach(([r,h],i)=>{const g=clamp((now-i*3600)/5400);r.setAttribute("height",h*g);r.setAttribute("y",B-h*g)});
 const fseen=fl&&now>=fl.s,fa=fseen?Math.max(0,t-(1.1+5*fl.s/END)):0;ring1.setAttribute("opacity",fseen?Math.max(0,1-(fa%1.2)/1.2)*.9:0);ring1.setAttribute("r",fseen?4+(fa%1.2)*14:0);
 $("flabel").textContent=fseen?"Flood "+fmt(fl.s)+" · "+fl.n+" alarms · led by "+fl.lead[0]:"";avg.setAttribute("opacity",span(t,6.0,6.6));
 $("clock").textContent=t<1.1?"STARTING":rp<1?"REPLAY "+fmt(now):"BRIEF READY";$("dot").style.opacity=rp<1&&(t*2|0)%2?.25:1;
 $("k1").textContent=n.toLocaleString();$("k1s").innerHTML=rp<1?"counting&hellip;":k.tags+" tags &middot; "+k.days+" days";
 const s2=span(t,6.0,6.9);$("k2").textContent=s2?(k.avg*s2).toFixed(2):"–";$("k2s").textContent=s2>=1?(k.avg<=1?"reads acceptable":k.avg<=2?"manageable":"high"):" ";
 $("k3").textContent=s2?Math.round(k.peak*s2):"–";
 $("tick").innerHTML=ev.slice(Math.max(0,n-3),n).reverse().map(e=>`<div><span class="t">${fmt(e[0])}</span><span class="g">${e[1]}</span><span class="bd ${e[2]}">${e[2]}</span></div>`).join("");
 pbars.forEach(([r,v,nt,w],i)=>{const g=span(t,6.4+i*.16,7.3+i*.16);r.setAttribute("width",w*g);v.setAttribute("opacity",g>.85?1:0);nt.setAttribute("opacity",g>.95?1:0)});
 const s4=span(t,7.4,8.6);$("ring").setAttribute("stroke-dasharray",(2.0106*top2*s4)+" 201");$("ring").setAttribute("opacity",s4?1:0);$("k4").textContent=s4?(top2*s4).toFixed(1)+"%":"–";
 const s5=span(t,8.4,9.4);$("row3").style.opacity=.28+.72*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;
 st.querySelectorAll("[data-h]").forEach(x=>x.textContent=(x.dataset.h*s5).toFixed(1)+" h");
 mb.forEach(([r,v,w])=>{r.setAttribute("width",w*s5);v.setAttribute("opacity",s5>.95?1:0)});
 const s6=span(t,9.6,10.5);$("call").style.opacity=s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;$("callv").textContent=(top2*s6).toFixed(1)+"%";}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<12)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
