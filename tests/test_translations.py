"""Translation files stay consistent with each other and with the code."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).parent.parent / "custom_components" / "solaredge_portal"


def _flat(d, p=""):
    out = {}
    for k, v in d.items():
        out.update(_flat(v, p + k + ".") if isinstance(v, dict) else {p + k: v})
    return out


def _load(rel):
    return _flat(json.loads((ROOT / rel).read_text(encoding="utf-8")))


def test_same_keys_in_all_languages():
    base = _load("strings.json")
    assert set(_load("translations/en.json")) == set(base)
    assert set(_load("translations/pl.json")) == set(base)
    assert _load("translations/en.json") == base  # en.json mirrors strings.json


def test_no_empty_values():
    for rel in ("strings.json", "translations/en.json", "translations/pl.json"):
        assert all(isinstance(v, str) and v.strip() for v in _load(rel).values()), rel


def test_code_uses_only_translated_keys():
    base = _load("strings.json")
    flow = (ROOT / "config_flow.py").read_text(encoding="utf-8")
    for step in re.findall(r'step_id="(\w+)"', flow):
        assert f"config.step.{step}.title" in base, step
    for err in re.findall(r'errors\[[^\]]+\]\s*=\s*"(\w+)"', flow):
        assert f"config.error.{err}" in base, err
    sensor = (ROOT / "sensor.py").read_text(encoding="utf-8")
    keys = set(re.findall(r'key="(\w+)"', sensor)) | set(re.findall(r'_energy\("(\w+)"', sensor))
    for k in keys:
        assert f"entity.sensor.{k}.name" in base, k
