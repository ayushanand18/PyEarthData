"""Tests for pyearthdata.ocean (MODIS ocean-products pipeline).

Unit tests use small synthetic in-memory datasets / DataFrames, so
they need no network. NetCDF tests build tiny files with xarray when
the ``xarray`` extra is installed and skip otherwise. CMR search is
covered both by monkeypatched pagination and by a VCR cassette.
"""
import pytest

from pyearthdata import earthdata, ocean

pd = pytest.importorskip("pandas")
np = pytest.importorskip("numpy")


# -- constants & URL filtering -------------------------------------------

def test_collection_constants():
    assert ocean.COLLECTION_SHORT_NAME == "MODISA_L3m_CHL"
    assert ocean.COLLECTION_VERSION == "2022.0"
    assert ocean.VARIABLE == "chlor_a"
    assert ocean.UNITS == "mg/m3"


def test_product_registry_covers_all_measures():
    products = ocean.list_products()
    assert set(products) == {"chl", "kd", "poc", "pic", "par",
                             "flh", "rrs", "iop", "sst", "nsst", "sst4"}
    assert products["kd"].short_name == "MODISA_L3m_KD"
    assert products["kd"].variable == "Kd_490"
    assert products["sst"].variable == "sst"
    # Resolve by key, short_name and variable name alike.
    assert ocean.product_info("kd").key == "kd"
    assert ocean.product_info("MODISA_L3m_KD").key == "kd"
    assert ocean.product_info("Kd_490").key == "kd"
    assert ocean.product_info(products["poc"]).key == "poc"
    with pytest.raises(ValueError, match="Unknown ocean product"):
        ocean.product_info("not-a-product")


def test_product_urls_filters_variable_and_period():
    def entry(name):
        return {"links": [{"href": f"https://x/{name}",
                           "rel": "http://e/data#", "inherited": True}]}
    result = {"feed": {"entry": [
        entry("AQUA_MODIS.20200801.L3m.DAY.RRS.Rrs_412.4km.nc"),
        entry("AQUA_MODIS.20200801.L3m.DAY.RRS.Rrs_443.4km.nc"),
        entry("AQUA_MODIS.20200801.L3m.8D.RRS.Rrs_443.4km.nc"),
    ]}}
    # Default RRS variable is Rrs_443, daily only here.
    daily = ocean.product_urls(result, product="rrs",
                               temporal_resolution="daily")
    assert len(daily) == 1 and "Rrs_443" in daily[0]
    other = ocean.product_urls(result, product="rrs",
                               variable="Rrs_412")
    assert len(other) == 1 and "Rrs_412" in other[0]
    every = ocean.product_urls(result, product="rrs", variable="")
    assert len(every) == 3


def test_chlorophyll_urls_keeps_nc_only_and_filters_period():
    result = {"feed": {"entry": [{
        "links": [
            {"href": "https://x/AQUA_MODIS.20080801.L3m.DAY.CHL.chlor_a.4km.nc",
             "rel": "http://e/data#", "inherited": True},
            {"href": "https://x/AQUA_MODIS.20080801.L3m.8D.CHL.chlor_a.4km.nc",
             "rel": "http://e/data#", "inherited": True},
            {"href": "https://x/browse.png",
             "rel": "http://e/data#", "inherited": True},
            {"href": "https://x/meta.xml",
             "rel": "http://e/data#", "inherited": True},
        ]}]}}
    assert len(ocean.chlorophyll_urls(result)) == 2
    daily = ocean.chlorophyll_urls(result, temporal_resolution="daily")
    assert len(daily) == 1 and "L3m.DAY" in daily[0]
    eight = ocean.chlorophyll_urls(result, temporal_resolution="8day")
    assert len(eight) == 1 and "L3m.8D" in eight[0]
    with pytest.raises(ValueError, match="temporal_resolution"):
        ocean.chlorophyll_urls(result, temporal_resolution="weekly")


def test_chlorophyll_urls_excludes_aggregates_9km_and_monthly_trap():
    def entry(name):
        return {"links": [{"href": f"https://x/{name}",
                           "rel": "http://e/data#", "inherited": True}]}
    result = {"feed": {"entry": [
        entry("AQUA_MODIS.20080801.L3m.DAY.CHL.chlor_a.4km.nc"),
        entry("AQUA_MODIS.20080801.L3m.DAY.CHL.chlor_a.9km.nc"),
        entry("AQUA_MODIS.20020704_20250228.L3m.CU.CHL.chlor_a.4km.nc"),
        entry("AQUA_MODIS.20080801.L3m.MO.CHL.chlor_a.4km.nc"),
    ]}}
    # Default: dated 4 km only, aggregates excluded (2 remain).
    assert len(ocean.chlorophyll_urls(result)) == 2
    monthly = ocean.chlorophyll_urls(result, temporal_resolution="monthly")
    # "MO" must match the .MO. composite only, not every MODIS URL.
    assert len(monthly) == 1 and "L3m.MO." in monthly[0]
    both = ocean.chlorophyll_urls(result, resolution=None)
    assert len(both) == 3  # 4km+9km daily plus monthly; CU excluded


def test_search_chlorophyll_pins_collection(monkeypatch):
    calls = []

    def fake_all(**kwargs):
        calls.append(kwargs)
        return {"hits": 0, "feed": {"entry": []}}

    monkeypatch.setattr(ocean.earthdata, "search_granules_all", fake_all)
    ocean.search_chlorophyll("2008-08-01", "2008-08-31")
    assert calls[0]["short_name"] == "MODISA_L3m_CHL"
    with pytest.raises(ValueError, match="antimeridian"):
        ocean.search_chlorophyll("2008-08-01", "2008-08-31",
                                 bbox=(170.0, 50.0, -170.0, 60.0))


# -- pagination (P0-2) -----------------------------------------------------

def _page(hits, entries, page_num):
    return {"hits": hits, "feed": {"entry": entries}}


def test_search_granules_all_follows_hits_and_dedupes(monkeypatch):
    pages = {
        1: _page(3, [{"id": "G1", "title": "a"}, {"id": "G2", "title": "b"}], 1),
        2: _page(3, [{"id": "G2", "title": "b"}, {"id": "G3", "title": "c"}], 2),
    }
    monkeypatch.setattr(
        earthdata, "search_granules",
        lambda page_num=1, page_size=2, **kw: pages[page_num])
    out = earthdata.search_granules_all(
        short_name="MODISA_L3m_CHL", page_size=2)
    assert out["hits"] == 3
    assert [e["id"] for e in out["feed"]["entry"]] == ["G1", "G2", "G3"]
    with pytest.raises(ValueError, match="short_name"):
        earthdata.search_granules_all()


def test_search_granules_all_without_hits_field(monkeypatch):
    # Live CMR JSON bodies carry no "hits" (it is a response header);
    # pagination must end on the first short page and report the count.
    pages = {
        1: {"feed": {"entry": [{"id": "G1"}, {"id": "G2"}]}},
        2: {"feed": {"entry": [{"id": "G3"}]}},
    }
    monkeypatch.setattr(
        earthdata, "search_granules",
        lambda page_num=1, page_size=2, **kw: pages[page_num])
    out = earthdata.search_granules_all(short_name="X", page_size=2)
    assert out["hits"] == 3
    assert [e["id"] for e in out["feed"]["entry"]] == ["G1", "G2", "G3"]


def test_search_granules_all_stops_on_short_page(monkeypatch):
    monkeypatch.setattr(
        earthdata, "search_granules",
        lambda page_num=1, page_size=100, **kw:
            _page(250, [{"id": "G1"}], page_num))
    out = earthdata.search_granules_all(short_name="X", page_size=100)
    assert len(out["feed"]["entry"]) == 1


# -- antimeridian (P0-5) ---------------------------------------------------

def test_bbox_crosses_antimeridian():
    assert ocean.bbox_crosses_antimeridian((170.0, 50.0, -170.0, 60.0))
    assert not ocean.bbox_crosses_antimeridian((-170.0, 50.0, 170.0, 60.0))
    assert not ocean.bbox_crosses_antimeridian((10.0, 0.0, 10.0, 5.0))
    with pytest.raises(ValueError):
        ocean.bbox_crosses_antimeridian((1.0, 2.0, 3.0))


def _synthetic_ds():
    xr = pytest.importorskip("xarray")
    lats = np.array([60.0, 55.0, 50.0, 45.0])  # descending, OBPG-style
    lons = np.array([-175.0, -165.0, 165.0, 175.0])
    times = pd.to_datetime(["2008-08-01", "2008-08-09"])
    data = np.ones((2, 4, 4), dtype=float)
    data[0, :, :] = 0.5
    data[1, :, :] = 1.5
    data[1, 0, 0] = np.nan  # one cloudy pixel at peak time
    return xr.Dataset(
        {ocean.VARIABLE: (("time", "lat", "lon"), data)},
        coords={"time": times, "lat": lats, "lon": lons},
    )


def test_subset_bbox_plain_and_crossing():
    ds = _synthetic_ds()
    plain = ocean.subset_bbox(ds, (-170.0, 48.0, -160.0, 57.0))
    assert plain.sizes["lon"] == 1  # only -165 inside
    assert plain.sizes["lat"] == 2  # 55, 50
    cross = ocean.subset_bbox(ds, (170.0, 48.0, -170.0, 57.0))
    # 175 and -175 both inside the wrapped box.
    assert cross.sizes["lon"] == 2
    assert set(np.round(cross["lon"].values).tolist()) == {175.0, -175.0}
    with pytest.raises(ValueError, match="Inverted"):
        ocean.subset_bbox(ds, (-170.0, 57.0, -160.0, 48.0))


def test_subset_bbox_normalises_0_360():
    xr = pytest.importorskip("xarray")
    ds = xr.Dataset(
        {ocean.VARIABLE: (("lat", "lon"), [[1.0, 2.0], [3.0, 4.0]])},
        coords={"lat": [50.0, 55.0], "lon": [190.0, 350.0]})
    out = ocean.subset_bbox(ds, (-175.0, 48.0, -165.0, 57.0))
    # 190 -> -170 (inside), 350 -> -10 (outside).
    assert out.sizes["lon"] == 1
    assert float(out["lon"].values[0]) == pytest.approx(-170.0)


# -- fill handling + open_chlorophyll (P0-3) -------------------------------

def test_open_chlorophyll_masks_fill_and_stacks_time(tmp_path):
    xr = pytest.importorskip("xarray")
    pytest.importorskip("netCDF4")
    lats = np.array([55.0, 50.0])
    lons = np.array([-150.0, -140.0])
    specs = [
        ("AQUA_MODIS.20080801.L3m.DAY.CHL.chlor_a.4km.nc",
         [[0.4, -32767.0], [0.0, 0.6]]),
        ("AQUA_MODIS.20080802.L3m.DAY.CHL.chlor_a.4km.nc",
         [[0.8, 0.9], [1.0, 200.0]]),
    ]
    paths = []
    for name, values in specs:
        ds = xr.Dataset(
            {ocean.VARIABLE: (("lat", "lon"),
                              np.array(values, dtype=float))},
            coords={"lat": lats, "lon": lons},
            attrs={"time_coverage_start": name[11:19]})
        ds[ocean.VARIABLE].attrs["_FillValue"] = -32767.0
        ds[ocean.VARIABLE].attrs["valid_min"] = 0.001
        ds[ocean.VARIABLE].attrs["valid_max"] = 100.0
        path = tmp_path / name
        ds.to_netcdf(path)
        paths.append(path)
    out = ocean.open_chlorophyll(paths)
    assert out.sizes["time"] == 2
    first = out[ocean.VARIABLE].isel(time=0).values
    assert np.isnan(first[0, 1])  # fill masked
    assert np.isnan(first[1, 0])  # zero masked (<= valid floor)
    second = out[ocean.VARIABLE].isel(time=1).values
    assert np.isnan(second[1, 1])  # > valid_max masked
    assert second[0, 0] == pytest.approx(0.8)
    sub = ocean.open_chlorophyll(paths, bbox=(-155.0, 48.0, -145.0, 57.0))
    assert sub.sizes["lon"] == 1


def test_open_chlorophyll_import_hint(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "xarray":
            raise ImportError("No module named xarray")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(ImportError, match=r"PyEarthData\[xarray\]"):
        ocean.open_chlorophyll(["whatever.nc"])


# -- region time series (P0-4) ---------------------------------------------

def test_region_timeseries_weighted_mean_and_coverage():
    ds = _synthetic_ds()
    frame = ocean.region_timeseries(ds, bbox=(-180.0, 40.0, 180.0, 65.0))
    assert list(frame.columns) == ["chlor_a_mean", "chlor_a_median",
                                   "chlor_a_std", "valid_fraction",
                                   "n_valid", "n_total"]
    assert frame.iloc[0]["chlor_a_mean"] == pytest.approx(0.5)
    assert frame.iloc[0]["valid_fraction"] == pytest.approx(1.0)
    # Second step: 15 valid pixels of 1.5, one NaN.
    assert frame.iloc[1]["chlor_a_mean"] == pytest.approx(1.5)
    assert frame.iloc[1]["valid_fraction"] == pytest.approx(15 / 16)
    assert frame.iloc[1]["n_valid"] == 15


def test_search_product_pins_its_collection(monkeypatch):
    calls = []
    monkeypatch.setattr(
        ocean.earthdata, "search_granules_all",
        lambda **kw: calls.append(kw) or {"hits": 0, "feed": {"entry": []}})
    ocean.search_product("sst", "2020-08-01", "2020-08-31")
    assert calls[0]["short_name"] == "MODISA_L3m_SST"
    ocean.search_product("MODISA_L3m_KD", "2020-08-01", "2020-08-31")
    assert calls[1]["short_name"] == "MODISA_L3m_KD"


def test_open_ocean_other_measures_and_series_columns(tmp_path):
    xr = pytest.importorskip("xarray")
    pytest.importorskip("netCDF4")
    lats = np.array([55.0, 50.0])
    lons = np.array([-150.0, -140.0])
    # SST can be near/below zero: no concentration floor may apply.
    ds = xr.Dataset(
        {"sst": (("lat", "lon"), np.array([[-1.0, 10.0], [12.0, 14.0]]))},
        coords={"lat": lats, "lon": lons})
    ds["sst"].attrs["valid_min"] = -2.0
    ds["sst"].attrs["valid_max"] = 45.0
    path = tmp_path / "AQUA_MODIS.20200801.L3m.DAY.SST.sst.4km.nc"
    ds.to_netcdf(path)
    out = ocean.open_ocean([path], product="sst")
    assert out["sst"].attrs["units"] == "degC"
    values = out["sst"].isel(time=0).values
    assert values[0, 0] == pytest.approx(-1.0)  # kept, not floored at 0
    frame = ocean.region_timeseries(out, variable="sst")
    assert "sst_mean" in frame.columns
    assert "chlor_a_mean" not in frame.columns
    # Kd file through the generic opener as well.
    ds2 = xr.Dataset(
        {"Kd_490": (("lat", "lon"), np.array([[0.05, 0.10], [0.15, 0.20]]))},
        coords={"lat": lats, "lon": lons})
    path2 = tmp_path / "AQUA_MODIS.20200801.L3m.DAY.KD.Kd_490.4km.nc"
    ds2.to_netcdf(path2)
    kd = ocean.open_ocean([path2], product="kd")
    assert float(kd["Kd_490"].isel(time=0).values[0, 0]) == pytest.approx(0.05)


def test_region_timeseries_all_nan_step():
    xr = pytest.importorskip("xarray")
    ds = xr.Dataset(
        {ocean.VARIABLE: (("time", "lat", "lon"),
                          np.full((1, 2, 2), np.nan))},
        coords={"time": pd.to_datetime(["2008-08-01"]),
                "lat": [50.0, 55.0], "lon": [-150.0, -140.0]})
    frame = ocean.region_timeseries(ds)
    assert np.isnan(frame.iloc[0]["chlor_a_mean"])
    assert frame.iloc[0]["valid_fraction"] == 0.0


# -- climatology / anomaly / metrics (P1) ----------------------------------

def _series_frame():
    """Bloom-like series: baseline 1.0, 2008 peak 2.5 (+150%)."""
    rows = []
    for year in list(range(2003, 2013)):
        for month, day in ((8, 1), (8, 9), (8, 17)):
            stamp = pd.Timestamp(year=year, month=month, day=day)
            value = 1.0 if year != 2008 else 1.2
            if year == 2008 and (month, day) == (8, 17):
                value = 2.5
            if year == 2008 and (month, day) == (8, 9):
                value = 1.8
            rows.append((stamp, value, 0.9, 16, 16))
    frame = pd.DataFrame(
        rows, columns=["time", "chlor_a_mean", "valid_fraction",
                       "n_valid", "n_total"])
    return frame.set_index("time").sort_index()


def test_climatology_anomaly_percent_and_validation():
    frame = _series_frame()
    out = ocean.climatology_anomaly(frame, event_year=2008, baseline_years=[y for y in range(2003, 2013) if y != 2008], period="month-day")
    peak = out.loc["2008-08-17"]
    assert peak["baseline_mean"] == pytest.approx(1.0)
    assert peak["event"] == pytest.approx(2.5)
    assert peak["anomaly"] == pytest.approx(1.5)
    assert peak["anomaly_pct"] == pytest.approx(150.0)  # fixture peak
    assert peak["valid_fraction"] == pytest.approx(0.9)
    aug1 = out.loc["2008-08-01"]
    assert aug1["anomaly"] == pytest.approx(0.2)
    with pytest.raises(ValueError, match="event_year"):
        ocean.climatology_anomaly(frame, event_year=2008,
                                  baseline_years=[2008, 2009],
                                  period="month-day")


def _control_frame():
    rows = []
    for year in list(range(2003, 2013)):
        for month, day in ((8, 1), (8, 9), (8, 17)):
            stamp = pd.Timestamp(year=year, month=month, day=day)
            rows.append((stamp, 1.0, 0.95, 16, 16))
    frame = pd.DataFrame(
        rows, columns=["time", "chlor_a_mean", "valid_fraction",
                       "n_valid", "n_total"])
    return frame.set_index("time").sort_index()


def test_difference_series_cancels_control():
    bloom = ocean.climatology_anomaly(_series_frame(), event_year=2008, period="month-day")
    ctrl = ocean.climatology_anomaly(_control_frame(), event_year=2008, period="month-day")
    diff = ocean.difference_series(bloom, ctrl)
    assert diff.loc["2008-08-17", "difference"] == pytest.approx(1.5)
    assert diff.loc["2008-08-17", "event"] == pytest.approx(1.5)
    assert diff.loc["2008-08-17", "control"] == pytest.approx(0.0)


def test_bloom_metrics_peak_onset_duration():
    bloom = ocean.climatology_anomaly(_series_frame(), event_year=2008, period="month-day")
    metrics = ocean.bloom_metrics(bloom, event_date="2008-08-07")
    assert metrics["peak_anomaly"] == pytest.approx(1.5)
    assert metrics["peak_anomaly_pct"] == pytest.approx(150.0)
    assert str(metrics["peak_date"].date()) == "2008-08-17"
    # Baseline std is 0 in this fixture (constant 1.0), so the
    # threshold equals the baseline mean and 08-09 (1.8) is onset.
    assert metrics["onset_lag_days"] == 2  # 9 Aug - 7 Aug
    assert metrics["duration_steps"] == 2  # 08-09 and 08-17
    assert metrics["peak_event"] == pytest.approx(2.5)


def test_bloom_extent_fraction():
    ds = _synthetic_ds()
    ext = ocean.bloom_extent(ds, threshold=1.0,
                             bbox=(-180.0, 40.0, 180.0, 65.0))
    assert ext.iloc[0]["extent_fraction"] == pytest.approx(0.0)
    assert ext.iloc[1]["extent_fraction"] == pytest.approx(15 / 15)
    assert ext.iloc[1]["n_above"] == 15


def test_download_urls_streams_chunks(monkeypatch, tmp_path):
    # P0-6: large granules stream to disk, never held whole in memory.
    class Resp:
        def iter_content(self, chunk_size=8192):
            yield b"chunk-one-"
            yield b"chunk-two"

    monkeypatch.setattr(earthdata, "get", lambda *a, **kw: Resp())
    out = earthdata.download_urls(["https://x/big.nc"], str(tmp_path),
                                  token="t")
    assert out[0].read_bytes() == b"chunk-one-chunk-two"


# -- download plan (P0-6) ----------------------------------------------------

def test_plan_download_counts_and_estimates(tmp_path, capsys):
    urls = ["https://x/A.nc", "https://x/B.nc", "https://x/C.nc"]
    (tmp_path / "A.nc").write_bytes(b"12345")  # 5 bytes already local
    plan = ocean.plan_download(urls, str(tmp_path))
    assert plan["count"] == 3
    assert plan["existing"] == 1
    assert plan["pending"] == 2
    plan2 = ocean.plan_download(urls, str(tmp_path), avg_mb_per_file=10.0)
    assert plan2["est_total_mb"] == pytest.approx(30.0)
    assert "download plan" in capsys.readouterr().out


# -- plotting helpers need the plot extra (P2-2) -----------------------------

def test_plot_helpers_lazy_import_hint(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.startswith("matplotlib"):
            raise ImportError("No module named matplotlib")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    frame = ocean.climatology_anomaly(_series_frame(), event_year=2008, period="month-day")
    with pytest.raises(ImportError, match=r"PyEarthData\[plot\]"):
        ocean.plot_anomaly_series(frame)


@pytest.mark.vcr
def test_ocean_search_chlorophyll_replay():
    """Cassette replay: pinned collection search needs no token."""
    res = ocean.search_chlorophyll("2008-08-01", "2008-08-02")
    assert res["hits"] >= 1
    urls = ocean.chlorophyll_urls(res)
    assert urls and all(u.endswith(".nc") for u in urls)
