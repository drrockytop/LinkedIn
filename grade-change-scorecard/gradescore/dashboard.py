"""Self-contained HTML dashboard: `grade-scorecard sample --html out.html`.

The page has no external requests. It replays the week of scanner data with
a sweeping cursor (grade changes light up as they happen), then reveals the
scorecard and lands on the one number that matters: off-spec paper the
machine has already shown it can avoid. Every number comes from core.analyze.
"""
from __future__ import annotations

import html
import json

from .core import Sample, Scorecard, first_look

EVERY = 3  # plot every 3rd sample to keep the page small


def build_data(sc: Scorecard, samples: list[Sample], source: str, cmd: str, top: int = 6) -> dict:
    t0 = sc.start
    off = lambda ts: round((ts - t0).total_seconds() / 60, 1)  # noqa: E731
    hot = sc.pairs[0].pair if sc.pairs and sc.pairs[0].avoidable_tons > 0 else ""
    n = len(sc.changes)
    heavy = [c.minutes for c in sc.changes if c.heavier]
    light = [c.minutes for c in sc.changes if not c.heavier]
    hp = sc.pairs[0] if sc.pairs else None
    return {
        "source": source, "cmd": cmd, "machine": sc.machine, "start": t0.isoformat(),
        "span": off(sc.end), "step": sc.step * EVERY,
        "bw": [round(s.bw, 1) for s in samples[::EVERY]],
        "changes": [{"s": off(c.start), "m": round(c.minutes), "pair": c.pair, "t": round(c.tons, 1),
                     "hot": c.pair == hot, "crew": c.crew} for c in sc.changes],
        "pairs": [{"pair": p.pair, "runs": len(p.runs), "avg": round(p.avg), "best": round(p.best.minutes),
                   "worst": round(p.worst.minutes), "avoid": round(p.avoidable_tons, 1)} for p in sc.pairs[:top]],
        "kpi": {"n": n, "hours": round(sc.change_minutes / 60, 1), "avgmin": round(sc.change_minutes / max(1, n)),
                "tons": round(sc.change_tons), "other": round(sc.other_offspec_tons),
                "avoid": round(sc.per_week(sc.avoidable_tons)), "share": round(sc.avoidable_share),
                "days": round(sc.days, 1)},
        "lim": {"moisture": sum(c.limiting == "moisture" for c in sc.changes),
                "bw": sum(c.limiting == "basis weight" for c in sc.changes)},
        "dir": {"up": round(sum(heavy) / len(heavy)) if heavy else 0, "upn": len(heavy),
                "down": round(sum(light) / len(light)) if light else 0, "downn": len(light)},
        "key": {"pair": hp.pair, "best": round(hp.best.minutes), "worst": round(hp.worst.minutes),
                "look": first_look(hp)} if hp else None,
    }


def render_html(sc: Scorecard, samples: list[Sample], source: str = "", cmd: str = "") -> str:
    d = build_data(sc, samples, source, cmd or "grade-scorecard sample --html dashboard.html")
    data = json.dumps(d, separators=(",", ":"))
    return PAGE.replace("__TITLE__", html.escape(f"Grade Change Scorecard - {source}")).replace("__DATA__", data)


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
.cmd{font:13.5px/1 "DejaVu Sans Mono",monospace;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:8px 12px;display:flex;justify-content:space-between;white-space:pre}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:11px 16px}
.card h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px;display:flex;justify-content:space-between}
.card h3 .r{text-transform:none;letter-spacing:0;color:var(--ink)}
.kpis{display:grid;grid-template-columns:1fr 1fr 1fr 1.55fr;gap:11px}.kpi .v{font-size:37px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.1}
.kpi .v small{font-size:20px;font-weight:600;color:var(--mute);margin-left:3px}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:2px}
.hero{display:flex;gap:14px;align-items:center;border-color:#4A3530}.hero .v{font-size:56px;color:var(--hot);line-height:1}
.tick{font:12.5px/1 "DejaVu Sans Mono",monospace;height:60px;overflow:hidden;margin-top:6px;border-top:1px solid var(--line);padding-top:4px}
.tick div{display:flex;gap:12px;align-items:center;height:18.5px;color:var(--mute)}.tick .t{color:var(--ink);width:84px}.tick .g{width:150px;color:var(--ink)}
.bd{font:600 10px/1 Inter,Arial,sans-serif;padding:3px 7px;border-radius:99px;letter-spacing:.04em;text-transform:uppercase;border:1px solid var(--gray);color:var(--mute)}
.bd.hot{background:var(--hot);border-color:var(--hot);color:#121417}
.row3{display:grid;grid-template-columns:1fr 1fr 1.45fr;gap:11px}.item{display:flex;justify-content:space-between;align-items:baseline;font-size:15px;padding:1px 0}
.item b{font-size:22px;font-variant-numeric:tabular-nums}
.call{display:flex;align-items:center;gap:20px;padding:10px 20px;border:1px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:72px;font-weight:800;color:var(--hot);letter-spacing:-1.5px;line-height:1;font-variant-numeric:tabular-nums;white-space:nowrap}
.call .big small{font-size:34px;font-weight:700;margin-left:4px}.call .txt{font-size:19px;font-weight:600;line-height:1.3}
svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">GC</div><b>Grade Change Scorecard</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Grade changes</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Time to on spec</div><div class="v" id="k2">&ndash;</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Change off-spec</div><div class="v" id="k3">&ndash;</div><div class="s" id="k3s">&nbsp;</div></div>
<div class="card kpi hero"><svg width="88" height="88" viewBox="0 0 96 96"><circle cx="48" cy="48" r="38" fill="none" stroke="#24282D" stroke-width="12"/>
<circle id="ring" cx="48" cy="48" r="38" fill="none" stroke="#E07A5F" stroke-width="12" stroke-linecap="round" transform="rotate(-90 48 48)" stroke-dasharray="0 239"/></svg>
<div><div class="l">Avoidable</div><div class="v" id="k4">&ndash;</div><div class="s" style="white-space:nowrap">of change off-spec, beyond<br>each change's best run</div></div></div></div>
<div class="card"><h3><span>Basis weight, g/m&sup2; &middot; one week</span><span class="r" id="flabel"></span></h3><svg id="tl" width="826" height="124"></svg><div class="tick" id="tick"></div></div>
<div class="card"><h3><span>Change pairs &middot; minutes to on spec</span><span style="text-transform:none;letter-spacing:0">gray best run &middot; color gap to avg &middot; tick worst &middot; dashed all-change avg</span></h3><svg id="pa" width="826" height="138"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Settled last</h3><div id="lim"></div></div>
<div class="card"><h3>Heavier vs lighter</h3><div id="dir"></div></div><div class="card"><h3>First look</h3><div id="look" style="font-size:14px;line-height:1.35"></div></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div class="txt" id="callt"></div></div>
<div class="foot">Synthetic sample data. Advisory only: findings are prompts for the production meeting, not control settings.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id);
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const T0=new Date(D.start),DAY=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"],p2=n=>String(n).padStart(2,"0");
const fmt=m=>{const d=new Date(T0.getTime()+m*60000);return DAY[d.getDay()]+" "+p2(d.getHours())+":"+p2(d.getMinutes())};
$("src").textContent=D.source;const k=D.kpi,C=D.changes,END=D.span;
// timeline
const tl=$("tl"),W=826,H=124,PT=18,B=H-18,L=34,PW=W-L,xm=m=>L+m/END*PW;
const vals=D.bw,lo=Math.floor((Math.min(...vals)-6)/10)*10,hi=Math.ceil((Math.max(...vals)+4)/10)*10,y=v=>B-(v-lo)/(hi-lo)*(B-PT);
[lo+10,Math.round((lo+hi)/20)*10,hi-10].forEach(v=>{el(tl,"line",{x1:L,x2:W,y1:y(v),y2:y(v),stroke:"#24282D"});el(tl,"text",{x:L-6,y:y(v)+4,"text-anchor":"end","font-size":11,fill:"#959BA2"}).textContent=v});
for(let d=0;d*1440<END;d++){const x=xm(d*1440);if(d)el(tl,"line",{x1:x,x2:x,y1:PT,y2:B,stroke:"#2A2E33"});el(tl,"text",{x:x+4,y:H-3,"font-size":11.5,fill:"#959BA2"}).textContent=fmt(d*1440).slice(0,3)}
const bands=C.map(c=>{const r=el(tl,"rect",{x:xm(c.s),y:PT,width:Math.max(2.5,xm(c.s+c.m)-xm(c.s)),height:B-PT,fill:c.hot?"#E07A5F":"#7D838A",opacity:0});
 el(r,"title",{}).textContent=fmt(c.s)+" "+c.pair+": "+c.m+" min to on spec, "+c.t+" t";return r});
const clip=el(el(tl,"defs",{}),"clipPath",{id:"cp"}),cr=el(clip,"rect",{x:0,y:0,width:0,height:H});
let pd="";vals.forEach((v,i)=>{pd+=(i?"L":"M")+xm(i*D.step).toFixed(1)+" "+y(v).toFixed(1)});
el(tl,"path",{d:pd,fill:"none",stroke:"#B9BDC2","stroke-width":1.3,"clip-path":"url(#cp)","stroke-linejoin":"round"});
const hotl=C.filter(c=>c.hot).map(c=>{const g=el(tl,"g",{opacity:0}),x=xm(c.s+c.m/2);
 el(g,"text",{x:x,y:PT-5,"text-anchor":"middle","font-size":13,"font-weight":700,fill:"#E07A5F"}).textContent=c.m+" min";return[g,c]});
const cur=el(tl,"line",{y1:PT,y2:B,stroke:"#EEEBE4","stroke-width":1.5});
// pairs
const pa=$("pa"),P=D.pairs,rowh=138/P.length,maxm=Math.max(...P.map(p=>p.worst)),X0=150,BW=430,sx=m=>BW*m/maxm,pb=[];
const avgX=X0+sx(k.avgmin),avgL=el(pa,"g",{opacity:0});el(avgL,"line",{x1:avgX,x2:avgX,y1:0,y2:138,stroke:"#EEEBE4","stroke-dasharray":"3 4",opacity:.6});
P.forEach((p,i)=>{const yy=i*rowh,hot=i==0&&p.avoid>0,mid=yy+rowh/2+5;
 el(pa,"text",{x:0,y:mid,"font-size":14,"font-weight":hot?700:400,style:"font-family:DejaVu Sans Mono,monospace"}).textContent=p.pair;
 el(pa,"rect",{x:X0,y:yy+5,height:rowh-10,width:BW,rx:5,fill:"#24282D"});
 const b=el(pa,"rect",{x:X0,y:yy+5,height:rowh-10,width:0,rx:5,fill:"#7D838A"});
 const g=el(pa,"rect",{x:X0,y:yy+5,height:rowh-10,width:0,fill:hot?"#E07A5F":"#5B6067"});
 const w=el(pa,"line",{x1:X0+sx(p.worst),x2:X0+sx(p.worst),y1:yy+3,y2:yy+rowh-3,stroke:hot?"#E07A5F":"#959BA2","stroke-width":2,opacity:0});
 el(g,"title",{}).textContent=p.pair+": avg "+p.avg+" min, best "+p.best+", worst "+p.worst+" ("+p.runs+" runs)";
 const v=el(pa,"text",{x:X0+BW+14,y:mid,"font-size":13.5,"font-weight":hot?700:400,opacity:0});
 v.textContent=p.avg+" vs "+p.best+" min · "+p.avoid.toFixed(1)+" t";pb.push([b,g,w,v,sx(p.best),sx(Math.max(p.avg,p.best))])});
// cards
$("lim").innerHTML=`<div class="item"><span>Moisture</span><b data-n="${D.lim.moisture}">0</b></div><div class="item"><span>Basis weight</span><b data-n="${D.lim.bw}">0</b></div>`;
$("dir").innerHTML=`<div class="item"><span>Heavier (${D.dir.upn})</span><b data-n="${D.dir.up}" data-u=" min">0</b></div><div class="item"><span>Lighter (${D.dir.downn})</span><b data-n="${D.dir.down}" data-u=" min">0</b></div>`;
$("look").innerHTML=D.key?`<div class="mono" style="color:var(--hot);font-weight:700;margin-bottom:3px">${D.key.pair}</div>${D.key.look}`:"";
$("callt").innerHTML=D.key?`of off-spec paper a week this machine already<br>proved it can avoid. <span style="color:var(--hot)">${D.key.pair}</span>: ${D.key.best} min at best, ${D.key.worst} at worst.`:"";
function render(t){const ty=clamp(t/0.9),c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*ty));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1.0?"✓ "+k.n+" changes · "+k.days+" days · "+D.machine:"";
 const rp=span(t,1.1,6.1),now=rp*END;let n=0;while(n<C.length&&C[n].s+C[n].m<=now)n++;
 $("app").style.opacity=span(t,0,.35);cr.setAttribute("width",xm(now));cur.setAttribute("x1",xm(now));cur.setAttribute("x2",xm(now));cur.setAttribute("opacity",t>1.1&&rp<1?.85:0);
 C.forEach((c,i)=>bands[i].setAttribute("opacity",now>=c.s?(c.hot?.9:.45):0));
 hotl.forEach(([g,c])=>g.setAttribute("opacity",now>=c.s+c.m?1:0));
 const hs=C.filter(c=>c.hot&&now>=c.s+c.m);$("flabel").textContent=hs.length&&D.key?D.key.pair+": "+hs.map(c=>c.m+" min").join(", "):"";
 $("clock").textContent=t<1.1?"STARTING":rp<1?"REPLAY "+fmt(now):"SCORECARD READY";$("dot").style.opacity=rp<1&&(t*2|0)%2?.25:1;
 $("k1").textContent=n;$("k1s").innerHTML=rp<1?"replaying&hellip;":"in "+k.days+" days";
 const s2=span(t,6.0,6.9);$("k2").innerHTML=s2?(k.hours*s2).toFixed(1)+"<small>h</small>":"–";$("k2s").textContent=s2>=1?"avg "+k.avgmin+" min per change":" ";
 $("k3").innerHTML=s2?Math.round(k.tons*s2)+"<small>t</small>":"–";$("k3s").textContent=s2>=1?"+ "+k.other+" t outside changes":" ";
 $("tick").innerHTML=C.slice(Math.max(0,n-3),n).reverse().map(e=>`<div><span class="t">${fmt(e.s)}</span><span class="g">${e.pair}</span><span>on spec in ${e.m} min · ${e.t} t</span><span class="bd ${e.hot?"hot":""}">${e.hot?"top gap":"crew "+e.crew}</span></div>`).join("");
 avgL.setAttribute("opacity",span(t,6.3,6.9));
 pb.forEach(([b,g,w,v,bx,ax],i)=>{const s=span(t,6.4+i*.15,7.3+i*.15);b.setAttribute("width",bx*s);g.setAttribute("x",150+bx*s);g.setAttribute("width",Math.max(0,(ax-bx))*span(t,7.0+i*.15,7.8+i*.15));
  w.setAttribute("opacity",s>.9?1:0);v.setAttribute("opacity",s>.85?1:0)});
 const s4=span(t,7.6,8.7);$("ring").setAttribute("stroke-dasharray",(2.3876*k.share*s4)+" 239");$("ring").setAttribute("opacity",s4?1:0);$("k4").textContent=s4?Math.round(k.share*s4)+"%":"–";
 const s5=span(t,8.5,9.4);$("row3").style.opacity=.25+.75*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;
 document.querySelectorAll("[data-n]").forEach(x=>x.textContent=Math.round(x.dataset.n*s5)+(x.dataset.u||""));
 const s6=span(t,9.6,10.5);$("call").style.opacity=s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;$("callv").innerHTML=Math.round(k.avoid*s6)+"<small>t</small>";}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<13)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
