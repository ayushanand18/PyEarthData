"""Tests for openmeteo, gibs, earthdata and era5 modules."""
import pytest

from pyearthdata import earthdata, era5, gibs, openmeteo


@pytest.fixture
def om_calls(monkeypatch):
    calls = []

    def fake_get_json(url, args, **kwargs):
        calls.append((url, args))
        return {"hourly": {"time": [], "temperature_2m": []}}

    monkeypatch.setattr(openmeteo, "get_json", fake_get_json)
    return calls


def test_forecast_defaults_and_endpoint(om_calls):
    openmeteo.forecast(22.0, 77.0)
    url, args = om_calls[0]
    assert url == "https://api.open-meteo.com/v1/forecast"
    assert args["latitude"] == 22.0
    assert "temperature_2m" in args["hourly"]
    assert args["forecast_days"] == 7


def test_forecast_explicit_dates_replace_window(om_calls):
    openmeteo.forecast(22.0, 77.0, start_date="2024-01-01",
                       end_date="2024-01-03",
                       hourly=["temperature_2m"],
                       daily=["temperature_2m_max"])
    _, args = om_calls[0]
    assert args["start_date"] == "2024-01-01"
    assert args["daily"] == "temperature_2m_max"
    assert "forecast_days" not in args
    with pytest.raises(ValueError, match="together"):
        openmeteo.forecast(22.0, 77.0, start_date="2024-01-01")


def test_historical_uses_archive_endpoint(om_calls):
    openmeteo.historical(22.0, 77.0, "2014-12-01", "2014-12-05")
    url, args = om_calls[0]
    assert url == "https://archive-api.open-meteo.com/v1/archive"
    assert openmeteo.archive is openmeteo.historical
    with pytest.raises(ValueError):  # end before start
        openmeteo.historical(22.0, 77.0, "2014-12-05", "2014-12-01")


def test_openmeteo_unknown_variable_fails_locally(om_calls):
    with pytest.raises(ValueError, match="Unknown hourly"):
        openmeteo.forecast(22.0, 77.0, hourly=["not_a_variable"])
    with pytest.raises(ValueError, match="Unknown daily"):
        openmeteo.forecast(22.0, 77.0, daily=["not_daily"])
    with pytest.raises(ValueError):
        openmeteo.forecast(95.0, 77.0)
    assert om_calls == []


def test_air_quality_domains_and_defaults(om_calls):
    openmeteo.air_quality(28.6, 77.2, hourly=["pm2_5", "european_aqi"])
    url, args = om_calls[0]
    assert "air-quality" in url
    assert args["domains"] == "auto"
    with pytest.raises(ValueError, match="domains"):
        openmeteo.air_quality(28.6, 77.2, domains="mars")
    with pytest.raises(ValueError, match="Unknown hourly"):
        openmeteo.air_quality(28.6, 77.2, hourly=["temperature_2m"])


def test_openmeteo_to_dataframe():
    pytest.importorskip("pandas")
    data = {"hourly": {
        "time": ["2024-01-01T00:00", "2024-01-01T01:00"],
        "temperature_2m": [10.0, 11.0], "precipitation": [0.0, 0.1]}}
    frame = openmeteo.to_dataframe(data)
    assert list(frame.columns) == ["precipitation", "temperature_2m"] \
        or set(frame.columns) == {"temperature_2m", "precipitation"}
    assert len(frame) == 2
    with pytest.raises(ValueError):
        openmeteo.to_dataframe(data, section="minutely")
    with pytest.raises(ValueError):
        openmeteo.to_dataframe({"hourly": {}})


# -- gibs -------------------------------------------------------------

_CAP_XML = b"""<?xml version="1.0"?>
<Capabilities xmlns="http://www.opengis.net/wmts/1.0"
  xmlns:ows="http://www.opengis.net/ows/1.1">
 <Contents>
  <Layer><ows:Title>Surface Air Temperature</ows:Title>
   <ows:Identifier>AIRS_L2_Surface_Air_Temperature_Day</ows:Identifier>
   <Format>image/png</Format></Layer>
  <Layer><ows:Title>Blue Marble</ows:Title>
   <ows:Identifier>BlueMarble_NextGeneration</ows:Identifier>
   <Format>image/jpeg</Format></Layer>
 </Contents>
</Capabilities>"""


def test_parse_capabilities_and_filter(monkeypatch):
    layers = gibs._parse_capabilities(_CAP_XML)
    assert [x["identifier"] for x in layers] == [
        "AIRS_L2_Surface_Air_Temperature_Day",
        "BlueMarble_NextGeneration"]
    monkeypatch.setattr(gibs, "get_capabilities",
                        lambda **kw: layers)
    assert gibs.list_layers() == [x["identifier"] for x in layers]
    assert gibs.list_layers(search="temperature") == [
        "AIRS_L2_Surface_Air_Temperature_Day"]
    assert gibs.list_layers(search="marble") == [
        "BlueMarble_NextGeneration"]


def test_gibs_get_tile_params(monkeypatch):
    calls = []
    monkeypatch.setattr(
        gibs, "get",
        lambda url, args, ctype, **kw: calls.append((url, args))
        or "RESP")
    out = gibs.get_tile("Some_Layer", 3, 11, 3, "2011-10-08")
    assert out == "RESP"
    _, args = calls[0]
    assert args["TileCol"] == 11 and args["TIME"] == "2011-10-08"
    with pytest.raises(ValueError):
        gibs.get_tile("", 3, 11, 3, "2011-10-08")
    with pytest.raises(ValueError):
        gibs.get_tile("X", 3, 11, 3, "2011-10-08", format="gif")


def test_fetch_tiles_for_bbox_and_save(tmp_path, monkeypatch):
    class Resp:
        content = b"png-bytes"

    monkeypatch.setattr(gibs, "get_tile",
                        lambda *a, **kw: Resp())
    tiles = gibs.fetch_tiles_for_bbox(
        "Layer", (76.0, 21.0, 78.0, 23.0), 3, "2011-10-08")
    assert [(t["tilecol"], t["tilerow"]) for t in tiles] == [
        (11, 2), (11, 3)]
    dest = gibs.save_tile(tiles[0]["response"], tmp_path / "t.png")
    assert dest.read_bytes() == b"png-bytes"


def test_stitch_tiles_mosaic():
    Image = pytest.importorskip("PIL.Image")
    import io

    class Resp:
        def __init__(self, colour):
            buf = io.BytesIO()
            Image.new("RGB", (4, 4), colour).save(buf, "PNG")
            self.content = buf.getvalue()

    tiles = [
        {"tilecol": 0, "tilerow": 0, "response": Resp("red")},
        {"tilecol": 1, "tilerow": 0, "response": Resp("blue")},
    ]
    mosaic = gibs.stitch_tiles(tiles)
    assert mosaic.size == (8, 4)
    with pytest.raises(ValueError):
        gibs.stitch_tiles([])


# -- earthdata ----------------------------------------------------------

def test_granule_search_requires_dataset():
    with pytest.raises(ValueError, match="short_name"):
        earthdata.search_granules(start="2020-01-01",
                                  end="2020-01-02")


def test_search_collections_builds_query(monkeypatch):
    calls = []
    monkeypatch.setattr(
        earthdata, "get_json",
        lambda url, args, **kw: calls.append((url, args)) or {})
    earthdata.search_collections(keyword="temperature",
                                  bbox=(76, 21, 78, 23),
                                  temporal=("2020-01-01",
                                            "2020-02-01"))
    url, args = calls[0]
    assert url.endswith("/collections.json")
    assert args["bounding_box"] == "76.0,21.0,78.0,23.0"
    assert args["temporal"].startswith("2020-01-01T00:00:00Z")


def test_granule_urls_filters_data_links():
    result = {"feed": {"entry": [{
        "links": [
            {"href": "https://x/data.hdf", "rel": "http://e/data#",
             "inherited": True},
            {"href": "https://x/browse.png", "rel": "http://e/browse"},
            {"href": "https://x/data.hdf", "rel": "http://e/data#",
             "inherited": True},
        ]}]}}
    assert earthdata.granule_urls(result) == ["https://x/data.hdf"]
    assert earthdata.granule_urls({}) == []


def test_token_resolution_and_download_guard(monkeypatch, tmp_path):
    monkeypatch.delenv("EARTHDATA_TOKEN", raising=False)
    assert earthdata.get_token() is None
    assert earthdata.get_token("abc") == "abc"
    monkeypatch.setenv("EARTHDATA_TOKEN", "env-token")
    assert earthdata.get_token() == "env-token"
    monkeypatch.delenv("EARTHDATA_TOKEN")
    with pytest.raises(ValueError, match="EARTHDATA_TOKEN"):
        earthdata.download_urls(["https://x/f.hdf"], str(tmp_path))


def test_stac_search_posts_query(monkeypatch):
    import types

    from pyearthdata import utils as _utils

    class PostResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"type": "FeatureCollection", "features": []}

    class PostSession:
        def __init__(self):
            self.calls = []

        def post(self, url, json=None, timeout=None):
            self.calls.append((url, json))
            return PostResp()

    session = PostSession()
    fake_client = types.SimpleNamespace(session=session,
                                        timeout=(1, 1))
    monkeypatch.setattr(_utils, "_get_default_client",
                        lambda: fake_client)
    out = earthdata.stac_search(collections=["hlss30"],
                                bbox=[76, 21, 78, 23],
                                start="2020-01-01", end="2020-02-01")
    assert out["type"] == "FeatureCollection"
    url, query = session.calls[0]
    assert url.endswith("/LPCLOUD/search")
    assert query["collections"] == ["hlss30"]
    with pytest.raises(ValueError, match="together"):
        earthdata.stac_search(start="2020-01-01")


def test_download_writes_new_files(monkeypatch, tmp_path):
    class Resp:
        content = b"granule-bytes"

    monkeypatch.setattr(earthdata, "get", lambda *a, **kw: Resp())
    out = earthdata.download_urls(["https://x/new.hdf"],
                                  str(tmp_path), token="t")
    assert out[0].read_bytes() == b"granule-bytes"


def test_get_capabilities_fetches_and_parses(monkeypatch):
    class Resp:
        content = _CAP_XML

    monkeypatch.setattr(gibs, "get", lambda *a, **kw: Resp())
    layers = gibs.get_capabilities()
    assert layers[0]["identifier"] == \
        "AIRS_L2_Surface_Air_Temperature_Day"
    assert layers[0]["formats"] == ["image/png"]


def test_download_skips_existing_files(monkeypatch, tmp_path):
    target = tmp_path / "f.hdf"
    target.write_bytes(b"already here")
    monkeypatch.setattr(
        earthdata, "get",
        lambda *a, **kw: (_ for _ in ()).throw(
            AssertionError("network called for existing file")))
    out = earthdata.download_urls(["https://x/f.hdf"], str(tmp_path),
                                  token="t")
    assert out == [target]


# -- era5 ---------------------------------------------------------------

def test_build_request_single_level_area_order():
    req = era5.build_request(
        "reanalysis-era5-single-levels",
        ["2m_temperature", "total_precipitation"],
        "2020-01-01", "2020-01-31", area=(76, 21, 78, 23))
    assert req["area"] == [23.0, 76.0, 21.0, 78.0]  # N, W, S, E
    assert req["year"] == ["2020"] and req["month"] == ["01"]
    assert req["day"][0] == "01" and req["day"][-1] == "31"
    assert "pressure_level" not in req


def test_build_request_pressure_levels():
    req = era5.build_request(
        "reanalysis-era5-pressure-levels", ["temperature"],
        "2020-01-01", "2020-03-01", pressure_levels=["500", "850"])
    assert req["pressure_level"] == ["500", "850"]
    assert req["month"] == ["01", "02", "03"]
    with pytest.raises(ValueError, match="pressure_levels"):
        era5.build_request(
            "reanalysis-era5-pressure-levels", ["temperature"],
            "2020-01-01", "2020-01-02")
    with pytest.raises(ValueError, match="do not apply"):
        era5.build_request(
            "reanalysis-era5-single-levels", ["2m_temperature"],
            "2020-01-01", "2020-01-02", pressure_levels=["500"])


@pytest.mark.parametrize("kwargs,match", [
    ({"dataset": "era5-mars"}, "Unknown dataset"),
    ({"variables": ["2m_temp"]}, "Unknown ERA5 variable"),
    ({"data_format": "csv"}, "data_format"),
    ({"pressure_levels": ["999"]}, "pressure level"),
])
def test_build_request_validation(kwargs, match):
    base = {"dataset": "reanalysis-era5-single-levels",
            "variables": ["2m_temperature"],
            "start": "2020-01-01", "end": "2020-01-02"}
    base.update(kwargs)
    if "pressure_levels" in kwargs:
        base["dataset"] = "reanalysis-era5-pressure-levels"
        base["variables"] = ["temperature"]
    with pytest.raises(ValueError, match=match):
        era5.build_request(**base)


def test_era5_download_needs_cds_extra():
    try:
        import cdsapi  # noqa: F401
        pytest.skip("cdsapi installed; ImportError path not taken")
    except ImportError:
        pass
    req = era5.build_request(
        "reanalysis-era5-single-levels", ["2m_temperature"],
        "2020-01-01", "2020-01-02")
    with pytest.raises(ImportError, match="cdsapi"):
        era5.download("reanalysis-era5-single-levels", req, "x.nc")
