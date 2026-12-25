"""Self-contained HTML dashboard: `return-clock INBOX --html out.html`.

No external requests. The page replays the shopping season order by order,
drops the "today" line, and then shows which return windows close first.
Every number comes from the same Report as the text output.
"""
from __future__ import annotations

import html
import json
from datetime import timedelta

from .core import SOON_DAYS, Report, money

DAY = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _short(name: str, n: int = 26) -> str:
    name = name.split(",")[0]
    return name if len(name) <= n else name[: n - 1].rstrip() + "…"


def build_data(r: Report, source: str = "") -> dict:
    start = min(o.ordered for o in r.orders) - timedelta(days=6)
    end = r.today + timedelta(days=50)
    off = lambda d: (d - start).days  # noqa: E731
    lines = sorted(r.lines, key=lambda ln: (ln.order.ordered, -ln.item.price))
    soon, ret, closed = r.by("soon"), r.returnable, r.by("closed")
    other = r.by("final") + r.by("unknown")
    return {
        "source": source,
        "cmd": "return-clock " + ("sample" if source.startswith("sample") else "inbox/") + " --html dashboard.html",
        "start": start.isoformat(), "days": off(end), "today": off(r.today),
        "today_label": f"{DAY[r.today.weekday()]} {r.today:%b} {r.today.day}",
        "soon_days": SOON_DAYS,
        "items": [{"n": _short(ln.item.name), "s": ln.store, "p": ln.item.price, "o": off(ln.order.ordered),
                   "d": off(ln.deadline) if ln.deadline else None, "st": ln.status, "left": ln.days_left,
                   "x": ln.excluded_from_holiday} for ln in lines],
        "next": [{"n": _short(ln.item.name, 22), "s": ln.store, "p": ln.item.price, "left": ln.days_left,
                  "dl": f"{DAY[ln.deadline.weekday()]} {ln.deadline:%b} {ln.deadline.day}", "st": ln.status}
                 for ln in ret[:5]],
        "kpi": {"items": len(r.lines), "orders": len(r.orders), "stores": len({ln.store for ln in r.lines}),
                "ret": r.value(ret), "ret_n": len(ret), "closed": r.value(closed), "closed_n": len(closed),
                "soon": r.value(soon), "soon_n": len(soon), "share": r.soon_share,
                "soon_by": f"{DAY[r.soon_by.weekday()]} {r.soon_by:%b} {r.soon_by.day}" if r.soon_by else "",
                "excl_n": len(r.soon_excluded), "skipped": len(r.skipped)},
        "closed": [{"n": _short(ln.item.name, 20), "p": ln.item.price, "dl": f"{ln.deadline:%b} {ln.deadline.day}"} for ln in closed][:3],
        "excl": [{"n": _short(ln.item.name, 20), "s": ln.store, "w": ln.rule.days} for ln in r.soon_excluded][:3],
        "other": [{"n": _short(ln.item.name, 20), "p": ln.item.price, "why": "final sale" if ln.status == "final" else "no policy"}
                  for ln in other][:3],
        "fmt": {"soon": money(r.value(soon)), "ret": money(r.value(ret)), "closed": money(r.value(closed))},
    }


def render_html(r: Report, source: str = "") -> str:
    data = json.dumps(build_data(r, source), separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    return PAGE.replace("__TITLE__", html.escape(f"Return Window Clock - {source}")).replace("__DATA__", data)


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
.kpis{display:grid;grid-template-columns:.8fr 1fr 1fr 1.65fr;gap:11px}.kpi .v{font-size:34px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.1}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:2px}
.gauge{display:flex;gap:14px;align-items:center;border-color:#4A3A35}.gauge .v{font-size:46px;color:var(--hot)}
.tick{font:12.5px/1 "DejaVu Sans Mono",monospace;height:59px;overflow:hidden;margin-top:4px;border-top:1px solid var(--line);padding-top:4px}
.tick div{display:flex;gap:12px;align-items:center;height:19px;color:var(--mute)}.tick .t{color:var(--ink);width:62px}.tick .g{width:250px;color:var(--ink);overflow:hidden;white-space:nowrap}.tick .pr{width:52px;text-align:right;color:var(--ink)}
.row3{display:grid;grid-template-columns:1fr 1.15fr 1fr;gap:11px}.item{display:flex;justify-content:space-between;font-size:13.5px;padding:1px 0;gap:8px}
.big3{font-size:23px;font-weight:700;font-variant-numeric:tabular-nums;margin-bottom:3px}
.call{display:flex;align-items:center;gap:20px;padding:8px 20px;border:1.5px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:70px;font-weight:800;color:var(--hot);letter-spacing:-1.5px;line-height:1;font-variant-numeric:tabular-nums}.call .txt{font-size:21px;font-weight:650;line-height:1.28}
svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">RC</div><b>Return Window Clock</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Items</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Still returnable</div><div class="v" id="k2">&ndash;</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Already closed</div><div class="v" id="k3">&ndash;</div><div class="s" id="k3s">&nbsp;</div></div>
<div class="card kpi gauge"><svg width="86" height="86" viewBox="0 0 86 86"><circle cx="43" cy="43" r="35" fill="none" stroke="#24282D" stroke-width="11"/>
<circle id="ring" cx="43" cy="43" r="35" fill="none" stroke="#E07A5F" stroke-width="11" stroke-linecap="round" transform="rotate(-90 43 43)" stroke-dasharray="0 220"/></svg>
<div><div class="l" id="k4l">Closes in 7 days</div><div class="v" id="k4">&ndash;</div><div class="s">of the money you can still get back</div></div></div></div>
<div class="card"><h3><span>Return windows, order date to deadline</span><span class="r" id="tlabel"></span></h3><svg id="tl" width="826" height="186"></svg><div class="tick" id="tick"></div></div>
<div class="card"><h3><span>Next deadlines</span><span class="r">deadline &middot; days left &middot; value</span></h3><svg id="nx" width="826" height="100"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Already closed</h3><div class="big3" id="c1"></div><div id="c1l"></div></div>
<div class="card"><h3>Holiday window does not apply</h3><div class="big3" id="c2"></div><div id="c2l"></div></div>
<div class="card"><h3>Not returnable</h3><div class="big3" id="c3"></div><div id="c3l"></div></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div class="txt" id="callt"></div></div>
<div class="foot">Synthetic sample data: fictional stores, orders and policies. Check each store's current policy before you rely on a date.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id);
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const T0=new Date(D.start+"T12:00:00"),DW=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"],MO=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const dt=o=>new Date(T0.getTime()+o*86400000),fmt=o=>{const d=dt(o);return MO[d.getMonth()]+" "+d.getDate()};
const usd=v=>"$"+Math.round(v).toLocaleString("en-US"),K=D.kpi;
$("src").textContent=D.source;$("k4l").textContent="Closes in "+D.soon_days+" days";
const tl=$("tl"),W=826,LX=196,CW=W-LX-44,RH=11.2,N=D.items.length,AX=N*RH+4,sx=o=>LX+CW*Math.min(o,D.days)/D.days;
for(let o=0;o<=D.days;o++){const d=dt(o);if(d.getDate()===1){const nearT=sx(o)<sx(D.today)+6&&sx(o)>sx(D.today)-135;el(tl,"line",{x1:sx(o),x2:sx(o),y1:0,y2:AX,stroke:"#2A2E33"});if(!nearT)el(tl,"text",{x:sx(o)+3,y:AX+14,"font-size":11.5,fill:"#959BA2"}).textContent=MO[d.getMonth()]}}
const rows=D.items.map((it,i)=>{const y=i*RH,hot=it.st==="soon";
 const lab=el(tl,"text",{x:LX-10,y:y+RH-2.4,"text-anchor":"end","font-size":10.5,fill:hot?"#EEEBE4":"#959BA2","font-weight":hot?700:400,opacity:0});lab.textContent=it.n;
 const end=it.d===null?it.o+1.2:it.d,r=el(tl,"rect",{x:sx(it.o),y:y+1.6,height:RH-3.2,width:0,rx:3,fill:"#7D838A"});
 el(r,"title",{}).textContent=it.n+" · "+it.s+" · $"+it.p+(it.d===null?" · "+it.st:" · deadline "+fmt(it.d));
 const tag=el(tl,"text",{x:sx(end)+5,y:y+RH-2.4,"font-size":10.5,"font-weight":700,fill:"#E07A5F",opacity:0});
 tag.textContent=hot?(it.left===0?"today":it.left+(it.left===1?" day":" days")):it.st==="final"?"final sale":it.st==="unknown"?"no policy":"";
 if(it.st==="final"||it.st==="unknown")tag.setAttribute("fill","#959BA2");
 return {it,lab,r,tag,w:Math.max(3,sx(end)-sx(it.o)),arrow:it.d!==null&&it.d>D.days}});
const soonX=sx(D.today+D.soon_days),band=el(tl,"rect",{x:sx(D.today),y:0,width:soonX-sx(D.today),height:AX,fill:"#E07A5F",opacity:0});
const tday=el(tl,"g",{opacity:0});el(tday,"line",{x1:sx(D.today),x2:sx(D.today),y1:0,y2:AX,stroke:"#EEEBE4","stroke-width":1.5,"stroke-dasharray":"3 3"});
el(tday,"text",{x:sx(D.today)-4,y:AX+14,"text-anchor":"end","font-size":11.5,"font-weight":700}).textContent="today "+D.today_label;
const cur=el(tl,"line",{y1:0,y2:AX,stroke:"#EEEBE4","stroke-width":1.5});
const nx=$("nx"),NR=D.next.length,nh=100/Math.max(NR,1),X0=290,BW=290,maxp=Math.max(...D.next.map(n=>n.p)),nb=[];
D.next.forEach((n,i)=>{const y=i*nh,hot=n.st==="soon";
 el(nx,"text",{x:0,y:y+nh/2+5,"font-size":13.5,"font-weight":hot?700:400,fill:hot?"#EEEBE4":"#959BA2",class:"mono"}).textContent=n.dl;
 const dl=el(nx,"text",{x:112,y:y+nh/2+5,"font-size":13.5,"font-weight":700,fill:hot?"#E07A5F":"#959BA2"});dl.textContent=n.left+(n.left===1?" day":" days");
 el(nx,"text",{x:178,y:y+nh/2+5,"font-size":13.5,fill:hot?"#EEEBE4":"#959BA2"}).textContent=n.n;
 el(nx,"rect",{x:X0+40,y:y+4,height:nh-8,width:BW,rx:4,fill:"#24282D"});
 const r=el(nx,"rect",{x:X0+40,y:y+4,height:nh-8,width:0,rx:4,fill:hot?"#E07A5F":"#7D838A"});el(r,"title",{}).textContent=n.n+" · "+n.s+" · $"+n.p;
 const v=el(nx,"text",{x:X0+40+BW+10,y:y+nh/2+5,"font-size":13.5,"font-weight":hot?700:400,opacity:0});v.textContent=usd(n.p)+"  "+(n.s.length>15?n.s.slice(0,14).trim()+"…":n.s);
 nb.push([r,v,BW*n.p/maxp])});
$("c1").textContent=D.fmt.closed;$("c1l").innerHTML=D.closed.map(c=>`<div class="item"><span>${c.n}</span><span class="mute">${c.dl}</span></div>`).join("")||"<div class=mute>none</div>";
$("c2").innerHTML=K.excl_n+" <span class=mute style='font-size:15px;font-weight:500'>of the "+K.soon_n+" closing soon</span>";
$("c2l").innerHTML=D.excl.map(c=>`<div class="item"><span>${c.n}</span><span class="mute">${c.w} days</span></div>`).join("")||"<div class=mute>none</div>";
$("c3").textContent=usd(D.other.reduce((a,o)=>a+o.p,0));$("c3l").innerHTML=D.other.map(c=>`<div class="item"><span>${c.n}</span><span class="mute">${c.why}</span></div>`).join("")||"<div class=mute>none</div>";
$("callt").innerHTML=`must go back by ${K.soon_by}: ${K.soon_n} items.<br><span class="mute" style="font-weight:500;font-size:17px">${K.excl_n} of them come from stores whose holiday<br>return window runs into January.</span>`;
const ev=D.items.slice().sort((a,b)=>a.o-b.o);
function render(t){const ty=clamp(t/0.9),c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*ty));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1.0?"✓ "+K.items+" items · "+K.orders+" orders · "+K.stores+" stores":"";
 const rp=span(t,1.1,5.9),now=D.items.length?(ev[0].o-2)+rp*(D.today-(ev[0].o-2)):0;let n=0;while(n<ev.length&&ev[n].o<=now)n++;
 $("app").style.opacity=span(t,0,.35);cur.setAttribute("x1",sx(now));cur.setAttribute("x2",sx(now));cur.setAttribute("opacity",t>1.1&&rp<1?.85:0);
 const res=span(t,6.0,6.8);
 rows.forEach(R=>{const g=clamp((now-R.it.o)/14),hot=R.it.st==="soon",cl=R.it.st==="closed";R.r.setAttribute("width",R.w*ease(g));R.lab.setAttribute("opacity",g>0?1:0);
  R.r.setAttribute("fill",res>0&&hot?"#E07A5F":"#7D838A");R.r.setAttribute("opacity",cl?1-.6*res:R.it.st==="final"?.5:1);R.tag.setAttribute("opacity",res>.6?1:0)});
 band.setAttribute("opacity",.13*res);tday.setAttribute("opacity",span(t,5.7,6.2));
 $("tlabel").textContent=rp<1&&n?"ordered "+fmt(ev[n-1].o)+" · "+ev[n-1].n:res>0?"shaded: next "+D.soon_days+" days":"";
 $("clock").textContent=t<1.1?"STARTING":rp<1?"REPLAY "+fmt(now):"CLOCK READY";$("dot").style.opacity=rp<1&&(t*2|0)%2?.25:1;
 $("k1").textContent=n;$("k1s").innerHTML=rp<1?"reading&hellip;":K.orders+" orders &middot; "+K.stores+" stores";
 const s2=span(t,6.1,7.0);$("k2").textContent=s2?usd(K.ret*s2):"–";$("k2s").textContent=s2>=1?K.ret_n+" items":" ";
 $("k3").textContent=s2?usd(K.closed*s2):"–";$("k3s").textContent=s2>=1?K.closed_n+" items missed":" ";
 $("tick").innerHTML=ev.slice(Math.max(0,n-3),n).reverse().map(e=>`<div><span class="t">${fmt(e.o)}</span><span class="g">${e.n}</span><span class="pr">${usd(e.p)}</span><span>${e.s}</span></div>`).join("");
 nb.forEach(([r,v,w],i)=>{const g=span(t,6.5+i*.16,7.4+i*.16);r.setAttribute("width",w*g);v.setAttribute("opacity",g>.85?1:0)});
 const s4=span(t,7.4,8.6);$("ring").setAttribute("stroke-dasharray",(2.199*K.share*s4)+" 220");$("ring").setAttribute("opacity",s4?1:0);$("k4").textContent=s4?Math.round(K.share*s4)+"%":"–";
 const s5=span(t,8.4,9.4);$("row3").style.opacity=.25+.75*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;
 const s6=span(t,9.5,10.5);$("call").style.opacity=s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;$("callv").textContent=usd(K.soon*s6);}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<13)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
