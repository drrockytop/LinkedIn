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
        "start": grid.isoformat(),
        "hours": hours,
        "per_hour": [per_hour.get(h, 0) for h in range(hours)],
        "events": [[off(a.ts), a.tag, a.priority] for a in alarms],
        "kpi": {"total": b.total, "avg": round(b.avg_per_10min, 2), "peak": b.peak_10min,
                "tags": b.tags, "days": round((b.end - b.start).total_seconds() / 86400, 1)},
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
:root{--bg:#15171A;--panel:#1E2124;--line:#2C3034;--ink:#E9E6DF;--mute:#9AA0A6;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:15px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:18px 20px;display:grid;gap:12px}
.top{display:flex;justify-content:space-between;align-items:center}.top b{font-size:17px}.mute{color:var(--mute)}
.pill{font:600 12px/1 "DejaVu Sans Mono",monospace;padding:6px 10px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.card h3{font-size:13px;font-weight:600;color:var(--mute);letter-spacing:.04em;text-transform:uppercase;margin-bottom:8px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.kpi .v{font-size:34px;font-weight:700;font-variant-numeric:tabular-nums}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}.kpi .s{font-size:12px;color:var(--mute);margin-top:2px}
.tick{font:12.5px/1.6 "DejaVu Sans Mono",monospace;color:var(--mute);height:62px;overflow:hidden;margin-top:6px;border-top:1px solid var(--line);padding-top:6px}
.tick .hi{color:var(--hot)}.row3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}
.item{display:flex;justify-content:space-between;font-size:14px;padding:3px 0}.mono{font-family:"DejaVu Sans Mono",monospace}
.call{font-size:19px;font-weight:600;text-align:center;padding:12px;border:1px solid var(--hot);border-radius:12px;color:var(--ink)}
.call em{color:var(--hot);font-style:normal}svg text{fill:var(--ink);font-family:Inter,Arial,sans-serif}
.fade{transition:none}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:4px 10px;cursor:pointer}
</style></head><body><div class="app" id="app">
<div class="top"><div><b>Alarm Bad-Actor Brief</b> <span class="mute" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">REPLAY</span></div><button id="again">Replay</button></div></div>
<div class="kpis"><div class="card kpi"><div class="l">Alarms</div><div class="v" id="k1">0</div><div class="s" id="k1s"></div></div>
<div class="card kpi"><div class="l">Avg per 10 min</div><div class="v" id="k2">-</div><div class="s" id="k2s"></div></div>
<div class="card kpi"><div class="l">Peak 10 min</div><div class="v" id="k3">-</div><div class="s">alarms in one window</div></div>
<div class="card kpi"><div class="l" id="k4l">Top 2 tags</div><div class="v" id="k4">-</div><div class="s">share of all alarms</div></div></div>
<div class="card"><h3>Alarms per hour</h3><svg id="tl" width="826" height="140"></svg><div class="tick" id="tick"></div></div>
<div class="card"><h3>Bad actors <span style="text-transform:none" class="mute">(count, share, cumulative)</span></h3><svg id="pa" width="826" height="186"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Standing &gt; 24 h</h3><div id="st"></div></div>
<div class="card"><h3>Chattering / paired</h3><div id="ch"></div></div><div class="card"><h3>Priority mix vs ~target</h3><svg id="mx" width="232" height="96"></svg></div></div>
<div class="call" id="call">Average rate reads OK. <em id="callv"></em> of every alarm comes from two tags.</div>
<div class="mute" style="font-size:12px;text-align:center">Synthetic sample data. Advisory only: review every change through operations and MOC.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id);
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const T0=new Date(D.start),DAY=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
const fmt=s=>{const d=new Date(T0.getTime()+s*1000);return DAY[d.getDay()]+" "+String(d.getHours()).padStart(2,"0")+":"+String(d.getMinutes()).padStart(2,"0")};
$("src").textContent=" "+D.source;
const flood=new Set();D.floods.forEach(f=>{for(let h=Math.floor(f.s/3600);h<Math.ceil(f.e/3600);h++)flood.add(h)});
const tl=$("tl"),W=826,H=140,bw=W/D.hours,mx=Math.max(...D.per_hour),bars=[];
for(let d=1;d<D.hours/24;d++)el(tl,"line",{x1:d*24*bw,x2:d*24*bw,y1:0,y2:H-18,stroke:"#2C3034"});
for(let d=0;d<D.hours/24;d++)el(tl,"text",{x:d*24*bw+4,y:H-3,"font-size":11,fill:"#9AA0A6"}).textContent=fmt(d*86400).slice(0,3);
D.per_hour.forEach((c,h)=>{const r=el(tl,"rect",{x:h*bw+.5,width:Math.max(1,bw-1),y:H-18,height:0,rx:1,fill:flood.has(h)?"#E07A5F":"#7D838A"});
 el(r,"title",{}).textContent=fmt(h*3600)+": "+c+" alarms";bars.push([r,(H-26)*c/mx])});
const fl=D.floods[0],fx=fl?Math.floor(fl.s/3600)*bw:0,fr=fx>W/2,ftag=el(tl,"text",{x:fr?fx-8:fx+bw+8,y:16,"text-anchor":fr?"end":"start","font-size":13,"font-weight":600,opacity:0});
if(fl)ftag.textContent="Flood "+fmt(fl.s)+" \u00b7 "+fl.n+" alarms \u00b7 "+fl.lead.join(", ");
const cur=el(tl,"line",{y1:0,y2:H-18,stroke:"#E9E6DF","stroke-width":1.5,opacity:.8});
const pa=$("pa"),N=D.actors.length,rowh=186/N,maxc=D.actors[0].count,pbars=[];
D.actors.forEach((a,i)=>{const y=i*rowh,hot=i<2;el(pa,"text",{x:0,y:y+rowh/2+5,"font-size":14,"font-weight":hot?700:400,class:"mono"}).textContent=a.tag;
 const r=el(pa,"rect",{x:96,y:y+4,height:rowh-8,width:0,rx:4,fill:hot?"#E07A5F":"#7D838A"});el(r,"title",{}).textContent=a.tag+" "+a.desc+": "+a.count;
 const v=el(pa,"text",{x:100,y:y+rowh/2+5,"font-size":13,opacity:0});v.textContent=a.count+" \u00b7 "+a.share+"% \u00b7 cum "+a.cum+"%"+(hot?" \u00b7 "+a.note.split(":")[0]:"");pbars.push([r,v,380*a.count/maxc])});
const st=$("st");st.innerHTML=D.standing.map(s=>`<div class="item"><span class="mono">${s.tag}</span><span class="mono" data-h="${s.h}">0 h</span></div><div class="mute" style="font-size:12px;margin-bottom:4px">${s.desc}</div>`).join("")||"<div class=mute>none</div>";
$("ch").innerHTML=D.chatter.map(c=>`<div class="item"><span class="mono">${c.tag}</span><span>${c.n} bursts</span></div>`).join("")+D.conseq.map(c=>`<div class="item"><span class="mono">${c.a} &rarr; ${c.b}</span><span>${c.r}%</span></div>`).join("");
const mxs=$("mx"),TG={Low:80,Medium:15,High:5},mb=[];Object.keys(TG).forEach((p,i)=>{const y=i*32;el(mxs,"text",{x:0,y:y+17,"font-size":13}).textContent=p;
 const r=el(mxs,"rect",{x:66,y:y+5,height:16,width:0,rx:4,fill:D.mix[p]>TG[p]+5?"#E07A5F":"#7D838A"});el(mxs,"line",{x1:66+TG[p],x2:66+TG[p],y1:y+1,y2:y+25,stroke:"#E9E6DF","stroke-width":2});
 const v=el(mxs,"text",{x:66,y:y+17,"font-size":12,opacity:0});v.textContent=D.mix[p]+"% vs "+TG[p]+"%";mb.push([r,v,D.mix[p],TG[p]])});
const k=D.kpi,ev=D.events,END=D.hours*3600;$("callv").textContent=D.actors.length>1?D.actors[1].cum+"%":"";$("k4").textContent="";
function render(t){const rp=span(t,1.0,6.0),now=rp*END;let n=0;while(n<ev.length&&ev[n][0]<=now)n++;
 $("app").style.opacity=span(t,0,.5);cur.setAttribute("x1",now/3600*bw);cur.setAttribute("x2",now/3600*bw);cur.setAttribute("opacity",rp<1?.8:0);
 bars.forEach(([r,h],i)=>{const vis=i*3600<now?1:0;r.setAttribute("height",h*vis);r.setAttribute("y",H-18-h*vis)});
 if(fl)ftag.setAttribute("opacity",now>=fl.s?1:0);$("clock").textContent=rp<1?"REPLAY "+fmt(now):"BRIEF READY";$("dot").style.opacity=rp<1&&(t*2|0)%2?.3:1;
 $("k1").textContent=n;$("k1s").textContent=rp<1?"counting":k.tags+" tags, "+k.days+" days";
 const s2=span(t,6.0,6.8);$("k2").textContent=s2?(k.avg*s2).toFixed(2):"-";$("k2s").textContent=s2>=1?(k.avg<=1?"reads acceptable":k.avg<=2?"manageable":"high"):"";
 $("k3").textContent=s2?Math.round(k.peak*s2):"-";
 $("tick").innerHTML=ev.slice(Math.max(0,n-3),n).reverse().map(e=>`<div${fl&&e[0]>=fl.s&&e[0]<fl.e?' class="hi"':""}>${fmt(e[0])}  ${e[1].padEnd(9)} ${e[2]}</div>`).join("");
 pbars.forEach(([r,v,w],i)=>{const g=span(t,6.4+i*.18,7.2+i*.18);r.setAttribute("width",w*g);v.setAttribute("x",96+w*g+8);v.setAttribute("opacity",g>.9?1:0)});
 const s4=span(t,7.6,8.4);$("k4").textContent=s4?(D.actors[1].cum*s4).toFixed(1)+"%":"-";
 const s5=span(t,8.2,9.2);$("row3").style.opacity=.3+.7*s5;$("row3").style.transform=`translateY(${(1-s5)*12}px)`;
 st.querySelectorAll("[data-h]").forEach(x=>x.textContent=(x.dataset.h*s5).toFixed(1)+" h");
 mb.forEach(([r,v,w,g])=>{r.setAttribute("width",w*s5);v.setAttribute("x",66+Math.max(w,g)+8);v.setAttribute("opacity",s5>.95?1:0)});
 const s6=span(t,9.4,10.2);$("call").style.opacity=s6;$("call").style.transform=`scale(${.96+.04*s6})`;}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<11)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
