"""Defensive parsing of SolarEdge portal JSON. No Homeassistant imports (testable).

Formats verified on a residential account (2026-12-05). Portal energy values are in Wh.
"""
from __future__ import annotations

from typing import Any


class ParseError(Exception):
    """Portal returned something we cannot understand."""


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def _dict(v: Any, what: str) -> dict:
    if not isinstance(v, dict):
        raise ParseError(f"portal format changed: {what} is not a JSON object")
    return v


def parse_live_power(data: Any) -> dict[str, Any]:
    d = _dict(data, "live-power")
    p = _num(d.get("currentAcPower"))
    if p is None:
        raise ParseError("portal format changed: missing currentAcPower")
    out: dict[str, Any] = {"current_power_w": p}
    if (m := _num(d.get("maxAcPower"))) is not None:
        out["max_power_w"] = m
    return out


def parse_status(data: Any) -> dict[str, Any]:
    d = _dict(data, "communication")
    st = d.get("connectivityStatus")
    if not isinstance(st, str):
        raise ParseError("portal format changed: missing connectivityStatus")
    return {"status": "Online" if st.upper() == "ONLINE" else "Offline"}


def parse_alerts(data: Any) -> dict[str, Any]:
    n = _num(_dict(data, "alertTotalCount").get("totalAlertsCount"))
    if n is None:
        raise ParseError("portal format changed: missing totalAlertsCount")
    return {"alerts": int(n)}


def parse_equipment(data: Any) -> dict[str, Any]:
    d = _dict(data, "equipment")
    out: dict[str, Any] = {}
    for key, dst in (("optimizers", "optimizer_count"), ("inverters", "inverter_count")):
        block = d.get(key)
        if isinstance(block, dict) and (n := _num(block.get("totalCount"))) is not None:
            out[dst] = int(n)
    return out


def energy_total_kwh(data: Any) -> float:
    """summary.production [Wh] -> kWh."""
    summary = _dict(_dict(data, "energy").get("summary"), "energy.summary")
    wh = _num(summary.get("production"))
    if wh is None:
        raise ParseError("portal format changed: missing summary.production")
    return round(wh / 1000, 3)


def energy_by_day_kwh(data: Any) -> dict[str, float]:
    """chart.measurements -> {'2026-12-05': kWh}."""
    chart = _dict(_dict(data, "energy").get("chart"), "energy.chart")
    ms = chart.get("measurements")
    if not isinstance(ms, list):
        raise ParseError("portal format changed: missing chart.measurements")
    out: dict[str, float] = {}
    for m in ms:
        if isinstance(m, dict) and isinstance(m.get("measurementTime"), str):
            wh = _num(m.get("production"))
            if wh is not None:
                out[m["measurementTime"][:10]] = round(wh / 1000, 3)
    return out


def parse_sites(data: Any) -> list[dict[str, str]]:
    """searchSites -> [{'id': '1234567', 'name': 'Example site'}]."""
    page = _dict(data, "searchSites").get("page")
    if not isinstance(page, list):
        raise ParseError("portal format changed: missing sites list (page)")
    out = []
    for s in page:
        if isinstance(s, dict) and (sid := _num(s.get("solarFieldId"))) is not None:
            out.append({"id": str(int(sid)), "name": str(s.get("name") or int(sid))})
    return out
