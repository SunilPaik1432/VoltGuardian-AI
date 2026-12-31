from datetime import datetime, timezone, timedelta
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agents import diagnose, simulate, verify, routes

TECHS = ["tech1", "tech2"]
ROLES = {
    "admin": "admin",
    "partner": "partner",
    "driver": "driver",
    **dict.fromkeys(TECHS, "technician"),
}
Fault = Literal["charger", "power", "battery", "connectivity", "overheating"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Report(Strict):
    station_id: int = Field(ge=1, le=10000)
    fault: Fault


class Assignment(Strict):
    technician: Literal["tech1", "tech2"]


class Repair(Strict):
    evidence: str = Field(min_length=15, max_length=500)


class Sample(Strict):
    fault: Fault | Literal["healthy"]


def now():
    return datetime.now(timezone.utc)


def require(ok, message="Transition unavailable", code=409):
    if not ok:
        raise HTTPException(code, message)


def find(items, key):
    obj = next((item for item in items if item["id"] == key), None)
    require(obj, "Record not found", 404)
    return obj


def report(data, body, at):
    station = find(data["stations"], body.station_id)
    require(station["online"], "Station already under investigation")
    station.update(online=False, telemetry=simulate(body.fault))
    diagnosis = diagnose(station["telemetry"], data["stations"], station["id"])
    due = at + timedelta(minutes=30 if diagnosis["critical"] else 90)
    case = dict(
        id=len(data["incidents"]) + 1,
        station_id=station["id"],
        diagnosis=diagnosis,
        status="reported",
        created=at.isoformat(),
        due=due.isoformat(),
        closed=None,
        samples=[],
        checked=False,
        technician=None,
        evidence="",
        sampled_at=None,
    )
    data["incidents"].insert(0, case)
    return (
        case,
        f"{body.fault.title()} reported · station isolated from routing · technician requested",
    )


def seed():
    sites = [
        ("Shivajinagar", 18.531, 73.845, 11),
        ("Koregaon Park", 18.536, 73.894, 6),
        ("Kothrud", 18.508, 73.807, 9),
        ("Viman Nagar", 18.567, 73.914, 15),
        ("Baner", 18.56, 73.78, 7),
        ("Hadapsar", 18.5, 73.94, 4),
        ("Pune Camp", 18.513, 73.88, 12),
        ("Aundh", 18.56, 73.81, 0),
        ("Swargate", 18.50, 73.86, 8),
        ("Kharadi", 18.55, 73.95, 5),
    ]
    data = dict(
        simulated=True,
        stations=[
            dict(
                id=i,
                name=name,
                lat=lat,
                lng=lng,
                batteries=b,
                online=True,
                telemetry=simulate("healthy"),
            )
            for i, (name, lat, lng, b) in enumerate(sites, 1)
        ],
        incidents=[],
        technicians=TECHS,
    )
    at = now()
    events = []
    for i, f, m in [(2, "connectivity", 22), (1, "overheating", 7)]:
        case, msg = report(
            data, Report(station_id=i, fault=f), at - timedelta(minutes=m)
        )
        events.append((case["id"], msg, case["created"]))
    return data, events


def transition(data, key, action, body, actor, at):
    role = ROLES[actor]
    if action == "report":
        require(role in ("admin", "partner"), "Reporting denied", 403)
        return report(data, body, at)
    case = find(data["incidents"], key)
    station = find(data["stations"], case["station_id"])
    allowed = (action == "check" and role == "partner") or (
        action in ("start", "repair", "sample") and actor == case["technician"]
    )
    require(
        (role == "admin" and action not in ("start", "repair")) or allowed,
        "Permission denied",
        403,
    )
    status = case["status"]
    if action == "check":
        require(status == "reported" and not case["checked"])
        case["checked"] = True
        msg = "Approved safety checklist acknowledged"
    elif action == "assign":
        require(status == "reported")
        case.update(status="assigned", technician=body.technician)
        msg = f"Dispatch approved · assigned to {body.technician}"
    elif action == "start":
        require(status == "assigned")
        case["status"] = "repairing"
        msg = "Repair started"
    elif action == "repair":
        require(status == "repairing")
        require(len(body.evidence.split()) >= 3, "Include at least three words", 422)
        case.update(status="repaired", evidence=body.evidence)
        msg = "Repair evidence recorded"
    elif action == "sample":
        require(status in ("repaired", "verified"))
        reading = simulate(body.fault)
        station["telemetry"] = reading
        case["samples"].append(reading)
        case["sampled_at"] = at.isoformat()
        case["status"] = (
            "verified" if verify(case["samples"], case["evidence"]) else "repaired"
        )
        msg = f"Telemetry · {body.fault} · {case['status']}"
    else:
        require(action == "close" and status == "verified")
        require(
            at - datetime.fromisoformat(case["sampled_at"]) < timedelta(minutes=10),
            "Stale verification. Collect a new sample.",
        )
        require(
            verify(case["samples"], case["evidence"])
            and station["telemetry"] == case["samples"][-1]
        )
        case.update(status="closed", closed=at.isoformat())
        station["online"] = True
        msg = "Return to service approved · incident closed"
    return case, msg


def snapshot(data, events, role):
    current = now()
    for case in data["incidents"]:
        end = datetime.fromisoformat(case["closed"]) if case["closed"] else current
        case["downtime_seconds"] = int(
            (end - datetime.fromisoformat(case["created"])).total_seconds()
        )
        case["breached"] = end > datetime.fromisoformat(case["due"])
        if not case["closed"]:
            case["diagnosis"]["routes"] = routes(data["stations"], case["station_id"])
        case["events"] = events.get(case["id"], [])
        if role == "driver":
            case.update(events=[], evidence="", technician=None)
    return data
