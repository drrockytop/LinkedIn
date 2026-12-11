"""Self-contained HTML dashboard: `bill-creep sample --html out.html`.

No external requests. The page replays 24 months of recurring charges (what you
paid vs. the same services at their first price, with a live feed of each raise),
then holds on the result. Every number comes from the same Report as the text output.
"""
from __future__ import annotations

import html
import json

from .core import Report


def build_data(rep: Report, source: str = "", top: int = 7) -> dict:
    tl = rep.timeline()
    m0 = rep.start.year * 12 + rep.start.month - 1

    def moff(d):  # months since start, fractional by day
        return d.year * 12 + d.month - 1 - m0 + (d.day - 1) / 31

    events = sorted(([round(moff(c.day), 3), f"{c.day:%b %Y}", r.name, c.old, c.new, round(c.pct),
                      c.promo_end] for r in rep.scored for c in r.raises), key=lambda e: e[0])
    jumps = [(c, r) for r in rep.scored for c in r.raises]
    big = max(jumps, key=lambda x: x[0].pct) if jumps else None
    ren = rep.renewals()
    first_ren = ren[0] if ren else None
    return {
        "source": source,
        "cmd": "bill-creep sample --html dashboard.html" if "synthetic" in source else
               f"bill-creep {source} --html dashboard.html",
        "months": [t["month"] for t in tl],
        "base": [t["base"] for t in tl],
        "paid": [t["paid"] for t in tl],
        "events": events,
        "kpi": {"debits": rep.n_txns, "found": len(rep.items), "scored": len(rep.scored),
                "then": rep.monthly_then, "now": rep.monthly_now, "pct": rep.pct_up,
                "raises": rep.n_raises, "extra": rep.annual_extra, "n_raised": len(rep.raised),
                "nmonths": len(tl)},
        "rank": [{"name": r.name, "extra": r.annual_extra, "first": r.first, "current": r.current,
                  "cad": r.cadence, "n": len(r.raises)} for r in rep.raised[:top]],
        "big": None if not big else {"name": big[1].name, "old": big[0].old, "new": big[0].new,
                                     "pct": round(big[0].pct), "when": f"{big[0].day:%b %Y}",
                                     "promo": big[0].promo_end},
        "renew": None if not first_ren else {"name": first_ren[0].name, "date": f"{first_ren[1]:%b %d}",
                                              "days": first_ren[2], "price": first_ren[0].current,
                                              "was": first_ren[0].first},
        "held": [r.name for r in rep.scored if not r.changes],
        "variable": [r.name for r in rep.items if r.variable],
    }


def render_html(rep: Report, source: str = "") -> str:
    data = json.dumps(build_data(rep, source), separators=(",", ":"))
    return PAGE.replace("__TITLE__", html.escape(f"Bill Creep Check - {source}")).replace("__DATA__", data)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{--bg:#121417;--panel:#1B1E22;--line:#2A2E33;--track:#24282D;--ink:#EEEBE4;--mute:#959BA2;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:14px 18px;display:grid;gap:9px}.mono{font-family:"DejaVu Sans Mono",Menlo,monospace}.mute{color:var(--mute)}
.bar{display:flex;justify-content:space-between;align-items:center}.brand{display:flex;gap:10px;align-items:center}
.logo{width:30px;height:30px;border-radius:8px;background:var(--hot);display:grid;place-items:center;font:700 13px/1 "DejaVu Sans Mono",monospace;color:#121417}
.brand b{font-size:18px}.chip{font-size:12.5px;padding:3px 9px;border:1px solid var(--line);border-radius:99px;color:var(--mute)}
.pill{font:600 12.5px/1 "DejaVu Sans Mono",monospace;padding:7px 11px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center;min-width:190px;justify-content:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}
.cmd{font:13.5px/1 "DejaVu Sans Mono",monospace;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:10px 12px;display:flex;justify-content:space-between;white-space:pre}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:11px 16px}
.card h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px;display:flex;justify-content:space-between}
.kpis{display:grid;grid-template-columns:1fr 1.25fr 1fr 1.6fr;gap:11px}.kpi .v{font-size:34px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.1}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:2px}
.gauge{display:flex;gap:12px;align-items:center;border-color:#5a3a31}.gauge .v{font-size:42px;color:var(--hot)}
.tick{font:12.5px/1 "DejaVu Sans Mono",monospace;height:69px;overflow:hidden;margin-top:2px;border-top:1px solid var(--line);padding-top:4px}
.tick div{display:flex;gap:12px;align-items:center;height:21px;color:var(--mute)}.tick .t{color:var(--mute);width:72px}.tick .g{width:190px;color:var(--ink)}.tick .x{width:170px;color:var(--ink)}
.bd{font:600 10px/1 Inter,Arial,sans-serif;padding:3px 7px;border-radius:99px;letter-spacing:.04em;text-transform:uppercase;border:1px solid var(--hot);color:var(--hot)}
.bd.promo{background:var(--hot);color:#121417}
.row3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:11px}.dv{font-size:24px;font-weight:700;font-variant-numeric:tabular-nums}.ds{font-size:13px;color:var(--mute);margin-top:2px}
.call{display:flex;align-items:center;gap:20px;padding:8px 20px;border:1px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:68px;font-weight:800;color:var(--hot);letter-spacing:-1.5px;line-height:1;font-variant-numeric:tabular-nums}.call .txt{font-size:19px;font-weight:600;line-height:1.3}
svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">BC</div><b>Bill Creep Check</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Recurring found</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Per month now</div><div class="v" id="k2">&ndash;</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Price raises</div><div class="v" id="k3">0</div><div class="s" id="k3s">&nbsp;</div></div>
<div class="card kpi gauge"><svg width="80" height="80" viewBox="0 0 80 80"><circle cx="40" cy="40" r="32" fill="none" stroke="#24282D" stroke-width="10"/>
<circle id="ring" cx="40" cy="40" r="32" fill="none" stroke="#E07A5F" stroke-width="10" stroke-linecap="round" transform="rotate(-90 40 40)" stroke-dasharray="0 201"/></svg>
<div><div class="l">Creep vs first price</div><div class="v" id="k4">&ndash;</div><div class="s">same services, now</div></div></div></div>
<div class="card"><h3><span>Monthly cost of the same recurring charges</span><span id="flabel" style="text-transform:none;letter-spacing:0;color:var(--ink)"></span></h3><svg id="tl" width="830" height="150"></svg><div class="tick" id="tick"></div></div>
<div class="card"><h3><span>Biggest creepers</span><span style="text-transform:none;letter-spacing:0">extra per year &middot; first &rarr; now</span></h3><svg id="pa" width="830" height="150"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Biggest single jump</h3><div id="c1"></div></div>
<div class="card"><h3>Renews next</h3><div id="c2"></div></div><div class="card"><h3>Held their price</h3><div id="c3"></div></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div class="txt" id="callt"></div></div>
<div class="foot">Synthetic sample data. Bill review aid only, not financial advice. Runs locally; nothing leaves your machine unless you turn on AI mode.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id);
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const $$=(x,d=0)=>"$"+x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});
const MN=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],ml=s=>MN[+s.slice(5)-1]+" "+s.slice(0,4);
$("src").textContent=D.source;const k=D.kpi,N=D.months.length,ev=D.events;
/* timeline: gray = same services at first price, hot = the creep on top */
const tl=$("tl"),W=830,H=150,L=40,B=H-20,bw=(W-L)/N,mx=Math.max(...D.paid)*1.2,sy=(B-6)/mx,bars=[];
[0,.5,1].forEach(f=>{const v=Math.round(mx*f/50)*50,y=B-v*sy;el(tl,"line",{x1:L,x2:W,y1:y,y2:y,stroke:"#2A2E33"});el(tl,"text",{x:L-6,y:y+4,"text-anchor":"end","font-size":11,fill:"#959BA2"}).textContent="$"+v});
D.months.forEach((m,i)=>{if(m.endsWith("-01"))el(tl,"text",{x:L+i*bw+2,y:H-4,"font-size":11.5,fill:"#959BA2"}).textContent=ml(m)});
el(tl,"text",{x:W,y:H-4,"text-anchor":"end","font-size":11.5,fill:"#959BA2"}).textContent=ml(D.months[N-1]);
D.months.forEach((m,i)=>{const x=L+i*bw+1.5,w=bw-3,b=D.base[i]*sy,c=(D.paid[i]-D.base[i])*sy;
 const g=el(tl,"rect",{x,width:w,y:B,height:0,rx:2,fill:"#7D838A"}),h=el(tl,"rect",{x,width:w,y:B,height:0,rx:2,fill:"#E07A5F"});
 el(g,"title",{}).textContent=ml(m)+": "+$$(D.base[i],2)+" at first prices";el(h,"title",{}).textContent=ml(m)+": paid "+$$(D.paid[i],2)+" (+"+$$(D.paid[i]-D.base[i],2)+" creep)";bars.push([g,h,b,c])});
const refY=B-k.then*sy,ref=el(tl,"g",{opacity:0});el(ref,"line",{x1:L,x2:W,y1:refY,y2:refY,stroke:"#EEEBE4","stroke-dasharray":"3 4",opacity:.6});
el(ref,"text",{x:L+6,y:refY+16,"font-size":11.5,fill:"#EEEBE4",stroke:"#7D838A","stroke-width":3,"paint-order":"stroke"}).textContent="all at first price "+$$(k.then);
const lastX=L+(N-1)*bw+bw/2,lastY=B-D.paid[N-1]*sy,endlab=el(tl,"g",{opacity:0});
el(endlab,"text",{x:lastX+bw/2-2,y:lastY-7,"text-anchor":"end","font-size":13,"font-weight":700,fill:"#E07A5F"}).textContent="+"+$$(D.paid[N-1]-D.base[N-1])+"/mo creep";
const cur=el(tl,"line",{y1:0,y2:B,stroke:"#EEEBE4","stroke-width":1.5});
/* ranked creepers */
const pa=$("pa"),R=D.rank,rh=150/R.length,X0=210,BW=380,maxe=R[0].extra,pb=[];
R.forEach((r,i)=>{const y=i*rh,hot=i<3,cy=y+rh/2+5;el(pa,"text",{x:0,y:cy,"font-size":13,fill:"#959BA2"}).textContent=i+1;
 el(pa,"text",{x:20,y:cy,"font-size":15,"font-weight":hot?700:400}).textContent=r.name;
 el(pa,"rect",{x:X0,y:y+4,height:rh-8,width:BW,rx:4,fill:"#24282D"});
 const b=el(pa,"rect",{x:X0,y:y+4,height:rh-8,width:0,rx:4,fill:hot?"#E07A5F":"#7D838A"});el(b,"title",{}).textContent=r.name+": +"+$$(r.extra)+" per year";
 const v=el(pa,"text",{x:0,y:cy,"font-size":14,"font-weight":hot?700:500,opacity:0});v.textContent="+"+$$(r.extra)+"/yr";
 const f=el(pa,"text",{x:W,y:cy,"text-anchor":"end","font-size":13,fill:"#959BA2",opacity:0,class:"mono"});f.textContent=$$(r.first,2)+" → "+$$(r.current,2);
 pb.push([b,v,f,BW*r.extra/maxe])});
/* detail cards */
const bg=D.big,rn=D.renew;
$("c1").innerHTML=bg?`<div class="dv"><span class="mono">${$$(bg.old,2)} → ${$$(bg.new,2)}</span></div><div class="ds">${bg.name} · ${bg.when} · +${bg.pct}%${bg.promo?" · promo ended":""}</div>`:"<div class=mute>none</div>";
$("c2").innerHTML=rn?`<div class="dv"><span id="rd">0</span> days</div><div class="ds">${rn.name} · ${rn.date} · ${$$(rn.price,2)} (was ${$$(rn.was,2)})</div>`:"<div class=mute>no annual renewal in 120 days</div>";
$("c3").innerHTML=`<div class="dv">${D.held.length} of ${k.scored}</div><div class="ds">${D.held.join(", ")||"none"}</div>`;
$("callt").innerHTML=`a year more for the same ${k.n_raised} services<br><span class="mute" style="font-weight:500">than their first price. ${k.raises} raises in ${k.nmonths} months, found in one CSV.</span>`;
function render(t){const ty=clamp(t/0.9),c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*ty));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1.0?"✓ "+k.debits+" debits · "+k.found+" recurring · "+k.nmonths+" months":"";
 const rp=clamp((t-1.1)/5),now=rp*N;let n=0;while(n<ev.length&&ev[n][0]<=now)n++;
 $("app").style.opacity=span(t,0,.35);const cx=L+now*bw;cur.setAttribute("x1",cx);cur.setAttribute("x2",cx);cur.setAttribute("opacity",t>1.1&&rp<1?.85:0);
 bars.forEach(([g,h,b,c],i)=>{const q=clamp(now-i);g.setAttribute("height",Math.max(0,b*q-1));g.setAttribute("y",B-b*q+1);h.setAttribute("height",Math.max(0,c*q-2));h.setAttribute("y",B-(b+c)*q)});
 const mi=Math.min(N-1,Math.floor(now));$("flabel").textContent=t>1.1?ml(D.months[mi])+" · paid "+$$(D.paid[mi],2)+" · creep +"+$$(D.paid[mi]-D.base[mi],2):"";
 ref.setAttribute("opacity",span(t,1.2,1.8));endlab.setAttribute("opacity",span(t,6.0,6.6));
 $("clock").textContent=t<1.1?"STARTING":rp<1?"REPLAY "+ml(D.months[mi]).toUpperCase():"REPORT READY";$("dot").style.opacity=rp<1&&(t*2|0)%2?.25:1;
 $("k1").textContent=t>1.1?Math.round(k.found*span(t,1.1,2.2)):"0";$("k1s").textContent=t>2.2?k.scored+" fixed · "+(k.found-k.scored)+" variable":" ";
 $("k3").textContent=n;$("k3s").textContent=rp<1?"counting…":"across "+k.n_raised+" services";
 const s2=span(t,6.0,6.9);$("k2").textContent=s2?$$(k.then+(k.now-k.then)*s2):"–";$("k2s").textContent=s2>=1?"was "+$$(k.then)+" at first price":" ";
 $("tick").innerHTML=ev.slice(Math.max(0,n-3),n).reverse().map(e=>`<div><span class="t">${e[1]}</span><span class="g">${e[2]}</span><span class="x">${$$(e[3],2)} → ${$$(e[4],2)}</span><span class="bd ${e[6]?"promo":""}">${e[6]?"promo ended":"+"+e[5]+"%"}</span></div>`).join("");
 pb.forEach(([b,v,f,w],i)=>{const g=span(t,6.4+i*.16,7.3+i*.16);b.setAttribute("width",w*g);v.setAttribute("x",X0+w*g+10);v.setAttribute("opacity",g>.85?1:0);f.setAttribute("opacity",g>.85?1:0)});
 const s4=span(t,7.4,8.6),pct=Math.min(100,k.pct);$("ring").setAttribute("stroke-dasharray",(2.0106*pct*s4)+" 201");$("ring").setAttribute("opacity",s4?1:0);$("k4").textContent=s4?"+"+(k.pct*s4).toFixed(1)+"%":"–";
 const s5=span(t,8.4,9.4);$("row3").style.opacity=.28+.72*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;if($("rd"))$("rd").textContent=Math.round(rn.days*s5);
 const s6=span(t,9.6,10.5);$("call").style.opacity=s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;$("callv").textContent=$$(k.extra*s6);}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<13)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
