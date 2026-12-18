"""Self-contained HTML dashboard: `buried-ask sample --html out.html`.

No external requests. A reading line sweeps down every email at once, word by word,
and each ask lights up when the line reaches it. All numbers come from the same
Report as the text output; the page computes nothing new.
"""
from __future__ import annotations

import html
import json

from .core import WPM, Report, analyze, ask_first
from .load import Email
from .report import clip

MAX_COLS = 24


def build_data(rep: Report, source: str, synthetic: bool) -> dict:
    shown = sorted(rep.results, key=lambda r: r.sent)[-MAX_COLS:]
    worst = rep.ranked[0]
    moved = analyze(Email(worst.subject, ask_first(worst)))
    n = len(rep.asking)
    return {
        "source": "sent_sample.mbox (synthetic)" if synthetic else source,
        "cmd": f"buried-ask {source} --html dashboard.html",
        "synthetic": synthetic, "wpm": WPM, "limit": rep.limit,
        "emails": [{"s": r.subject, "n": r.total, "d": r.depth, "w": r.ask.words if r.ask else 0,
                    "a": r.ask.text if r.ask else ""} for r in shown],
        "kpi": {"read": len(rep.results), "asking": n, "median": rep.median, "median_s": rep.median_s,
                "buried": len(rep.buried), "pct": rep.buried_pct, "deepest": worst.depth,
                "deepest_s": round(worst.seconds), "undated": len(rep.undated)},
        "ranked": [{"s": r.subject, "d": r.depth, "sec": round(r.seconds), "a": r.ask.text} for r in rep.ranked[:5]],
        "moved": {"s": worst.subject, "before": worst.depth, "after": moved.depth},
        "silent": {"n": len(rep.silent), "names": [clip(r.subject, 32) for r in rep.silent[:2]]},
        "stacked": {"n": len(rep.stacked), "max": max((len(r.asks) for r in rep.stacked), default=0)},
        "hedged": len(rep.hedged),
    }


def render_html(rep: Report, source: str, synthetic: bool = False) -> str:
    data = json.dumps(build_data(rep, source, synthetic), separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    return PAGE.replace("__TITLE__", html.escape(f"Buried Ask Finder - {source}")).replace("__DATA__", data)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{--bg:#121417;--panel:#1B1E22;--line:#2A2E33;--ink:#EEEBE4;--mute:#959BA2;--hot:#E07A5F;--gray:#7D838A}
*{box-sizing:border-box;margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.35 Inter,"Segoe UI",Arial,sans-serif}
.app{width:900px;margin:0 auto;padding:11px 18px;display:grid;grid-template-columns:minmax(0,1fr);gap:8px}.mono{font-family:"DejaVu Sans Mono",Menlo,monospace}.mute{color:var(--mute)}
.bar{display:flex;justify-content:space-between;align-items:center}.brand{display:flex;gap:10px;align-items:center}.brand b{font-size:18px}
.logo{width:30px;height:30px;border-radius:8px;background:var(--hot);display:grid;place-items:center;font:700 13px/1 "DejaVu Sans Mono",monospace;color:#121417}
.chip{font-size:12.5px;padding:3px 9px;border:1px solid var(--line);border-radius:99px;color:var(--mute)}
.pill{font:600 12.5px/1 "DejaVu Sans Mono",monospace;padding:7px 11px;border:1px solid var(--line);border-radius:99px;display:flex;gap:8px;align-items:center;min-width:176px;justify-content:center}
.dot{width:8px;height:8px;border-radius:50%;background:var(--hot)}button{background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:5px 10px;cursor:pointer;font-size:12.5px}
.cmd{font:13.5px/1 "DejaVu Sans Mono",monospace;background:#0D0F11;border:1px solid var(--line);border-radius:10px;padding:10px 12px;display:flex;justify-content:space-between;white-space:pre}
.cmd .p{color:var(--hot)}.caret{display:inline-block;width:8px;height:15px;background:var(--ink);vertical-align:-2px;margin-left:1px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:11px 16px}
h3{font-size:12.5px;font-weight:600;color:var(--mute);letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px;display:flex;justify-content:space-between}
h3 .r{text-transform:none;letter-spacing:0;display:flex;gap:14px;font-weight:500}h3 i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.kpis{display:grid;grid-template-columns:1fr 1fr 1fr 1.75fr;gap:11px}.l{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.05em}
.v{font-size:36px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.5px;line-height:1.15}.s{font-size:12.5px;color:var(--mute)}
.gauge{display:flex;gap:16px;align-items:center;padding:8px 16px}.gauge .v{font-size:50px;line-height:1}
.tick{font:12.5px/1 "DejaVu Sans Mono",monospace;height:47px;overflow:hidden;margin-top:4px;border-top:1px solid var(--line);padding-top:4px}
.tick div{display:flex;gap:12px;align-items:center;height:21px;color:var(--mute);white-space:nowrap}.tick .t{width:72px;color:var(--ink)}.tick .g{width:236px;color:var(--ink);overflow:hidden;text-overflow:ellipsis}.tick .q{overflow:hidden;text-overflow:ellipsis;flex:1}
.row3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:11px}.row3 b{font-size:22px;font-variant-numeric:tabular-nums}.row3 .s{line-height:1.3;margin-top:1px}
.call{display:flex;align-items:center;gap:22px;padding:8px 22px;border:1px solid var(--hot);border-radius:14px;background:#1F1A19}
.big{font-size:90px;font-weight:800;color:var(--hot);letter-spacing:-2px;line-height:1.05;white-space:nowrap;font-variant-numeric:tabular-nums}.big small{font-size:44px;letter-spacing:-.5px;margin-left:10px}
.txt{font-size:24px;font-weight:650;line-height:1.25}.txt span{display:block;font-size:15.5px;font-weight:500;color:var(--mute);margin-top:3px}
svg{display:block}svg text{font-family:Inter,Arial,sans-serif;font-variant-numeric:tabular-nums}.foot{font-size:11.5px;text-align:center;color:var(--mute)}
</style></head><body><div class="app" id="app">
<div class="bar"><div class="brand"><div class="logo">BA</div><b>Buried Ask Finder</b><span class="chip" id="src"></span></div>
<div style="display:flex;gap:8px"><div class="pill"><span class="dot" id="dot"></span><span id="clock">STARTING</span></div><button id="again">Replay</button></div></div>
<div class="cmd"><span><span class="p">$ </span><span id="typed"></span><span class="caret" id="caret"></span></span><span class="mute" id="done"></span></div>
<div class="kpis"><div class="card"><div class="l">Emails read</div><div class="v" id="k1">0</div><div class="s" id="k1s">&nbsp;</div></div>
<div class="card"><div class="l">Deepest ask</div><div class="v" id="k2">&ndash;</div><div class="s" id="k2s">&nbsp;</div></div>
<div class="card"><div class="l">No reply-by date</div><div class="v" id="k3">&ndash;</div><div class="s" id="k3s">&nbsp;</div></div>
<div class="card gauge"><svg width="84" height="84" viewBox="0 0 84 84"><circle cx="42" cy="42" r="35" fill="none" stroke="#24282D" stroke-width="11"/>
<circle id="ring" cx="42" cy="42" r="35" fill="none" stroke="#E07A5F" stroke-width="11" transform="rotate(-90 42 42)" stroke-dasharray="0 220"/></svg>
<div><div class="l">Asks that are buried</div><div class="v" id="k4">&ndash;</div><div class="s" id="k4s">&nbsp;</div></div></div></div>
<div class="card"><h3><span id="ct"></span><span class="r"><span><i style="background:#7D838A"></i>words before the ask</span><span><i style="background:#E07A5F"></i>buried ask</span><span><i style="background:#EEEBE4"></i>early ask</span></span></h3>
<svg id="ch" width="830" height="212"></svg><div class="tick" id="tick"></div></div>
<div class="card"><h3><span>Deepest asks</span><span class="r">words before the ask &middot; reading time</span></h3><svg id="rk" width="830" height="130"></svg></div>
<div class="row3" id="row3"><div class="card"><h3>Same email, ask moved up</h3><b id="c1"></b><div class="s" id="c1s"></div></div>
<div class="card"><h3>No ask found</h3><b id="c2"></b><div class="s" id="c2s"></div></div>
<div class="card"><h3>Harder to answer</h3><b id="c3"></b><div class="s" id="c3s"></div></div></div>
<div class="call" id="call"><div class="big"><span id="callv"></span><small>words</small></div><div class="txt">before the typical email here<br>asks for anything.<span id="calls"></span></div></div>
<div class="foot" id="foot"></div>
</div><script>
const D=__DATA__,NS="http://www.w3.org/2000/svg",$=id=>document.getElementById(id),K=D.kpi,E=D.emails;
const el=(p,n,a,txt)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(txt!=null)e.textContent=txt;p.appendChild(e);return e};
const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>1-Math.pow(1-clamp(x),3),span=(t,a,b)=>ease((t-a)/(b-a)),cut=(s,n)=>s.length>n?s.slice(0,n-3).trimEnd()+"...":s;
const pl=(n,w)=>n+" "+w+(n===1?"":"s");
$("src").textContent=D.source;$("ct").textContent=E.length<K.read?"Latest "+E.length+" of "+K.read+" emails, read top to bottom":pl(E.length,"email")+", read top to bottom";
$("foot").textContent=(D.synthetic?"Synthetic sample data. ":"Read on this machine. ")+"Asks are found by rules, so check the list before you act on it. Reading time assumes "+D.wpm+" words a minute.";
const ch=$("ch"),X0=34,X1=744,Y0=6,H=188,MAX=Math.max(...E.map(e=>e.n),D.limit*2),sy=H/MAX,pitch=Math.min(44,(X1-X0)/E.length),cw=pitch-5,cols=[];
const step=MAX>400?200:MAX>220?100:50;for(let w=0;w<=MAX;w+=step){const y=Y0+w*sy;el(ch,"line",{x1:X0,x2:X1,y1:y,y2:y,stroke:"#2A2E33"});el(ch,"text",{x:X0-8,y:y+4,"text-anchor":"end","font-size":11.5,fill:"#959BA2"},w)}
E.forEach((e,i)=>{const x=X0+i*pitch+3,none=e.d===null,hot=!none&&e.d>D.limit,d=none?e.n:e.d,ah=Math.max(6,e.w*sy);
 const bg=el(ch,"rect",{x,y:Y0,width:cw,height:Math.max(2,e.n*sy),rx:3,fill:"#24282D"});el(bg,"title",{},e.s+": "+(none?"no ask found":d+" words before the ask"));
 const g=el(ch,"rect",{x,y:Y0,width:cw,height:0,rx:3,fill:none?"#4A4F56":"#7D838A"});
 const a=el(ch,"rect",{x,y:Y0+d*sy+(d?1:0),width:cw,height:none?0:ah,rx:3,fill:hot?"#E07A5F":"#EEEBE4",opacity:0});
 const n=el(ch,"text",{x:x+cw/2,y:Y0+(none?e.n*sy:d*sy+ah)+14,"text-anchor":"middle","font-size":none?11:12.5,"font-weight":700,fill:none?"#959BA2":"#EEEBE4",opacity:0,stroke:"#1B1E22","stroke-width":4,"paint-order":"stroke"},none?"none":d);cols.push({d,g,a,n,e,none})});
const rule=(w,txt,sub,c)=>{const y=Y0+w*sy,g=el(ch,"g",{opacity:0});el(g,"line",{x1:X0,x2:X1+4,y1:y,y2:y,stroke:c,"stroke-width":1.5,"stroke-dasharray":"4 4"});el(g,"text",{x:X1+9,y:y+1,"font-size":12.5,"font-weight":700,fill:"#EEEBE4"},txt);el(g,"text",{x:X1+9,y:y+15,"font-size":11.5,fill:"#959BA2"},sub);return g};
const rl=rule(D.limit,"word "+D.limit,Math.round(D.limit/D.wpm*60)+" seconds in","#EEEBE4"),rm=K.median-D.limit>30*MAX/H?rule(K.median,"typical: "+K.median,K.median_s+" seconds in","#E07A5F"):null;
const cur=el(ch,"line",{x1:X0,x2:X1,stroke:"#EEEBE4","stroke-width":2});
const hits=cols.filter(c=>!c.none).sort((a,b)=>a.d-b.d);
const rk=$("rk"),RH=26,RX=222,RW=470,rows=D.ranked.map((r,i)=>{const y=i*RH,w=RW*r.d/D.ranked[0].d;el(rk,"text",{x:0,y:y+18,"font-size":14,fill:"#EEEBE4","font-weight":i?400:700},cut(r.s,28));
 el(rk,"rect",{x:RX,y:y+3,width:RW+10,height:RH-6,rx:4,fill:"#24282D"});const b=el(rk,"rect",{x:RX,y:y+3,width:0,height:RH-6,rx:4,fill:"#7D838A"}),a=el(rk,"rect",{x:RX,y:y+3,width:8,height:RH-6,rx:3,fill:"#E07A5F",opacity:0});
 const q=el(rk,"text",{x:RX+9,y:y+17.5,"font-size":12.5,"font-weight":600,fill:"#121417",opacity:0},cut(r.a,Math.max(8,Math.floor((w-14)/6.9)))),v=el(rk,"text",{x:830,y:y+18,"text-anchor":"end","font-size":14,"font-weight":700,fill:"#EEEBE4",opacity:0},r.d+" · "+r.sec+" s");return{b,a,q,v,w}});
$("c2").textContent=pl(D.silent.n,"email");$("c2s").textContent=D.silent.n?D.silent.names.join(", "):"every email asks for something";
$("c3").textContent=D.stacked.n+" stacked, "+D.hedged+" hedged";
$("c3s").textContent=(D.stacked.n?"up to "+D.stacked.max+" asks in one email":"one ask per email")+(D.hedged?"; “I was wondering if...”":"");
$("c1s").textContent="words before the ask, “"+cut(D.moved.s,24)+"”";
$("calls").textContent=K.median_s+" seconds of reading. "+K.buried+" of "+K.asking+" asks start after word "+D.limit+".";
function render(t){$("app").style.opacity=span(t,0,.35);$("typed").textContent=D.cmd.slice(0,Math.round(D.cmd.length*clamp(t/.9)));$("caret").style.opacity=t<1.2&&(t*3|0)%2==0?1:0;
 $("done").textContent=t>1?"✓ "+pl(K.read,"email")+" · "+pl(K.asking,"ask"):"";
 const p=clamp((t-1.1)/4.9),w=p*MAX,y=Y0+w*sy;cur.setAttribute("y1",y);cur.setAttribute("y2",y);cur.setAttribute("opacity",t>1.1&&p<1?.9:0);
 cols.forEach(c=>{c.g.setAttribute("height",Math.min(w,c.d)*sy);const on=w>=c.d&&t>1.1;c.a.setAttribute("opacity",on&&!c.none?1:0);c.n.setAttribute("opacity",on?1:0)});
 const seen=hits.filter(c=>w>=c.d&&t>1.1);$("tick").replaceChildren(...seen.slice(-2).reverse().map(c=>{const r=document.createElement("div");[["t","word "+c.d],["g",c.e.s],["q",c.e.a]].forEach(([k,x])=>{const s=document.createElement("span");s.className=k;s.textContent=x;r.appendChild(s)});return r}));
 $("clock").textContent=t<1.1?"STARTING":p<1?"READING WORD "+String(Math.round(w)).padStart(3,"0"):"DONE";$("dot").style.opacity=p<1&&(t*2|0)%2?.25:1;
 rl.setAttribute("opacity",span(t,1.1+4.9*D.limit/MAX,1.6+4.9*D.limit/MAX));if(rm)rm.setAttribute("opacity",span(t,6.1,6.7));
 const a=span(t,6,7);$("k1").textContent=Math.round(K.read*span(t,1.1,2));$("k1s").textContent=t>1.1?K.asking+" ask for something":"\\u00a0";
 $("k2").textContent=a?Math.round(K.deepest*a):"–";$("k2s").textContent=a?"words in, "+K.deepest_s+" seconds":"\\u00a0";$("k3").textContent=a?Math.round(K.undated*a):"–";$("k3s").textContent=a?"of "+K.asking+" asks":"\\u00a0";
 const b=span(t,6.4,7.6);$("ring").setAttribute("stroke-dasharray",2.199*K.pct*b+" 220");$("ring").setAttribute("opacity",b?1:0);$("k4").textContent=b?Math.round(K.pct*b)+"%":"–";$("k4s").textContent=b?"start after word "+D.limit:"\\u00a0";
 rows.forEach((r,i)=>{const g=span(t,7+i*.16,7.9+i*.16);r.b.setAttribute("width",r.w*g);r.a.setAttribute("x",222+r.w*g+1);r.a.setAttribute("opacity",g?1:0);r.q.setAttribute("opacity",g>.97?1:0);r.v.setAttribute("opacity",g>.85?1:0)});
 const c=span(t,8.5,9.4);$("row3").style.opacity=.25+.75*c;$("row3").style.transform=`translateY(${(1-c)*10}px)`;$("c1").textContent=D.moved.before+" → "+(c?Math.round(D.moved.before+(D.moved.after-D.moved.before)*c):D.moved.before);
 const f=span(t,9.6,10.5);$("call").style.opacity=f;$("call").style.transform=`translateY(${(1-f)*10}px)`;$("callv").textContent=Math.round(K.median*f)}
window.__render=render;let t0=null;
function loop(ts){if(window.__manual)return;if(t0===null)t0=ts;const t=(ts-t0)/1000;render(t);if(t<13)requestAnimationFrame(loop)}
$("again").onclick=()=>{const go=t0===null||performance.now()-t0>=13000;t0=null;if(go)requestAnimationFrame(loop)};render(0);requestAnimationFrame(loop);
</script></body></html>"""
