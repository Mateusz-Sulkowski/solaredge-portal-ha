"""Testy parsera na odpowiedziach zebranych z prawdziwego portalu (2026-12-05, dane zanonimizowane)."""
import importlib.util
import pathlib

import pytest

_p = pathlib.Path(__file__).parent.parent / "custom_components" / "solaredge_portal" / "parser.py"
_spec = importlib.util.spec_from_file_location("se_parser", _p)
parser = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(parser)

ENERGY = {"summary": {"production": 2337.0, "consumption": None},
          "chart": {"measurements": [
              {"measurementTime": "2026-12-03T00:00:00+01:00", "production": 1101},
              {"measurementTime": "2026-12-04T00:00:00+01:00", "production": 369},
              {"measurementTime": "2026-12-05T00:00:00+01:00", "production": 867}]}}


def test_live_power():
    assert parser.parse_live_power({"currentAcPower": 0.0, "maxAcPower": 8400.0}) == {"current_power_w": 0.0, "max_power_w": 8400.0}


def test_status():
    assert parser.parse_status({"connectivityStatus": "ONLINE", "active": True}) == {"status": "Online"}
    assert parser.parse_status({"connectivityStatus": "OFFLINE"}) == {"status": "Offline"}


def test_alerts():
    assert parser.parse_alerts({"totalAlertsCount": 0}) == {"alerts": 0}


def test_equipment():
    d = {"inverters": {"totalCount": 1}, "optimizers": {"totalCount": 28}, "storage": None}
    assert parser.parse_equipment(d) == {"optimizer_count": 28, "inverter_count": 1}


def test_energy():
    assert parser.energy_total_kwh(ENERGY) == 2.337
    assert parser.energy_by_day_kwh(ENERGY) == {"2026-12-03": 1.101, "2026-12-04": 0.369, "2026-12-05": 0.867}


@pytest.mark.parametrize("fn,bad", [
    (parser.parse_live_power, {"foo": 1}), (parser.parse_live_power, "<html>"),
    (parser.parse_status, {}), (parser.parse_alerts, []),
    (parser.energy_total_kwh, {"summary": {}}), (parser.energy_by_day_kwh, {"chart": {}}),
])
def test_format_change_raises(fn, bad):
    with pytest.raises(parser.ParseError):
        fn(bad)


def test_sites():
    d = {"totalSitesInSearch": 1, "page": [{"solarFieldId": 1234567, "name": "Example site", "status": "ACTIVE"}]}
    assert parser.parse_sites(d) == [{"id": "1234567", "name": "Example site"}]
    assert parser.parse_sites({"page": []}) == []
    with pytest.raises(parser.ParseError):
        parser.parse_sites({"foo": 1})
