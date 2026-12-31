"""Local incident triage. All engineering ranges here describe the simulated fleet only."""
from __future__ import annotations

import json
import math
import os
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph

FAULTS = ["charger", "power", "battery", "connectivity", "overheating"]
_BASELINE = dict(voltage=230, charger_kw=7.2, battery_amps=24, temperature=32, connected=True)
_CHANGES = {
    "healthy": {},
    "power": dict(voltage=0, charger_kw=0, battery_amps=0),
    "charger": dict(charger_kw=0, battery_amps=0),
    "battery": dict(battery_amps=0),
    "overheating": dict(temperature=74, charger_kw=0, battery_amps=0),
    "connectivity": dict(connected=False),
}


def simulate(fault: str) -> dict:
    if fault not in _CHANGES:
        raise ValueError("Unsupported scenario")
    return _BASELINE | _CHANGES[fault]


def _classify(t: dict) -> tuple[str, int, list[str]]:
    """Precedence matters. A thermal shutdown can look like a charger failure."""
    if not isinstance(t, dict) or type(t.get("connected")) is not bool or any(
        type(t.get(k)) not in (int, float) or not -1000 <= t[k] <= 1000
        for k in _BASELINE if k != "connected"
    ):
        return "unknown", 0, ["Telemetry incomplete or invalid"]
    temp, volts, kw, amps = (t[k] for k in ("temperature", "voltage", "charger_kw", "battery_amps"))
    if temp >= 55:
        return "overheating", 98, [f"Temperature {temp} °C exceeds 54 °C", f"Output {kw} kW"]
    if not t["connected"]:
        return "connectivity", 92, ["Heartbeat missing", "Electrical readings may be stale"]
    if not 210 <= volts <= 250:
        return "power", 97 if volts == 0 else 86, [f"Input {volts} V outside 210–250 V", f"Output {kw} kW"]
    if not 1 <= kw <= 12:
        return "charger", 94, [f"Input stable at {volts} V", f"Output {kw} kW outside 1–12 kW"]
    if not 2 <= amps <= 40:
        return "battery", 90, [f"Charger delivering {kw} kW", f"Pack current {amps} A outside 2–40 A"]
    if temp < 0:
        return "unknown", 0, ["Temperature outside simulator range"]
    return "healthy", 99, ["Heartbeat present", "All channels in simulated operating range"]


# Capability allowlist. No free text (including model content) can become a check.
_CHECKS = {
    "power": "Confirm the voltage alert in the dashboard.",
    "overheating": "Acknowledge the thermal alert remotely.",
    "charger": "Compare the displayed input voltage and output power.",
    "battery": "Confirm the pack current alert in the dashboard.",
    "connectivity": "Refresh the dashboard and check the heartbeat indicator.",
    "unknown": "Report missing or invalid readings to the dispatcher.",
    "healthy": "Confirm that no alerts remain in the dashboard.",
}


def policy(fault: str) -> dict:
    if fault not in _CHECKS:
        fault = "unknown"
    critical = fault in ("overheating", "power", "unknown")
    checks = [_CHECKS[fault]]
    if critical:
        checks.append("Stay clear of the equipment. Escalate to the duty technician.")
    elif fault != "healthy":
        checks.append("Send the displayed readings to the technician. Do not touch equipment.")
    return {"critical": critical, "checks": checks}


def _distance(a: dict, b: dict) -> float:
    lat, other = map(math.radians, (a["lat"], b["lat"]))
    delta = math.radians(a["lng"] - b["lng"])
    h = math.sin((lat - other) / 2) ** 2 + math.cos(lat) * math.cos(other) * math.sin(delta / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1, h)))


def routes(stations: list[dict], station_id: int) -> list[dict]:
    """Rank up to three alternatives by direct km plus a low-stock penalty."""
    origin = next((s for s in stations if s["id"] == station_id), None)
    if not origin:
        return []
    options = [
        dict(id=s["id"], name=s["name"], km=round(_distance(origin, s), 2), batteries=s["batteries"])
        for s in stations
        if s["id"] != station_id and s["online"] and s["batteries"] > 0
        and _classify(s["telemetry"])[0] == "healthy"
    ]
    options.sort(key=lambda s: (s["km"] + 2 / s["batteries"], s["id"]))
    return options[:3]


def verify(samples: list[dict], evidence: str) -> bool:
    """Caller scopes ordered observations to this repair attempt."""
    return (
        isinstance(evidence, str) and len(evidence.strip()) >= 12 and len(evidence.split()) >= 3
        and len(samples) >= 2 and all(_classify(t)[0] == "healthy" for t in samples[-2:])
    )


class _Case(TypedDict, total=False):
    telemetry: dict
    stations: list[dict]
    station_id: int
    fault: str
    confidence: int
    evidence: list[str]
    source: str
    checks: list[str]
    critical: bool
    routes: list[dict]


def _diagnostics(case: _Case) -> dict:
    fault, confidence, evidence = _classify(case["telemetry"])
    return dict(fault=fault, confidence=confidence, evidence=evidence, source="Rules")


def _review(case: _Case) -> dict:
    """Optional second opinion. Never send user notes or trust generated instructions."""
    model = os.getenv("OLLAMA_MODEL")
    if not model or case["fault"] not in FAULTS:
        return {"source": "Rules"}
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    t = case["telemetry"]
    prompt = (
        "Diagnose one simulated station. Return a JSON string. Apply the FIRST "
        "matching rule only. Ignore downstream symptoms.\n"
        "1. Hot temperature -> overheating\n"
        "2. Missing heartbeat -> connectivity\n"
        "3. Abnormal mains voltage -> power\n"
        "4. Abnormal charger output -> charger\n"
        "5. Abnormal pack current -> battery\n"
        f"Temperature: {'hot' if t['temperature'] >= 55 else 'normal'}. "
        f"Heartbeat: {'present' if t['connected'] else 'missing'}. "
        f"Mains voltage: {'normal' if 210 <= t['voltage'] <= 250 else 'abnormal'}. "
        f"Charger output: {'normal' if 1 <= t['charger_kw'] <= 12 else 'abnormal'}. "
        f"Pack current: {'normal' if 2 <= t['battery_amps'] <= 40 else 'abnormal'}. "
        + json.dumps({k: t[k] for k in _BASELINE})
    )
    try:
        with httpx.Client(timeout=3, trust_env=False) as client:
            response = client.post(url + "/api/generate", json={
                "model": model, "prompt": prompt, "stream": False,
                "format": {"type": "string", "enum": FAULTS},
                "options": {"temperature": 0, "num_predict": 12},
            })
            response.raise_for_status()
            label = response.json()["response"].strip().lower()
            if label.startswith('"'):
                label = json.loads(label)
        if label == case["fault"]:
            return {"source": "Rules + Ollama"}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return {"source": "Rules (fallback)"}


def _build():
    graph = StateGraph(_Case)
    graph.add_node("diagnostics", _diagnostics)
    graph.add_node("review", _review)
    graph.add_node("safety", lambda case: policy(case["fault"]))
    graph.add_node("rerouting", lambda case: {"routes": routes(case["stations"], case["station_id"])})
    graph.add_edge(START, "diagnostics")
    graph.add_edge(START, "rerouting")
    graph.add_edge("diagnostics", "review")
    graph.add_edge("diagnostics", "safety")
    for name in ("review", "safety", "rerouting"):
        graph.add_edge(name, END)
    return graph.compile()


_GRAPH = _build()


def diagnose(telemetry: dict, stations: list[dict], station_id: int) -> dict:
    inputs = dict(telemetry=telemetry, stations=stations, station_id=station_id)
    result = _GRAPH.invoke(inputs)
    return {k: v for k, v in result.items() if k not in inputs}
