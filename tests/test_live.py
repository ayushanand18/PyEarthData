"""Opt-in live smoke tests. Never run in CI.

Run with: PYEARTHDATA_LIVE=1 pytest tests/test_live.py
These call the real public APIs and need network access.
"""
import pytest

from pyearthdata import openmeteo, power

pytestmark = pytest.mark.live


def test_live_openmeteo_forecast():
    res = openmeteo.forecast(22.0, 77.0, hourly=["temperature_2m"])
    assert res["hourly"]["temperature_2m"]


def test_live_power_point():
    res = power.point(77, 22, "2014-12-01", "2014-12-02")
    assert "parameter" in res["properties"]
