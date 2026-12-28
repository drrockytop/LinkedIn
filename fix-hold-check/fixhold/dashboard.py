"""Self-contained HTML dashboard: `fix-hold sample --html dashboard.html`.

The page makes no external requests. It replays the year: defects per week,
each corrective action landing on its lane when it closes, and turning
orange on the day the defect ran back up to half its old rate. Then it holds
on the result. Every number comes from the same analysis as the text report.
"""
from __future__ import annotations

import html
import json
from collections import Counter
from datetime import timedelta

from .core import BACK_RATIO, STRONG, Report, summary

LANES = ["Retrain only", "Error-proof / automate", "Other fixes"]


def _lane(level: str) -> int:
    return 0 if level == "Retrain only" else 1 if level in STRONG else 2


def build_data(rep: Report, source: str = "", cmd: str = "fix-hold sample --html dashboard.html") -> dict:
    s = summary(rep)
    t0 = rep.start - timedelta(days=rep.start.weekday())
    days = (rep.end - t0).days + 1
    weeks = (days + 6) // 7
    wk = Counter((d.day - t0).days // 7 for d in rep.defects for _ in range(d.qty))
    off = lambda d: (d - t0).days if d else None  # noqa: E731
    # weakest fix at the top, strongest at the bottom: the fix-strength ladder
    levels = [{"level": k, "n": v["n"], "back": v["back"], "rate": v["rate"]}
              for k, v in reversed(list(rep.by_level.items())) if v["n"]]
    return {
        "source": source, "cmd": cmd, "start": t0.isoformat(), "days": days, "weeks": weeks,
        "window": rep.window, "ratio": round(BACK_RATIO * 100),
        "per_week": [wk.get(i, 0) for i in range(weeks)],
        "cas": [[off(c.closed), _lane(c.level), c.status, off(c.fail_on), c.ca_id, c.station, c.level]
                for c in rep.cas],
        "levels": levels,
        "hot": [{"station": h["station"], "defect": h["defect"], "back": h["back"], "cas": h["cas"]}
                for h in rep.hotspots if h["back"]][:3],
        "s": s,
    }


def render_html(rep: Report, source: str = "", cmd: str = "fix-hold sample --html dashboard.html") -> str:
    data = json.dumps(build_data(rep, source, cmd), separators=(",", ":")).replace("</", "<\\/")
    return PAGE.replace("__TITLE__", html.escape(f"Fix Hold Check - {source}")).replace("__DATA__", data)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{--bg:#121417;--panel:#1B1E22;--line:#2A2E33;--track:#24282D;--ink:#EEEBE4;--mute:#959BA2;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:12px 18px;display:grid;gap:8px}.mono{font-family:"DejaVu Sans Mono",Menlo,monospace}.mute{color:var(--mute)}
.bar{display:flex;justify-content:space-between;align-items:center}.brand{display:flex;gap:10px;align-items:center}
.logo{width:30px;height:30px;border-radius:8px;background:var(--hot);display:grid;place-items:center;font:700 13px/1 "DejaVu Sans Mono",monospace;color:#121417}
.brand b{font-size:18px}.chip{font-size:12.5px;padding:3px 9px;border:1px solid var(--line);border-radius:99px;color:var(--mute)}
.pill{font:600 12.5px/1 "DejaVu Sans Mono",monospace;padding:7px 11px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center;min-width:190px;justify-content:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}
.cmd{font:13.5px/1 "DejaVu Sans Mono",monospace;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:10px 12px;display:flex;justify-content:space-between;white-space:pre}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:10px 16px}
.card h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px;display:flex;justify-content:space-between}
.card h3 .r{text-transform:none;letter-spacing:0;color:var(--ink);font-weight:500}
.kpis{display:grid;grid-template-columns:1fr 1fr 1fr 1.55fr;gap:11px}.kpi .v{font-size:40px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.1}
.kpi .l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.kpi .s{font-size:12.5px;color:var(--mute);margin-top:2px}
.hero{display:flex;gap:14px;align-items:center;border-color:#5A3A31}.hero .v{font-size:54px;color:var(--hot)}.hero .l{color:var(--ink)}
.tick{font:12.5px/1 "DejaVu Sans Mono",monospace;height:63px;overflow:hidden;margin-top:4px;border-top:1px solid var(--line);padding-top:4px}
.tick div{display:flex;gap:12px;align-items:center;height:20px;color:var(--mute);white-space:nowrap}.tick .t{color:var(--ink);width:58px}.tick .g{width:74px;color:var(--ink)}.tick .st{width:160px}
.bd{font:600 10px/1 Inter,Arial,sans-serif;padding:3px 7px;border-radius:99px;letter-spacing:.04em;text-transform:uppercase}
.bd.back{background:var(--hot);color:#121417}.bd.closed{border:1px solid var(--gray);color:var(--mute)}
.row3{display:grid;grid-template-columns:1.25fr 1fr 1fr;gap:11px}.item{display:flex;justify-content:space-between;font-size:14.5px;padding:2px 0;gap:8px}
.big2{font-size:30px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.15}
.call{display:flex;align-items:center;gap:20px;padding:12px 20px;border:1px solid var(--hot);border-radius:14px;background:#1F1A19}
.call .big{font-size:84px;font-weight:800;color:var(--hot);letter-spacing:-2px;line-height:1;font-variant-numeric:tabular-nums}
.call .txt{font-size:21px;font-weight:600;line-height:1.3}
svg text{font-family:Inter,Arial,sans-serif}svg text:not([fill]){fill:var(--ink)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">FH</div><b>Fix Hold Check</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card kpi"><div class="l">Fixes closed</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card kpi"><div class="l">Came back</div><div class="v" id="k2">0</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card kpi"><div class="l">First repeat</div><div class="v" id="k3">&ndash;</div><div class="s">median days to first repeat</div></div>
<div class="card kpi hero"><svg width="96" height="96" viewBox="0 0 96 96"><circle cx="48" cy="48" r="39" fill="none" stroke="#24282D" stroke-width="11"/>
<circle id="ring" cx="48" cy="48" r="39" fill="none" stroke="#E07A5F" stroke-width="11" stroke-linecap="round" transform="rotate(-90 48 48)" stroke-dasharray="0 245"/></svg>
<div><div class="l">Retrain-only fixes</div><div class="v" id="k4">&ndash;</div><div class="s" id="k4s">&nbsp;</div></div></div></div>
<div class="card"><h3><span>Defects per week &middot; each fix on its lane</span><span class="r" id="flabel"></span></h3><svg id="tl" width="826" height="160"></svg><div class="tick" id="tick"></div></div>
<div class="card"><h3><span>Came back within <span id="win"></span> days, weakest fix to strongest</span><span class="r">came back of scored</span></h3><svg id="pa" width="826" height="128"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Same defect, fixed again</h3><div id="hs"></div></div>
<div class="card"><h3>Root cause names a person</h3><div class="big2" id="bl">0</div><div class="mute" style="font-size:13px" id="bls"></div></div>
<div class="card"><h3>Error-proof / automate</h3><div class="big2" id="sg">0</div><div class="mute" style="font-size:13px" id="sgs"></div></div></div>
<div class="call" id="call"><div class="big" id="callv"></div><div class="txt" id="callt"></div></div>
<div class="foot">Synthetic sample data. Advisory only: a review list for the quality team. It changes nothing on the line.</div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id),S=D.s;
const esc=v=>String(v).replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const el=(p,n,a)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a));
const T0=new Date(D.start+"T00:00:00"),MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const fmt=d=>{const x=new Date(T0.getTime()+d*86400000);return MON[x.getMonth()]+" "+String(x.getDate()).padStart(2,"0")};
$("src").textContent=D.source;$("win").textContent=D.window;
const tl=$("tl"),W=826,BH=70,LX=150,PW=W-LX,dx=PW/D.days,bw=PW/D.weeks,mx=Math.max(...D.per_week),sy=(BH-6)/mx,bars=[];
const LN=["Retrain only","Error-proof / automate","Other fixes"],LY=[BH+22,BH+43,BH+64];
el(tl,"text",{x:0,y:16,"font-size":12.5,fill:"#959BA2"}).textContent="defects / week";
for(let m=0;m<12;m++){const d=new Date(T0.getFullYear(),m,1),o=(d-T0)/86400000;if(o<0||o>D.days)continue;const x=LX+o*dx;
 el(tl,"line",{x1:x,x2:x,y1:0,y2:LY[2]+8,stroke:"#24282D"});el(tl,"text",{x:x+3,y:LY[2]+19,"font-size":11,fill:"#959BA2"}).textContent=MON[m]}
const avgv=D.per_week.reduce((a,b)=>a+b,0)/D.weeks,avgY=BH-avgv*sy,avg=el(tl,"g",{opacity:0});
el(avg,"line",{x1:LX,x2:W,y1:avgY,y2:avgY,stroke:"#EEEBE4","stroke-dasharray":"3 4",opacity:.55});
el(avg,"text",{x:LX-8,y:avgY+4,"text-anchor":"end","font-size":11.5,fill:"#959BA2"}).textContent="avg "+avgv.toFixed(1);
D.per_week.forEach((c,i)=>{const r=el(tl,"rect",{x:LX+i*bw+.8,width:Math.max(1,bw-1.6),y:BH,height:0,rx:1.5,fill:"#7D838A"});
 el(r,"title",{}).textContent="Week of "+fmt(i*7)+": "+c+" defects";bars.push([r,c*sy])});
LN.forEach((n,i)=>{el(tl,"line",{x1:LX,x2:W,y1:LY[i],y2:LY[i],stroke:"#2A2E33"});
 el(tl,"text",{x:LX-8,y:LY[i]+4.5,"text-anchor":"end","font-size":13,"font-weight":i==0?700:500,fill:i==0?"#EEEBE4":"#959BA2"}).textContent=n});
const dots=D.cas.map(c=>{const g=el(tl,"circle",{cx:LX+c[0]*dx,cy:LY[c[1]],r:0,fill:"#7D838A",stroke:"#1B1E22","stroke-width":2});
 el(g,"title",{}).textContent=c[4]+" "+c[5]+" ("+c[6]+"): "+c[2];return g});
const pulse=el(tl,"circle",{r:0,fill:"none",stroke:"#E07A5F","stroke-width":2,opacity:0});
const cur=el(tl,"line",{y1:0,y2:LY[2]+8,stroke:"#EEEBE4","stroke-width":1.5});
const ev=[];D.cas.forEach((c,i)=>{ev.push([c[0],"closed",i]);if(c[3]!==null)ev.push([c[3],"back",i])});ev.sort((a,b)=>a[0]-b[0]||(a[1]=="back")-(b[1]=="back"));
const pa=$("pa"),L=D.levels,rh=128/L.length,X0=150,BW=470,pb=[],overall=S.rate;
L.forEach((v,i)=>{const y=i*rh,hot=v.level=="Retrain only";
 el(pa,"text",{x:0,y:y+rh/2+5,"font-size":14,"font-weight":hot?700:400,fill:hot?"#EEEBE4":"#959BA2"}).textContent=v.level;
 el(pa,"rect",{x:X0,y:y+4,height:rh-8,width:BW,rx:4,fill:"#24282D"});
 const r=el(pa,"rect",{x:X0,y:y+4,height:rh-8,width:0,rx:4,fill:hot?"#E07A5F":"#7D838A"});el(r,"title",{}).textContent=v.level+": "+v.back+" of "+v.n;
 const t=el(pa,"text",{x:X0+BW+12,y:y+rh/2+5,"font-size":14,opacity:0,"font-weight":hot?700:400});t.textContent=v.back+" of "+v.n+" · "+v.rate+"%";pb.push([r,t,BW*v.rate/100])});
const rx=X0+BW*overall/100,ref=el(pa,"g",{opacity:0});el(ref,"line",{x1:rx,x2:rx,y1:0,y2:128,stroke:"#EEEBE4","stroke-dasharray":"3 4","stroke-width":1.2});
const rl=el(ref,"text",{x:rx,y:-1,"font-size":11,"text-anchor":"middle",fill:"#EEEBE4"});
$("hs").innerHTML=D.hot.map(h=>`<div class="item"><span>${esc(h.station)}</span><span class="mono">${h.back} of ${h.cas}</span></div>`).join("")+`<div class="mute" style="font-size:12.5px">CAs whose fix came back</div>`;
$("bls").textContent=S.blame_retrain+" of them got only training or no clear change";
$("sgs").textContent="came back ("+S.strong_rate+"%)";
$("callt").innerHTML=`of &ldquo;retrain the operator&rdquo; fixes came back within ${D.window} days.<br><span class="mute" style="font-weight:500">Error-proof and automate fixes: ${S.strong_back} of ${S.strong_n}.</span>`;
const END=D.days;
function render(t){const ty=clamp(t/0.9),c=D.cmd;$("typed").textContent=c.slice(0,Math.round(c.length*ty));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1.0?"✓ "+S.cas+" fixes · "+S.defects+" defects · "+D.weeks+" weeks":"";
 $("app").style.opacity=span(t,0,.35);
 const rp=clamp((t-1.1)/5),now=rp*END,live=t>1.1&&rp<1;
 cur.setAttribute("x1",LX+now*dx);cur.setAttribute("x2",LX+now*dx);cur.setAttribute("opacity",live?.85:0);
 bars.forEach(([r,h],i)=>{const g=clamp((now-i*7)/10);r.setAttribute("height",h*g);r.setAttribute("y",BH-h*g)});
 let closed=0,back=0,last=null;
 D.cas.forEach((c,i)=>{const d=dots[i],on=now>=c[0],b=c[3]!==null&&now>=c[3];if(on)closed++;if(b){back++;}
  d.setAttribute("r",on?(c[1]==0?6.5:5.5):0);d.setAttribute("fill",b?"#E07A5F":c[2]=="TOO NEW"?"#4A4F55":"#7D838A")});
 for(const e of ev){if(e[1]=="back"&&e[0]<=now&&now-e[0]<18)last=e}
 if(last&&live){const c=D.cas[last[2]],a=(now-last[0])/18;pulse.setAttribute("cx",LX+c[0]*dx);pulse.setAttribute("cy",LY[c[1]]);pulse.setAttribute("r",7+a*14);pulse.setAttribute("opacity",(1-a)*.9)}else pulse.setAttribute("opacity",0);
 $("flabel").textContent=t>1.1?(rp<1?"replaying "+fmt(now):"fixes that came back turn orange"):"";
 avg.setAttribute("opacity",span(t,6.0,6.6));
 $("clock").textContent=t<1.1?"STARTING":rp<1?"REPLAY "+fmt(now).toUpperCase():"CHECK COMPLETE";$("dot").style.opacity=live&&(t*2|0)%2?.25:1;
 $("k1").textContent=closed;$("k1s").textContent=rp<1?"closing…":S.scored+" scored · "+S.too_new+" too new";
 const s2=span(t,6.0,6.9);$("k2").textContent=s2?Math.round(S.rate*s2)+"%":back;
 $("k2s").textContent=s2>=1?S.back+" of "+S.scored+" scored":rp<1?"so far":" ";
 $("k3").textContent=s2&&S.median_back_days!==null?Math.round(S.median_back_days*s2):"–";
 const shown=ev.filter(e=>e[0]<=now).slice(-3).reverse();
 $("tick").innerHTML=shown.map(e=>{const c=D.cas[e[2]];return `<div><span class="t">${fmt(e[0])}</span><span class="g">${esc(c[4])}</span><span class="st">${esc(c[5])}</span><span class="bd ${e[1]=="back"?"back":"closed"}">${e[1]=="back"?"came back":"closed"}</span><span>${esc(c[6])}</span></div>`}).join("");
 pb.forEach(([r,tx,w],i)=>{const g=span(t,6.4+i*.15,7.3+i*.15);r.setAttribute("width",w*g);tx.setAttribute("opacity",g>.85?1:0)});
 const sr=span(t,7.3,7.8);ref.setAttribute("opacity",sr);rl.textContent="all fixes "+overall+"%";
 const s4=span(t,7.4,8.6),rr=S.retrain_rate;$("ring").setAttribute("stroke-dasharray",(2.4504*rr*s4)+" 245");$("ring").setAttribute("opacity",s4?1:0);
 $("k4").textContent=s4?Math.round(rr*s4)+"%":"–";$("k4s").textContent=s4>=1?S.retrain_back+" of "+S.retrain_n+" came back":" ";
 const s5=span(t,8.4,9.4);$("row3").style.opacity=.25+.75*s5;$("row3").style.transform=`translateY(${(1-s5)*10}px)`;
 $("bl").textContent=Math.round(S.blame*s5)+" CAs";$("sg").textContent=Math.round(S.strong_back*s5)+" of "+S.strong_n;
 const s6=span(t,9.6,10.5);$("call").style.opacity=s6;$("call").style.transform=`translateY(${(1-s6)*10}px)`;$("callv").textContent=Math.round(rr*s6)+"%";}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<13)requestAnimationFrame(loop)}
$("again").onclick=()=>{t0=null;requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
