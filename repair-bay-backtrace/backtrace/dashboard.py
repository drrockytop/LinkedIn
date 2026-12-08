"""Self-contained HTML dashboard: `backtrace sample --html dashboard.html`.

The page makes no network requests. It replays the repair log unit by unit
(notes dropping into station lanes, repeat clusters lighting up), then holds
on the brief. Every number comes from the same analysis as the text report.
"""

import html
import json

from . import core
from . import rules as R


def build_data(rows, title, command):
    s = core.summary(rows)
    par = core.pareto(rows)
    reps = core.find_repeats(rows)

    def rep_of(r):
        m = r.match
        for i, rp in enumerate(reps):
            if (m.station == rp.station and (m.part or m.defect) == rp.part
                    and m.confidence in ("high", "medium", "ai")):
                return i
        return -1

    active = [i for i, rp in enumerate(reps) if rp.active]
    hot = {reps[i].station for i in active}
    queue = core.review_queue(rows)
    return {
        "title": title,
        "cmd": command,
        "first": s["first_seq"], "last": s["last_seq"], "units": s["units"],
        "notes": s["notes"], "assigned": s["assigned"], "conf": s["by_confidence"],
        "lanes": [st for st, *_ in par],
        "names": {k: v for k, v in R.STATIONS.items()},
        "rows": [[r.seq, r.shift, r.found_at, r.note[:46], r.match.station, r.match.confidence, rep_of(r)]
                 for r in sorted(rows, key=lambda r: r.seq)],
        "pareto": [{"st": st, "n": n, "share": round(sh * 100), "cum": round(c * 100), "hot": st in hot}
                   for st, n, sh, c in par[:5]],
        "more": max(0, len(par) - 5),
        "repeats": [{"st": rp.station, "what": "%s / %s" % (rp.part, rp.defect or "?"), "n": rp.total,
                     "a": rp.first_seq, "b": rp.last_seq, "shift": rp.last_shift, "active": rp.active}
                    for rp in reps],
        "queue": {"n": len(queue), "top": [[r.seq, r.note[:34]] for r in queue[:3]]},
        "window": R.REPEAT_WINDOW_UNITS, "min": R.REPEAT_MIN_COUNT,
    }


def render_html(rows, title="repair log", command="backtrace sample --html dashboard.html"):
    data = json.dumps(build_data(rows, title, command), separators=(",", ":")).replace("</", "<\\/")
    return PAGE.replace("__TITLE__", html.escape("Repair Bay Backtrace - " + title)).replace("__DATA__", data)


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{--bg:#121417;--panel:#1B1E22;--line:#2A2E33;--track:#24282D;--ink:#EEEBE4;--mute:#959BA2;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:14px 18px;display:grid;gap:9px}.mono{font-family:"DejaVu Sans Mono",Menlo,monospace}.mute{color:var(--mute)}
.bar{display:flex;justify-content:space-between;align-items:center}.brand{display:flex;gap:10px;align-items:center}
.logo{width:30px;height:30px;border-radius:8px;background:var(--hot);display:grid;place-items:center;font:700 13px/1 "DejaVu Sans Mono",monospace;color:#121417}
.brand b{font-size:18px}.chip{font-size:12.5px;padding:3px 9px;border:1px solid var(--line);border-radius:99px;color:var(--mute)}
.pill{font:600 12.5px/1 "DejaVu Sans Mono",monospace;padding:7px 11px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center;min-width:226px;justify-content:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}
.cmd{font:13.5px/1 "DejaVu Sans Mono",monospace;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:10px 12px;display:flex;justify-content:space-between;white-space:pre}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:13px 16px}
.card h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:8px;display:flex;justify-content:space-between}
.card h3 .r{text-transform:none;letter-spacing:0}
.kpis{display:grid;grid-template-columns:1fr 1fr 1fr 1.25fr;gap:11px}.kpi .v{font-size:42px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.1}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:2px}
.gauge{display:flex;gap:12px;align-items:center}.gauge .v{font-size:30px}
.feed{font:12.5px/1 "DejaVu Sans Mono",monospace;height:68px;overflow:hidden;margin-top:6px;border-top:1px solid var(--line);padding-top:5px}
.feed div{display:flex;gap:10px;align-items:center;height:21px;color:var(--mute);white-space:nowrap}.feed .u{color:var(--ink);width:44px}
.feed .n{color:var(--ink);width:380px;overflow:hidden;text-overflow:ellipsis}.feed .to{width:40px;color:var(--ink);font-weight:700}
.bd{font:600 10px/1 Inter,Arial,sans-serif;padding:3px 7px;border-radius:99px;letter-spacing:.04em;text-transform:uppercase;border:1px solid var(--gray);color:var(--mute)}
.bd.rep{background:var(--hot);border-color:var(--hot);color:#121417}.bd.none,.bd.low{border-style:dashed}
.row3{display:grid;grid-template-columns:1.15fr .85fr 1fr;gap:11px}.item{display:flex;justify-content:space-between;align-items:center;font-size:14.5px;padding:2px 0;gap:8px}
.tag{font:700 10px/1 Inter,Arial,sans-serif;padding:3px 6px;border-radius:5px;letter-spacing:.04em}.tag.on{background:var(--hot);color:#121417}.tag.off{border:1px solid var(--gray);color:var(--mute)}
.call{display:flex;align-items:center;gap:16px;padding:12px 18px;border:1px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:36px;font-weight:800;color:var(--hot);letter-spacing:-.5px;white-space:nowrap}.call .txt{font-size:17.5px;font-weight:600;line-height:1.3}
svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">RB</div><b>Repair Bay Backtrace</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Repair notes</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Repeat defects</div><div class="v" id="k2">&ndash;</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Review queue</div><div class="v" id="k3">&ndash;</div><div class="s">notes for a person</div></div>
<div class="card kpi gauge"><svg width="78" height="78" viewBox="0 0 78 78"><circle cx="39" cy="39" r="32" fill="none" stroke="#24282D" stroke-width="9"/>
<circle id="ring" cx="39" cy="39" r="32" fill="none" stroke="#C9CDD2" stroke-width="9" stroke-linecap="round" transform="rotate(-90 39 39)" stroke-dasharray="0 201"/></svg>
<div><div class="l">Traced to station</div><div class="v" id="k4">&ndash;</div><div class="s" id="k4s">&nbsp;</div></div></div></div>
<div class="card"><h3><span>Notes by responsible station, unit by unit</span><span class="r" id="flabel"></span></h3><svg id="sw" width="826" height="156"></svg><div class="feed" id="feed"></div></div>
<div class="card"><h3><span>Station Pareto</span><span class="r">notes &middot; share &middot; cumulative<span id="pmore"></span></span></h3><svg id="pa" width="826" height="126"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Repeat defects</h3><div id="rp"></div></div>
<div class="card"><h3>Match confidence</h3><svg id="cf" width="196" height="92"></svg></div><div class="card"><h3><span>Review queue</span><span class="r" id="qn"></span></h3><div id="q"></div></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div class="txt" id="callt"></div></div>
<div class="foot">Synthetic sample data. Advisory only: a starting point for the quality feedback conversation, not a replacement for containment or root cause work.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id);
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
$("src").textContent=D.title;
const sw=$("sw"),W=826,LX=44,PW=W-LX-6,lanes=D.lanes.concat(["?"]),LH=(156-22)/lanes.length,X=s=>LX+PW*(s-D.first)/Math.max(1,D.last-D.first);
const hotSt=new Set(D.repeats.filter(r=>r.active).map(r=>r.st));
lanes.forEach((st,i)=>{const y=i*LH;el(sw,"rect",{x:LX,y:y+1,width:PW,height:LH-2,rx:3,fill:i%2?"#1B1E22":"#202328"});
 el(sw,"text",{x:0,y:y+LH/2+4,"font-size":11.5,"font-weight":hotSt.has(st)?700:400,fill:hotSt.has(st)?"#E07A5F":"#959BA2",style:"font-family:DejaVu Sans Mono,monospace"}).textContent=st==="?"?"??":st});
const B=lanes.length*LH;for(let k=0;k<=4;k++){const s=Math.round(D.first+(D.last-D.first)*k/4);el(sw,"text",{x:Math.min(X(s),W-40),y:B+16,"font-size":11.5,fill:"#959BA2","text-anchor":k?(k==4?"end":"middle"):"start"}).textContent="unit "+s}
const rep=D.repeats.find(r=>r.active),band=rep?el(sw,"rect",{x:X(rep.a)-6,y:0,width:X(rep.b)-X(rep.a)+12,height:B,rx:6,fill:"none",stroke:"#E07A5F","stroke-width":1.5,"stroke-dasharray":"4 4",opacity:0}):null;
const dots=D.rows.map(r=>{const li=r[4]?lanes.indexOf(r[4]):lanes.length-1,cy=li*LH+LH/2,isRep=r[6]>=0,isAct=isRep&&D.repeats[r[6]].active;
 const c=el(sw,"circle",{cx:X(r[0]),cy:cy,r:0,fill:isAct?"#E07A5F":r[4]?(isRep?"#B9BEC4":"#7D838A"):"none",stroke:r[4]?"none":"#959BA2","stroke-width":1.5});
 el(c,"title",{}).textContent=r[0]+" "+r[3]+" -> "+(r[4]||"review");return [c,r[0],isAct]});
const cur=el(sw,"line",{y1:0,y2:B,stroke:"#EEEBE4","stroke-width":1.5});
const pa=$("pa"),rowh=126/D.pareto.length,mx=D.pareto[0].n,X0=196,BW=380,pb=[];
D.pareto.forEach((p,i)=>{const y=i*rowh;el(pa,"text",{x:0,y:y+rowh/2+5,"font-size":14.5,"font-weight":p.hot?700:400,style:"font-family:DejaVu Sans Mono,monospace"}).textContent=p.st;
 el(pa,"text",{x:36,y:y+rowh/2+5,"font-size":12.5,fill:"#959BA2"}).textContent=(D.names[p.st]||"").split(" - ")[1]||"";
 el(pa,"rect",{x:X0,y:y+4,height:rowh-8,width:BW,rx:5,fill:"#24282D"});const r=el(pa,"rect",{x:X0,y:y+4,height:rowh-8,width:0,rx:5,fill:p.hot?"#E07A5F":"#7D838A"});
 const v=el(pa,"text",{x:X0+BW+12,y:y+rowh/2+5,"font-size":13.5,opacity:0});v.textContent=p.n+" · "+p.share+"% · "+p.cum+"%";
 const n=el(pa,"text",{x:X0+10,y:y+rowh/2+5,"font-size":12,"font-weight":700,fill:"#121417",opacity:0});n.textContent=p.hot?"active repeat":"";pb.push([r,v,n,BW*p.n/mx])});
if(D.more)$("pmore").textContent=" \u00b7 +"+D.more+" more stations";
$("rp").innerHTML=D.repeats.map(r=>`<div class="item"><span><span class="tag ${r.active?"on":"off"}">${r.active?"ACTIVE":"QUIET"}</span> <b class="mono">${r.st}</b> ${r.what.split(" / ")[0]}</span><span class="mono">${r.n}x</span></div><div class="mute" style="font-size:12px;margin:-1px 0 5px">units ${r.a}–${r.b} · last ${r.shift} shift</div>`).join("")||"<div class=mute>none</div>";
const CF=[["high","High"],["medium","Medium"],["low","Low"],["none","None"]],cf=$("cf"),cb=[];CF.forEach(([k,lab],i)=>{const y=i*23,n=D.conf[k]||0;
 el(cf,"text",{x:0,y:y+15,"font-size":13}).textContent=lab;el(cf,"rect",{x:62,y:y+5,width:96,height:12,rx:4,fill:"#24282D"});
 const r=el(cf,"rect",{x:62,y:y+5,width:0,height:12,rx:4,fill:(k==="low"||k==="none")?"#E07A5F":"#7D838A"});const v=el(cf,"text",{x:166,y:y+15,"font-size":12.5,opacity:0});v.textContent=n;cb.push([r,v,96*n/D.notes])});
$("qn").textContent=D.queue.n+" notes";$("q").innerHTML=D.queue.top.map(q=>`<div class="item" style="font-size:13px"><span class="mono mute">${q[0]}</span><span style="flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${q[1]}</span></div>`).join("");
const R=D.rows,F=D.first,L=D.last,pct=Math.round(100*D.assigned/D.notes);
$("callv").textContent=rep?rep.n+"×":"0";$("callt").innerHTML=rep?`${rep.what.replace(" / ",", ")} at <b>${rep.st}</b> (${(D.names[rep.st]||"").split(" - ")[1]||""}), units ${rep.a}–${rep.b}.<br><span class="mute" style="font-weight:500">Still active on ${rep.shift} shift. Feed back to the station now.</span>`:"No active repeat defects.";
function render(t){const ty=clamp(t/0.9),c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*ty));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1.0?"✓ "+D.notes+" notes · "+D.units+" units · "+D.assigned+" traced":"";
 const rp=span(t,1.1,6.1),now=F+rp*(L-F)+(rp>=1?1:0);let n=0;while(n<R.length&&R[n][0]<=now)n++;
 $("app").style.opacity=span(t,0,.35);cur.setAttribute("x1",X(Math.min(now,L)));cur.setAttribute("x2",X(Math.min(now,L)));cur.setAttribute("opacity",t>1.1&&rp<1?.85:0);
 dots.forEach(([c,s,a])=>{const g=clamp((now-s)/6);c.setAttribute("r",g?(a?5.5:4)*(g<1?1+.6*(1-g):1):0)});
 const seen=rep&&now>=rep.b;if(band)band.setAttribute("opacity",seen?1:0);$("flabel").textContent=seen?"Repeat: "+rep.st+" "+rep.what.split(" / ")[0]+", "+rep.n+" hits in "+(rep.b-rep.a+1)+" units":"";
 const last=n?R[n-1]:null;$("clock").textContent=t<1.1?"STARTING":rp<1?"REPLAY unit "+Math.round(Math.min(now,L))+(last?" · "+last[1]:""):"BRIEF READY";$("dot").style.opacity=rp<1&&(t*2|0)%2?.25:1;
 $("k1").textContent=n;$("k1s").innerHTML=rp<1?"tracing&hellip;":D.units+" units, line A";
 $("feed").innerHTML=R.slice(Math.max(0,n-3),n).reverse().map(r=>`<div><span class="u">${r[0]}</span><span class="n">${r[3]}</span><span>&rarr;</span><span class="to">${r[4]||"??"}</span><span class="bd ${r[6]>=0&&D.repeats[r[6]].active?"rep":r[5]}">${r[6]>=0&&D.repeats[r[6]].active?"repeat":r[5]}</span></div>`).join("");
 const s2=span(t,6.0,6.9);$("k2").textContent=s2?Math.round(D.repeats.length*s2):"–";$("k2s").textContent=s2>=1?D.repeats.filter(r=>r.active).length+" active now":" ";
 $("k3").textContent=s2?Math.round(D.queue.n*s2):"–";
 pb.forEach(([r,v,nt,w],i)=>{const g=span(t,6.4+i*.16,7.3+i*.16);r.setAttribute("width",w*g);v.setAttribute("opacity",g>.85?1:0);nt.setAttribute("opacity",g>.95?1:0)});
 const s4=span(t,7.4,8.6);$("ring").setAttribute("stroke-dasharray",(2.0106*pct*s4)+" 201");$("ring").setAttribute("opacity",s4?1:0);
 $("k4").textContent=s4?Math.round(pct*s4)+"%":"–";$("k4s").textContent=s4?D.assigned+" of "+D.notes+" notes":" ";
 const s5=span(t,8.4,9.4);$("row3").style.opacity=.28+.72*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;
 cb.forEach(([r,v,w])=>{r.setAttribute("width",w*s5);v.setAttribute("opacity",s5>.95?1:0)});
 const s6=span(t,9.6,10.5);$("call").style.opacity=s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<12)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
