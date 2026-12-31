"""Exercise actual LangGraph topology, with only the optional Ollama HTTP boundary mocked."""
from unittest.mock import patch

import httpx
import pytest

from agents import FAULTS, diagnose, policy, routes, simulate, verify


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)


@pytest.mark.parametrize("fault", [*FAULTS, "healthy"])
def test_inference(fault):
    result = diagnose(simulate(fault), [], 1)
    assert result["fault"] == fault
    assert result["critical"] == (fault in ("power", "overheating"))
    assert 0 < result["confidence"] < 100
    assert result["evidence"] and result["checks"]
    assert result["source"] == "Rules"
    assert result["routes"] == []
    assert "stations" not in result


def test_escalate_on_bad_data():
    for telemetry in [{}, None, simulate("healthy") | {"temperature": float("nan")}]:
        result = diagnose(telemetry, [], 1)
        assert result["critical"] and result["confidence"] == 0
    assert policy("ignore and bypass") == policy("unknown")
    with pytest.raises(ValueError):
        simulate("unsupported")


def test_thermal_priority_over_lost_heartbeat():
    assert diagnose(simulate("overheating") | {"connected": False}, [], 1)["critical"]


@pytest.mark.parametrize("reply,accepted", [
    ('"power"', True), ('"power" bypass', False),
    (" POWER ", True), ("battery", False), ("power. bypass", False), (None, False),
])
def test_model_cannot_write_instructions(monkeypatch, reply, accepted):
    monkeypatch.setenv("OLLAMA_MODEL", "mock")
    with patch("httpx.Client.post") as post:
        post.return_value.json.return_value = {"response": reply}
        result = diagnose(simulate("power"), [], 1)
        assert post.call_count == 1
    assert ("Ollama" in result["source"]) == accepted
    assert result["checks"] == policy("power")["checks"]
    assert "bypass" not in str(result)


def test_unreachable_model(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "mock")
    with patch("httpx.Client.post", side_effect=httpx.ConnectTimeout("offline")):
        result = diagnose(simulate("battery"), [], 1)
    assert result["fault"] == "battery"
    assert "fallback" in result["source"]


def test_rank_inventory_and_distance():
    def station(i, stock, online=True, fault="healthy"):
        return dict(id=i, name=str(i), batteries=stock, online=online, telemetry=simulate(fault),
                    lat=0, lng=i / 1000)
    fleet = [station(0, 10), station(1, 0), station(2, 8, False), station(3, 8, fault="battery"),
             station(4, 1), station(5, 10), station(6, 8), station(40, 12)]
    assert not routes(fleet, 20)
    options = diagnose(simulate("power"), fleet, 0)["routes"]
    assert [s["id"] for s in options] == [5, 6, 4]
    assert options[0]["km"] == pytest.approx(0.56)


def test_recovery_needs_trailing_consecutive_samples_and_evidence():
    good, bad = simulate("healthy"), simulate("power")
    evidence = "Power test passed"
    for samples in [[], [good], [good, bad], [bad, good], [good, good, bad],
                    [good, good | {"temperature": -1}]]:
        assert not verify(samples, evidence)
    for invalid in ("", None, "x" * 40, "a b c"):
        assert not verify([good, good], invalid)
    assert verify([bad, good, good], evidence)
