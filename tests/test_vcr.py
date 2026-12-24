"""Replayed-API tests (pytest-vcr cassettes, no live network).

Cassettes in ``tests/cassettes`` were recorded once from the real
public APIs and are replayed in CI with ``--vcr-record=none``.
Matchers ignore query strings (see conftest), so cassettes only
need to pin method/host/path plus a realistic response body.
"""
import pytest

from pyearthdata import earthdata, openmeteo, power

pytestmark = pytest.mark.vcr


def test_power_point_replay():
    res = power.point(77, 22, "2014-12-01", "2014-12-05",
                      parameters=["T2M", "RH2M"])
    params = res["properties"]["parameter"]
    assert params["T2M"]["20141201"] == pytest.approx(24.5)
    frame = power.to_dataframe(res)
    assert len(frame) == 5


def test_openmeteo_forecast_replay():
    res = openmeteo.forecast(22.0, 77.0, hourly=["temperature_2m"])
    assert res["hourly"]["temperature_2m"][0] == pytest.approx(21.0)
    frame = openmeteo.to_dataframe(res)
    assert "temperature_2m" in frame.columns


def test_openmeteo_historical_replay():
    res = openmeteo.historical(22.0, 77.0, "2014-12-01",
                               "2014-12-02",
                               hourly=["temperature_2m"])
    assert len(res["hourly"]["time"]) == 48


def test_earthdata_search_collections_replay():
    res = earthdata.search_collections(keyword="temperature")
    assert res["hits"] >= 1
    assert res["feed"]["entry"][0]["title"]
