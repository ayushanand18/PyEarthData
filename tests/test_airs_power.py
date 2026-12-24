"""Tests for airs (golden WMTS params, validation) and power."""
import datetime

import pytest

from pyearthdata import airs, power


@pytest.fixture
def captured(monkeypatch):
    calls = []

    def fake_get(url, args, ctype, **kwargs):
        calls.append((url, args, ctype))
        return "RESPONSE"

    monkeypatch.setattr(airs, "get", fake_get)
    return calls


def test_rel_humidity_golden_params(captured):
    out = airs.rel_humidity(
        layer="AIRS_L2_RelativeHumidity_500hPa_Night",
        tilematrix=3, tilecol=1, tilerow=1, date="2011-10-08")
    assert out == "RESPONSE"
    url, args, ctype = captured[0]
    assert url == \
        "https://map1.vis.earthdata.nasa.gov/wmts-geo/wmts.cgi"
    assert args["layer"] == \
        "AIRS_L2_RelativeHumidity_500hPa_Night"
    assert args["TileMatrix"] == 3
    assert args["TileCol"] == 1
    assert args["TileRow"] == 1
    assert args["TIME"] == "2011-10-08"
    assert args["Format"] == "image/png"


def test_format_is_honoured_and_date_objects_accepted(captured):
    airs.co(layer="AIRS_L2_Carbon_Monoxide_500hPa_Volume_Mixing_Ratio_Day",
            tilematrix=3, tilecol=1, tilerow=1,
            date=datetime.date(2011, 10, 8), format="jpg")
    _, args, ctype = captured[0]
    assert args["Format"] == "image/jpeg"
    assert args["TIME"] == "2011-10-08"


@pytest.mark.parametrize("func,layer", [
    (airs.rel_humidity, "AIRS_L2_Temperature_500hPa_Day"),
    (airs.co, "AIRS_L2_Dust_Score_Day"),
    (airs.dust, "AIRS_L2_Dust_Score_DayX"),
    (airs.temp, "AIRS_L2_Surface_Air_Temperature_DayX"),
    (airs.so2, "AIRS_Prata_SO2_Index_DayX"),
])
def test_invalid_layer_fails_before_network(captured, func, layer):
    with pytest.raises(ValueError, match="Invalid layer"):
        func(layer=layer, tilematrix=3, tilecol=1, tilerow=1,
             date="2011-10-08")
    assert captured == []


def test_invalid_format_fails_before_network(captured):
    with pytest.raises(ValueError, match="Invalid format"):
        airs.dust(layer="AIRS_L2_Dust_Score_Day", tilematrix=3,
                  tilecol=1, tilerow=1, date="2011-10-08",
                  format="tiff")
    assert captured == []


def test_map_underlay_uses_500m_tilematrixset(captured):
    airs.map_underlay(tilematrix=2, tilecol=2, tilerow=0,
                      date="2011-10-08")
    _, args, _ = captured[0]
    assert args["tilematrixset"] == "EPSG4326_500m"
    assert args["layer"] == "BlueMarble_NextGeneration"


# -- power ------------------------------------------------------------

@pytest.fixture
def power_calls(monkeypatch):
    calls = []

    def fake_get_json(url, args, **kwargs):
        calls.append((url, args))
        return {"properties": {"parameter": {}}}

    monkeypatch.setattr(power, "get_json", fake_get_json)
    return calls


def test_point_builds_daily_request(power_calls):
    power.point(77, 22, "2014-12-01", "2014-12-05",
                parameters=["T2M", "RH2M"])
    url, args = power_calls[0]
    assert url.endswith("/daily/point")
    assert args["parameters"] == "T2M,RH2M"
    assert args["start"] == "20141201"
    assert args["end"] == "20141205"
    assert args["community"] == "RE"


def test_point_monthly_uses_year_month(power_calls):
    power.point(77, 22, "2014-12-01", "2015-02-01",
                temporal="monthly")
    _, args = power_calls[0]
    assert args["start"] == "201412"
    assert args["end"] == "201502"


def test_point_accepts_int_dates_and_string_params(power_calls):
    power.point(77, 22, 20141201, 20141205, parameters="t2m,rh2m")
    _, args = power_calls[0]
    assert args["parameters"] == "T2M,RH2M"


@pytest.mark.parametrize("kwargs,match", [
    ({"parameters": ["NOPE"]}, "Unknown POWER parameter"),
    ({"community": "XX"}, "community must be"),
    ({"temporal": "weekly"}, "temporal must be"),
])
def test_point_validation(power_calls, kwargs, match):
    with pytest.raises(ValueError, match=match):
        power.point(77, 22, "2014-12-01", "2014-12-05", **kwargs)
    assert power_calls == []


def test_point_rejects_bad_coordinates(power_calls):
    with pytest.raises(ValueError):
        power.point(200, 22, "2014-12-01", "2014-12-05")
    with pytest.raises(ValueError):
        power.point(77, 95, "2014-12-01", "2014-12-05")


def test_region_uses_regional_endpoint(power_calls):
    power.region((76.0, 21.0, 78.0, 23.0), "2014-12-01",
                 "2014-12-05")
    url, args = power_calls[0]
    assert url.endswith("/daily/regional")
    assert args["latitude-min"] == 21.0
    assert args["longitude-max"] == 78.0
    with pytest.raises(ValueError):
        power.region((78.0, 21.0, 76.0, 23.0), "2014-12-01",
                     "2014-12-05")


def test_get_temp_deprecated_alias_keeps_legacy_params(power_calls):
    with pytest.warns(DeprecationWarning):
        power.get_temp(77, 22, 20141201, 20141205)
    _, args = power_calls[0]
    assert args["parameters"] == "QV2M,RH2M,PRECTOTCORR"


def test_power_to_dataframe():
    pd = pytest.importorskip("pandas")
    data = {"properties": {"parameter": {
        "T2M": {"20141201": 20.0, "20141202": 21.0},
        "RH2M": {"20141201": 50.0, "20141202": 55.0}}}}
    frame = power.to_dataframe(data)
    assert list(frame.columns) == ["RH2M", "T2M"] or \
        set(frame.columns) == {"T2M", "RH2M"}
    assert len(frame) == 2
    with pytest.raises(ValueError):
        power.to_dataframe({"nope": {}})
