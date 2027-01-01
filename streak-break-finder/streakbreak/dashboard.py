"""Self-contained HTML dashboard: `streak-break LOG.csv --html out.html`.

No external requests. The page replays the habit log day by day (a grid of
check-ins with a live feed of misses), then shows how often you came back
after one miss versus two in a row, why you missed, and where long breaks
started. Every number comes from the same Report as the text output.
"""
from __future__ import annotations

import html
import json

from .core import LONG_BREAK, NO_NOTE, UNCLEAR, WEEKDAYS, Report


def _short(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def build_data(r: Report, source: str = "") -> dict:
    off = lambda d: (d - r.start).days  # noqa: E731
    long_cells = {(x.habit, off(x.start) + i) for x in r.long_runs for i in range(x.length)}
    habits = [h.name for h in r.habits]
    back = []
    for k in (1, 2, 3):
        b, n = r.back_after(k)
        back.append({"k": k, "b": b, "n": n, "pct": round(100 * b / n) if n else 0})
    misses = sorted(((off(d.day), h, d.note, d.reason) for h, days in r.log.items() for d in days if not d.done),
                    key=lambda m: (m[0], habits.index(m[1])))
    wd = r.worst_weekday
    top_reason = next((kv for kv in r.reasons if kv[0] not in (NO_NOTE, UNCLEAR)), ("", 0))
    return {
        "source": source,
        "cmd": "streak-break " + ("sample" if source.startswith("sample") else "habits.csv") + " --html dashboard.html",
        "start": r.start.isoformat(), "days": (r.end - r.start).days + 1, "long": LONG_BREAK,
        "habits": [{"n": h.name, "rate": round(h.rate), "longest": h.longest, "current": h.current,
                    "cells": [0 if not d.done and (h.name, off(d.day)) in long_cells else 1 if not d.done else 2
                              for d in r.log[h.name]],
                    "first": off(r.log[h.name][0].day)} for h in r.habits],
        "breaks": [{"h": habits.index(x.habit), "s": off(x.start), "len": x.length, "why": x.first_reason}
                   for x in r.long_runs],
        "misses": [[o, _short(h, 18), _short(note or "(no note)", 30), why] for o, h, note, why in misses],
        "back": back,
        "reasons": [{"r": k, "n": v} for k, v in r.reasons],
        "weekday": [round(v) for v in r.weekday_miss], "wd": wd, "wd_name": WEEKDAYS[wd],
        "starters": [{"r": k, "n": v} for k, v in r.long_starters[:3]],
        "kpi": {"checkins": r.checkins, "done": r.done, "rate": round(r.done_rate), "misses": r.misses,
                "habits": len(r.habits), "long_n": len(r.long_runs), "long_days": r.long_days,
                "long_share": round(r.long_share), "avg_miss": round(100 - r.done_rate),
                "top_reason": top_reason[0], "top_reason_n": top_reason[1],
                "no_reason": sum(v for k, v in r.reasons if k in (NO_NOTE, UNCLEAR))},
    }


def render_html(r: Report, source: str = "") -> str:
    data = json.dumps(build_data(r, source), separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    return PAGE.replace("__TITLE__", html.escape(f"Streak Break Finder - {source}")).replace("__DATA__", data)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{--bg:#121417;--panel:#1B1E22;--line:#2A2E33;--track:#24282D;--ink:#EEEBE4;--mute:#959BA2;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:12px 18px;display:grid;gap:8px}.mono{font-family:"DejaVu Sans Mono",Menlo,monospace}.mute{color:var(--mute)}
.bar{display:flex;justify-content:space-between;align-items:center}.brand{display:flex;gap:10px;align-items:center}
.logo{width:30px;height:30px;border-radius:8px;background:var(--hot);display:grid;place-items:center;font:700 13px/1 "DejaVu Sans Mono",monospace;color:#121417}
.brand b{font-size:18px}.chip{font-size:12.5px;padding:3px 9px;border:1px solid var(--line);border-radius:99px;color:var(--mute)}
.pill{font:600 12.5px/1 "DejaVu Sans Mono",monospace;padding:7px 11px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center;min-width:206px;justify-content:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}
.cmd{font:13.5px/1 "DejaVu Sans Mono",monospace;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:10px 12px;display:flex;justify-content:space-between;white-space:pre}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:10px 16px}
.card h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px;display:flex;justify-content:space-between}
.card h3 .r{text-transform:none;letter-spacing:0}
.kpis{display:grid;grid-template-columns:.85fr .85fr 1fr 1.6fr;gap:11px}.kpi .v{font-size:34px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.1}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:2px}
.gauge{display:flex;gap:14px;align-items:center;border-color:#4A3A35}.gauge .v{font-size:46px;color:var(--hot)}
.tick{font:12.5px/1 "DejaVu Sans Mono",monospace;height:59px;overflow:hidden;margin-top:4px;border-top:1px solid var(--line);padding-top:4px}
.tick div{display:flex;gap:12px;align-items:center;height:19px;color:var(--mute)}.tick .t{color:var(--ink);width:92px}.tick .g{width:170px;color:var(--ink)}.tick .nt{width:280px;overflow:hidden;white-space:nowrap}
.bd{font:600 10px/1 Inter,Arial,sans-serif;padding:3px 7px;border-radius:99px;letter-spacing:.04em;text-transform:uppercase;border:1px solid var(--gray);color:var(--mute)}.bd.hot{background:var(--hot);border-color:var(--hot);color:#121417}
.two{display:grid;grid-template-columns:1.1fr 1fr;gap:11px}
.row3{display:grid;grid-template-columns:1fr 1fr 1.1fr;gap:11px}.item{display:flex;justify-content:space-between;font-size:13.5px;padding:1px 0;gap:8px}
.big3{font-size:23px;font-weight:700;font-variant-numeric:tabular-nums;margin-bottom:3px}
.call{display:flex;align-items:center;gap:20px;padding:8px 20px;border:1.5px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:76px;font-weight:800;color:var(--hot);letter-spacing:-1.5px;line-height:1;font-variant-numeric:tabular-nums}.call .txt{font-size:21px;font-weight:650;line-height:1.28}
svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">SB</div><b>Streak Break Finder</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Check-ins</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Done</div><div class="v" id="k2">&ndash;</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Back after 1 miss</div><div class="v" id="k3">&ndash;</div><div class="s" id="k3s">&nbsp;</div></div>
<div class="card kpi gauge"><svg width="86" height="86" viewBox="0 0 86 86"><circle cx="43" cy="43" r="35" fill="none" stroke="#24282D" stroke-width="11"/>
<circle id="ring" cx="43" cy="43" r="35" fill="none" stroke="#E07A5F" stroke-width="11" stroke-linecap="round" transform="rotate(-90 43 43)" stroke-dasharray="0 220"/></svg>
<div><div class="l">Back after 2 in a row</div><div class="v" id="k4">&ndash;</div><div class="s" id="k4s">came back the next day</div></div></div></div>
<div class="card"><h3><span>Every check-in, day by day</span><span class="r" id="tlabel"></span></h3><svg id="tl" width="826" height="172"></svg><div class="tick" id="tick"></div></div>
<div class="two"><div class="card"><h3><span>Back the next day, after&hellip;</span><span class="r">dashed: your normal day</span></h3><svg id="bk" width="420" height="104"></svg></div>
<div class="card"><h3><span>Why you missed</span><span class="r" id="rsr">from your notes</span></h3><svg id="rs" width="380" height="104"></svg></div></div>
<div class="row3" id="row3"><div class="card"><h3>Worst weekday</h3><div class="big3" id="c1"></div><svg id="wk" width="232" height="50"></svg></div>
<div class="card"><h3>Longest streak</h3><div id="c2"></div></div>
<div class="card"><h3>What started long breaks</h3><div class="big3" id="c3"></div><div id="c3l"></div></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div class="txt" id="callt"></div></div>
<div class="foot">Synthetic sample data: four made-up habits over eight weeks. Patterns in your own log are yours to judge.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id);
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const T0=new Date(D.start+"T12:00:00"),DW=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"],MO=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const dt=o=>new Date(T0.getTime()+o*86400000),fmt=o=>{const d=dt(o);return DW[d.getDay()]+" "+MO[d.getMonth()]+" "+d.getDate()},K=D.kpi;
$("src").textContent=D.source;
const tl=$("tl"),W=826,LX=150,RX=44,CW=(W-LX-RX)/D.days,NH=D.habits.length,RH=Math.min(34,140/NH),GY=14,AX=GY+NH*RH;
for(let o=0;o<D.days;o++){if(dt(o).getDay()===1){el(tl,"text",{x:LX+o*CW+1,y:AX+14,"font-size":11,fill:"#959BA2"}).textContent=MO[dt(o).getMonth()]+" "+dt(o).getDate()}}
el(tl,"text",{x:W,y:10,"text-anchor":"end","font-size":11,fill:"#959BA2"}).textContent="done";
const cells=[];D.habits.forEach((h,i)=>{const y=GY+i*RH;
 el(tl,"text",{x:0,y:y+RH/2+4.5,"font-size":13.5}).textContent=h.n;
 h.cells.forEach((c,j)=>{const o=h.first+j,r=el(tl,"rect",{x:LX+o*CW+1,y:y+4,width:CW-2,height:RH-8,rx:2.5,fill:"#24282D",opacity:0});
  el(r,"title",{}).textContent=h.n+" · "+fmt(o)+" · "+(c===2?"done":c===0?"missed (long break)":"missed");cells.push([r,o,c])});
 const pv=el(tl,"text",{x:W,y:y+RH/2+4.5,"text-anchor":"end","font-size":13.5,"font-weight":600,opacity:0});pv.textContent=h.rate+"%";h.pv=pv});
const blab=D.breaks.map(b=>{const x=LX+(b.s+b.len/2)*CW,y=GY+b.h*RH+RH/2+4,t=el(tl,"text",{x,y,"text-anchor":"middle","font-size":11.5,"font-weight":700,fill:"#121417",opacity:0});t.textContent=b.len+"d";return t});
const cur=el(tl,"line",{y1:GY,y2:AX,stroke:"#EEEBE4","stroke-width":1.5});
const bk=$("bk"),BX=104,BWd=200,bb=[];const bh=104/D.back.length;
const refX=BX+BWd*K.rate/100;
D.back.forEach((b,i)=>{const y=i*bh,hot=b.k===2,lab=b.k===1?"1 miss":b.k===2?"2 in a row":"3 in a row";
 el(bk,"text",{x:0,y:y+bh/2+5,"font-size":14,"font-weight":hot?700:400,fill:hot?"#EEEBE4":"#959BA2"}).textContent=lab;
 el(bk,"rect",{x:BX,y:y+5,height:bh-10,width:BWd,rx:4,fill:"#24282D"});
 const r=el(bk,"rect",{x:BX,y:y+5,height:bh-10,width:0,rx:4,fill:hot?"#E07A5F":"#7D838A"});el(r,"title",{}).textContent=b.b+" of "+b.n+" times";
 const v=el(bk,"text",{x:BX+BWd+10,y:y+bh/2+5,"font-size":14,"font-weight":700,opacity:0});v.innerHTML=b.pct+"% <tspan fill='#959BA2' font-weight='400' font-size='12'>"+b.b+" of "+b.n+"</tspan>";bb.push([r,v,BWd*b.pct/100])});
const ref=el(bk,"g",{opacity:0});el(ref,"line",{x1:refX,x2:refX,y1:0,y2:104,stroke:"#EEEBE4","stroke-dasharray":"3 3","stroke-width":1.5});
const rs=$("rs"),RN=Math.min(D.reasons.length,6),rh=104/RN,RX0=104,RBW=210,maxr=Math.max(...D.reasons.map(r=>r.n)),rb=[];
D.reasons.slice(0,RN).forEach((x,i)=>{const y=i*rh,hot=x.r===K.top_reason;
 el(rs,"text",{x:0,y:y+rh/2+4.5,"font-size":13,"font-weight":hot?700:400,fill:hot?"#EEEBE4":"#959BA2"}).textContent=x.r;
 const r=el(rs,"rect",{x:RX0,y:y+2.5,height:rh-5,width:0,rx:3,fill:hot?"#E07A5F":"#7D838A"});
 const v=el(rs,"text",{x:RX0+6,y:y+rh/2+4.5,"font-size":12.5,"font-weight":600,opacity:0});v.textContent=x.n;rb.push([r,v,RBW*x.n/maxr])});
const wk=$("wk"),wb=[],mxw=Math.max(...D.weekday);["M","T","W","T","F","S","S"].forEach((l,i)=>{const x=i*33,hot=i===D.wd;
 el(wk,"text",{x:x+11,y:49,"text-anchor":"middle","font-size":11,fill:hot?"#EEEBE4":"#959BA2","font-weight":hot?700:400}).textContent=l;
 const r=el(wk,"rect",{x,y:36,width:22,height:0,rx:3,fill:hot?"#E07A5F":"#7D838A"});el(r,"title",{}).textContent=D.weekday[i]+"% missed";wb.push([r,34*D.weekday[i]/mxw])});
const avgY=36-34*K.avg_miss/mxw;el(wk,"line",{x1:0,x2:230,y1:avgY,y2:avgY,stroke:"#EEEBE4","stroke-dasharray":"3 3",opacity:.6});
$("c1").innerHTML=D.wd_name+" <span class=mute style='font-size:14px;font-weight:500'>"+D.weekday[D.wd]+"% missed vs "+K.avg_miss+"% avg</span>";
$("c2").innerHTML=D.habits.map(h=>`<div class="item"><span>${h.n}</span><span class="mono">${h.longest} d</span></div>`).join("");
const st=D.starters[0];$("c3").innerHTML=st?st.r+" <span class=mute style='font-size:14px;font-weight:500'>"+st.n+" of "+K.long_n+"</span>":"none";
$("c3l").innerHTML=D.starters.slice(1).map(s=>`<div class="item"><span>${s.r}</span><span class="mute">${s.n}</span></div>`).join("")+`<div class="item"><span class="mute">${K.long_n} breaks of ${D.long}+ days</span><span class="mute">${K.long_share}% of misses</span></div>`;
const b1=D.back[0],b2=D.back[1];
$("callt").innerHTML=`of the time you came back after missing twice in a row.<br><span class="mute" style="font-weight:500;font-size:17px">After one miss it was ${b1.pct}%. Breaks of ${D.long}+ days held ${K.long_share}% of every missed day.</span>`;
const ms=D.misses;$("rsr").textContent="from your notes · "+K.no_reason+" unclear";
function render(t){const ty=clamp(t/0.9),c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*ty));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1.0?"✓ "+K.checkins+" check-ins · "+K.habits+" habits · "+D.days+" days":"";
 const rp=span(t,1.1,6.0),now=rp*D.days;let n=0;while(n<ms.length&&ms[n][0]<now)n++;
 $("app").style.opacity=span(t,0,.35);const cx=LX+Math.min(now,D.days)*CW;cur.setAttribute("x1",cx);cur.setAttribute("x2",cx);cur.setAttribute("opacity",t>1.1&&rp<1?.85:0);
 const res=span(t,6.0,6.8);let seen=0,doneN=0;
 cells.forEach(([r,o,c])=>{const g=clamp((now-o)*1.5);if(g>0){seen++;if(c===2)doneN++}r.setAttribute("opacity",g);
  r.setAttribute("fill",c===2?"#7D838A":c===0&&res>0?"#E07A5F":c===0?"#5A4A45":"#24282D");r.setAttribute("stroke",c!==2?"#5F656C":"none");r.setAttribute("stroke-width",c!==2?1:0)});
 blab.forEach(b=>b.setAttribute("opacity",res>.6?1:0));D.habits.forEach(h=>h.pv.setAttribute("opacity",res>.5?1:0));
 $("tlabel").textContent=rp<1&&rp>0?fmt(Math.min(D.days-1,Math.floor(now))):res>0?"orange: breaks of "+D.long+"+ days in a row":"";
 $("clock").textContent=t<1.1?"STARTING":rp<1?"REPLAY "+fmt(Math.min(D.days-1,Math.floor(now))).toUpperCase():"REPORT READY";$("dot").style.opacity=rp<1&&(t*2|0)%2?.25:1;
 $("k1").textContent=seen;$("k1s").innerHTML=rp<1?"reading&hellip;":K.habits+" habits &middot; "+D.days+" days";
 const s2=span(t,6.1,7.0);$("k2").textContent=s2?Math.round(K.rate*s2)+"%":"–";$("k2s").textContent=s2>=1?K.done+" of "+K.checkins:" ";
 $("k3").textContent=s2?Math.round(b1.pct*s2)+"%":"–";$("k3s").textContent=s2>=1?b1.b+" of "+b1.n+" times":" ";
 $("tick").innerHTML=ms.slice(Math.max(0,n-3),n).reverse().map(e=>`<div><span class="t">${fmt(e[0])}</span><span class="g">${e[1]}</span><span class="nt">${e[2]}</span><span class="bd${e[3]===K.top_reason?" hot":""}">${e[3]}</span></div>`).join("");
 bb.forEach(([r,v,w],i)=>{const g=span(t,6.5+i*.2,7.4+i*.2);r.setAttribute("width",w*g);v.setAttribute("opacity",g>.85?1:0)});ref.setAttribute("opacity",span(t,7.2,7.7));
 rb.forEach(([r,v,w],i)=>{const g=span(t,6.9+i*.12,7.8+i*.12);r.setAttribute("width",w*g);v.setAttribute("x",RX0+w*g+6);v.setAttribute("opacity",g>.85?1:0)});
 const s4=span(t,7.6,8.7);$("ring").setAttribute("stroke-dasharray",(2.199*b2.pct*s4)+" 220");$("ring").setAttribute("opacity",s4?1:0);$("k4").textContent=s4?Math.round(b2.pct*s4)+"%":"–";
 $("k4s").textContent=s4>=1?b2.b+" of "+b2.n+" times":"came back the next day";
 const s5=span(t,8.5,9.4);$("row3").style.opacity=.25+.75*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;wb.forEach(([r,h])=>{r.setAttribute("height",h*s5);r.setAttribute("y",36-h*s5)});
 const s6=span(t,9.5,10.5);$("call").style.opacity=s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;$("callv").textContent=Math.round(b2.pct*s6)+"%";}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<13)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
