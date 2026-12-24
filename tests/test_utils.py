"""Tests for pyearthdata.utils: tile maths, dates, client."""
import pytest

from pyearthdata import utils
from pyearthdata.utils import (Client, PyEarthDataError,
                               format_date, get, latlon_to_tile,
                               parse_date, tile_bounds, tiles_for_bbox,
                               validate_date_range)


class FakeResponse:
    def __init__(self, payload=b"{}", status=200):
        self._content = payload
        self.content = payload
        self.status_code = status
        self.headers = {"Content-Type": "application/json"}
        self.url = "https://example.org"

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"{self.status_code} error")

    def json(self):
        import json
        return json.loads(self.content.decode("utf-8"))


class FakeSession:
    def __init__(self, response):
        self._response = response
        self.calls = 0
        self.headers = {}

    def get(self, url, params=None, stream=True, timeout=None, **kw):
        self.calls += 1
        self._response.url = url
        return self._response

    def mount(self, *a, **kw):
        pass


# -- Tile maths: known values computed from the EPSG:4326 scheme --
# At zoom 3 there are 16 columns x 8 rows of 22.5-degree tiles.

def test_latlon_to_tile_known_point():
    assert latlon_to_tile(22.0, 77.0, 3) == (11, 3)
    assert latlon_to_tile(0.0, 0.0, 3) == (8, 4)
    assert latlon_to_tile(89.0, -179.0, 3) == (0, 0)


def test_latlon_to_tile_edges_clamped():
    assert latlon_to_tile(90.0, 180.0, 3) == (15, 0)
    assert latlon_to_tile(-90.0, -180.0, 3) == (0, 7)


def test_tile_bounds_inverts_latlon_to_tile():
    col, row = latlon_to_tile(22.0, 77.0, 3)
    lon_min, lat_min, lon_max, lat_max = tile_bounds(col, row, 3)
    assert lon_min <= 77.0 <= lon_max
    assert lat_min <= 22.0 <= lat_max
    assert tile_bounds(11, 2, 3) == (67.5, 22.5, 90.0, 45.0)


def test_tiles_for_bbox_row_major():
    assert tiles_for_bbox((76.0, 21.0, 78.0, 23.0), 3) == [
        (11, 2), (11, 3)]


@pytest.mark.parametrize("lat,lon", [(91.0, 0.0), (-91.0, 0.0),
                                     (0.0, 181.0), (0.0, -181.0)])
def test_validate_lat_lon_rejects_each_arg(lat, lon):
    with pytest.raises(ValueError):
        utils.validate_lat_lon(lat, lon)


def test_latlon_to_tile_rejects_bad_zoom():
    with pytest.raises(ValueError):
        latlon_to_tile(0.0, 0.0, -1)
    with pytest.raises(ValueError):
        latlon_to_tile(0.0, 0.0, "high")


def test_validate_bbox_rejects_inverted_and_malformed():
    with pytest.raises(ValueError):
        utils.validate_bbox((78.0, 21.0, 76.0, 23.0))
    with pytest.raises(ValueError):
        utils.validate_bbox((76.0, 21.0, 78.0))


# -- Dates ----------------------------------------------------------

def test_parse_and_format_date_forms():
    import datetime
    assert parse_date("2014-12-01") == datetime.date(2014, 12, 1)
    assert parse_date("20141201") == datetime.date(2014, 12, 1)
    assert parse_date(20141201) == datetime.date(2014, 12, 1)
    assert parse_date(datetime.datetime(2014, 12, 1, 9, 30)) == \
        datetime.date(2014, 12, 1)
    assert format_date("20141201") == "2014-12-01"
    assert format_date("2014-12-01", "%Y%m%d") == "20141201"


def test_parse_date_rejects_garbage():
    with pytest.raises(ValueError):
        parse_date("01/12/2014")
    with pytest.raises(ValueError):
        parse_date(123)


def test_validate_date_range_order():
    with pytest.raises(ValueError):
        validate_date_range("2020-02-01", "2020-01-01")
    first, last = validate_date_range("2020-01-01", "2020-02-01")
    assert first.isoformat() == "2020-01-01"


# -- Client -----------------------------------------------------------

def test_client_get_json_and_cache(tmp_path):
    client = Client(cache_dir=str(tmp_path / "cache"))
    fake = FakeSession(FakeResponse(b'{"a": 1}'))
    client._session = fake
    assert client.get_json("https://example.org", {"a": "1"}) == {"a": 1}
    assert client.get_json("https://example.org", {"a": "1"}) == {"a": 1}
    assert fake.calls == 1  # second call served from disk cache
    client.clear_cache()
    assert client.get_json("https://example.org", {"a": "1"}) == {"a": 1}
    assert fake.calls == 2


def test_client_wraps_http_errors():
    client = Client()
    client._session = FakeSession(FakeResponse(b"no", status=503))
    with pytest.raises(PyEarthDataError):
        client.get("https://example.org", {})


def test_client_rejects_invalid_json():
    client = Client()
    client._session = FakeSession(FakeResponse(b"not json"))
    with pytest.raises(PyEarthDataError):
        client.get_json("https://example.org", {})


def test_module_get_backwards_compatible(monkeypatch):
    fake = FakeSession(FakeResponse(b"tile-bytes"))
    monkeypatch.setattr(utils, "_default_client",
                        Client(cache_dir=None))
    utils._default_client._session = fake
    out = get("https://example.org/wmts", {"layer": "X"}, "image/png")
    assert out.content == b"tile-bytes"
    assert fake.calls == 1


def test_fetch_concurrently_preserves_order():
    out = utils.fetch_concurrently(lambda x: x * 2, [3, 1, 2],
                                   max_workers=3)
    assert out == [6, 2, 4]
    assert utils.fetch_concurrently(lambda x: x, []) == []
