"""Build a read-only, self-contained review of a recorded simulation."""
import base64
import json
from html import escape
from pathlib import Path

root = Path(__file__).resolve().parents[1]
case = json.loads((root / "reports/incident-7.json").read_text(encoding="utf-8-sig"))
diagnosis = case["diagnosis"]
image = base64.b64encode((root / "reports/overview.png").read_bytes()).decode()
routes = "".join(f'<p><strong>{escape(r["name"])}</strong> · {r["km"]} km · {r["batteries"]} batteries</p>' for r in diagnosis["routes"])
events = "".join(f'<li><span>{escape(e["actor"])}</span>{escape(e["message"])}</li>' for e in case["events"])
assert case["status"] == "closed" and case["station_id"] == 3 and len(case["events"]) == 8
readings = "".join(f'<p>#{i} &nbsp; {s["voltage"]} V · {s["charger_kw"]} kW · {s["battery_amps"]} A · {s["temperature"]} °C · {"Connected" if s["connected"] else "Offline"}</p>' for i, s in enumerate(case["samples"],1))
content = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VoltGuardian AI · Incident review</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f7f9;color:#122530;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1100px;margin:auto;padding:24px}}
header{{background:#101e27;color:white;padding:20px 0}}header b{{color:#b7f565}}h1{{font-size:clamp(30px,5vw,52px);line-height:1.1;letter-spacing:-.04em;margin:24px 0 12px}}header p{{color:#c2d2d9}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:18px}}article,details{{padding:22px;background:white;border:1px solid #dae1e6;border-radius:16px}}
h2{{font-size:20px;margin:0 0 12px}}li{{padding:9px 0;border-bottom:1px solid #eee}}li::marker,span{{color:#086647;font-weight:600}}span{{display:block;font-size:13px;text-transform:uppercase}}ol{{padding-left:24px}}summary{{cursor:pointer;font-weight:700}}details{{margin-top:18px}}img{{display:block;width:100%;margin-top:18px}}small{{color:#526774}}
</style>
<header><main><b>VoltGuardian AI &nbsp; / &nbsp; HackSmart 2.0</b> &nbsp; · &nbsp; Simulated case
<h1>Kothrud is back in service</h1>
<p>Incident 7 · Pune · Overheating · Closed with human approval</p></main></header>
<main><section><article><span>01 &nbsp; First report</span><h2>74 °C triggered a thermal alert</h2>
<p>{escape(" · ".join(diagnosis["evidence"]))}. The rule engine assigned {diagnosis["confidence"]}% confidence. This score is a heuristic.</p>
<strong>Partner checks</strong><p>{escape(" ".join(diagnosis["checks"]))}</p>
<hr><h2>Alternative stations</h2>{routes}<small>Inventory at diagnosis. Distances are straight-line estimates.</small></article>
<article><span>02 &nbsp; Incident timeline</span><h2>Eight recorded events</h2><ol>{events}</ol></article>
<article><span>03 &nbsp; Repair and verification</span><h2>Two consecutive healthy readings</h2>
<p>Technician evidence · {escape(case["evidence"])}</p>{readings}</article>
<article><span>04 &nbsp; Approval</span><h2>The API rejected early closure</h2><p>The automated service check attempted to close after one healthy sample. The API returned HTTP 409. After the second healthy sample, the administrator successfully reopened the site.</p>
<small>This is a recorded simulation. The automated test duration does not estimate real repair time.</small></article></section>
<details><summary>View the dashboard before the simulation</summary><img alt="Pune station network and initial incidents" src="data:image/png;base64,{image}"></details></main></html>"""
(root / "Incident-Review.html").write_text(content,encoding="utf8")

# Provide an offline event replay even when the browser capture is unavailable.
demo = root / "VoltGuardian-Demo.html"
if not demo.exists():
    replay = """<div class="controls">
    <button id="back">← Back</button><button id="play">Play</button><button id="next">Next →</button>
    <output aria-live="polite"></output></div><style>
    .controls{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:20px}
    button{background:#142833;color:white;border:0;border-radius:8px;padding:10px 18px;font:inherit;cursor:pointer}
    #play{background:#bbfa68;color:#102531}output{color:#086647;font-weight:bold}
    li{opacity:.35}li.active{opacity:1;background:#e6facf;border-radius:8px;padding:10px}
    li.seen{opacity:1}</style>"""
    player = """<script>
    let i=0,t; const events=[...document.querySelectorAll('li')],q=s=>document.querySelector(s);
    function stop(){clearInterval(t);t=null;q('#play').textContent='Play'}
    function show(n){i=Math.min(events.length-1,Math.max(0,n));
      events.forEach((e,j)=>e.className=j<i?'seen':i===j?'active':'');
      q('output').textContent='Recorded event '+(i+1)+' of '+events.length;
      if(i===events.length-1)stop()}
    q('#next').onclick=()=>show(i+1);q('#back').onclick=()=>show(i-1);
    q('#play').onclick=()=>{if(t)return stop();if(i===events.length-1)show(0);
      q('#play').textContent='Pause';t=setInterval(()=>show(i+1),4000)};
    onkeydown=e=>{if(e.key==='ArrowLeft')show(i-1);if(e.key==='ArrowRight')show(i+1)};show(0);
    </script>"""
    demo.write_text(content.replace("<main><section>", "<main>"+replay+"<section>")
                    .replace("</html>",player+"</html>"),encoding="utf8")
