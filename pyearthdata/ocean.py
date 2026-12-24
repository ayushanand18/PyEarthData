"""
Ocean colour module: MODIS-Aqua ocean products (OBPG L3 mapped)

Quantitative access to the MODIS-Aqua Level-3 mapped ocean
products — chlorophyll-a, diffuse attenuation, particulate carbon,
PAR, fluorescence, remote-sensing reflectance, inherent optical
properties and sea-surface temperature (see :data:`PRODUCTS`) — for
any region and period. Chlorophyll-a (:data:`VARIABLE`) is the
default measure, not the only one: pass ``product=`` (or an explicit
``variable=``) to work with any other measure. Discovery goes
through :mod:`pyearthdata.earthdata` (NASA CMR); NetCDF reading and
statistics use the ``xarray`` / ``dataframe`` extras. GIBS tiles
(:mod:`pyearthdata.gibs`) stay qualitative only — every number here
comes from the NetCDF values themselves.

CMR verification (live, no token needed): the Ocean Biology
Processing Group (OBPG) Level-3 mapped chlorophyll collections are
catalogued under ``short_name="MODISA_L3m_CHL"``. Verified live
against the CMR (``search_collections(short_name=...)`` returns
"Aqua MODIS Level-3 Global Mapped Chlorophyll (CHL) Data, version
2022.0", ``version_id="2022.0"``; granule titles end ``_2022.0``):
searching with that short name (optionally with a ``temporal``
range and ``bounding_box``) returns the R2022.0 reprocessing, with
granule titles embedding the compositing period, e.g.
``AQUA_MODIS.20200801.L3m.DAY.CHL.chlor_a.4km.nc`` (daily),
``...L3m.8D...`` (8-day) and ``...L3m.MO...`` (monthly) at both
4 km and 9 km, plus mission aggregates (``.CU.``/``.MC.``) whose
spans overlap any dated query. :func:`search_chlorophyll` pins that
short name so callers cannot silently pull a different sensor or
reprocessing, and :func:`chlorophyll_urls` keeps dated 4 km
``.nc`` links only. If the live CMR naming ever changes, update
``COLLECTION_SHORT_NAME`` here — the rest of the pipeline is pinned
to the constants below. Live GIBS check:
``MODIS_Aqua_L2_Chlorophyll_A`` is among the identifiers returned
by ``gibs.list_layers(search="Chlorophyll")``; callers should
re-discover layer names at run time rather than trusting this note.

Any ``(lon_min, lat_min, lon_max, lat_max)`` box is accepted,
including boxes crossing the antimeridian (see :func:`subset_bbox`),
and any date range, compositing period, event year and baseline
period can be analysed — nothing here is tied to one study area.
"""

import logging
import re
from collections import namedtuple
from pathlib import Path

from . import earthdata
from .utils import validate_bbox, validate_date_range

logger = logging.getLogger(__name__)

#: CMR ``short_name`` for the default (chlorophyll-a) collection.
#: Live-verified pattern: ``search_collections(short_name=...)`` and
#: ``search_granules(short_name=...)`` need no token.
COLLECTION_SHORT_NAME = "MODISA_L3m_CHL"

#: OBPG reprocessing version pinned by this module (R2022.0).
COLLECTION_VERSION = "2022.0"

#: Human-readable reprocessing label (OBPG ``R2022.0``).
COLLECTION_VERSION_LABEL = "R2022.0"

#: NetCDF variable carrying chlorophyll-a concentration.
VARIABLE = "chlor_a"

#: Physical units of :data:`VARIABLE` in the L3m files.
UNITS = "mg/m3"

#: Nominal spatial resolution of the 4 km SMI L3m product.
SPATIAL_RESOLUTION = "4km"

#: One OBPG Level-3 mapped measure: registry value of :data:`PRODUCTS`.
#: ``key`` is the short handle passed as ``product=``; ``short_name``
#: is the CMR collection; ``variable`` is the default NetCDF variable
#: (multi-variable collections such as RRS/IOP hold one granule per
#: variable — pass ``variable=`` to pick another); ``units`` is the
#: physical unit as stored in the files; ``version`` is the OBPG
#: reprocessing of that collection.
Product = namedtuple(
    "Product", ["key", "short_name", "variable", "units",
                "description", "version"])

_PRODUCTS_LIST = [
    Product("chl", "MODISA_L3m_CHL", "chlor_a", "mg/m3",
            "Chlorophyll-a concentration", "2022.0"),
    Product("kd", "MODISA_L3m_KD", "Kd_490", "m^-1",
            "Diffuse attenuation coefficient at 490 nm", "2022.0"),
    Product("poc", "MODISA_L3m_POC", "poc", "mg/m3",
            "Particulate organic carbon", "2022.0"),
    Product("pic", "MODISA_L3m_PIC", "pic", "mol/m3",
            "Particulate inorganic carbon", "2022.0"),
    Product("par", "MODISA_L3m_PAR", "par", "Einstein/m2/day",
            "Photosynthetically available radiation", "2022.0"),
    Product("flh", "MODISA_L3m_FLH", "nflh", "mW/cm2/um/sr",
            "Normalised fluorescence line height", "2022.0"),
    Product("rrs", "MODISA_L3m_RRS", "Rrs_443", "sr^-1",
            "Remote-sensing reflectance (per band Rrs_*)", "2022.0"),
    Product("iop", "MODISA_L3m_IOP", "a_443", "m^-1",
            "Inherent optical properties (a_*/adg_*/aph_*/bbp_*)",
            "2022.0"),
    Product("sst", "MODISA_L3m_SST", "sst", "degC",
            "11 um daytime sea-surface temperature", "R2019.0"),
    Product("nsst", "MODISA_L3m_NSST", "sst", "degC",
            "11 um nighttime sea-surface temperature", "R2019.0"),
    Product("sst4", "MODISA_L3m_SST4", "sst4", "degC",
            "4 um sea-surface temperature", "R2019.0"),
]

#: All MODIS-Aqua OBPG Level-3 mapped measures this module can use,
#: keyed by short handle. Live-verified against the CMR: every
#: ``short_name`` here returns a collection at the listed version.
#: Near-real-time (``*_NRT``) twins are deliberately excluded — use
#: the science-quality reprocessings above for analysis.
PRODUCTS = {p.key: p for p in _PRODUCTS_LIST}


def list_products():
    """
    List every ocean measure this module supports.

    :return: [dict] ``{key: Product}`` copy of :data:`PRODUCTS`;
        each :class:`Product` carries the CMR ``short_name``,
        default NetCDF ``variable``, ``units``, ``description``
        and reprocessing ``version``.

    Usage::

        for key, prod in ocean.list_products().items():
            print(key, prod.short_name, prod.variable)
    """
    return dict(PRODUCTS)


def product_info(product):
    """
    Resolve a measure handle to its :class:`Product` record.

    :param product: [string or Product] A :data:`PRODUCTS` key
        (``"chl"``, ``"kd"``, ``"sst"``, ...), a CMR ``short_name``
        (``"MODISA_L3m_KD"``), a default variable name
        (``"Kd_490"``), or a :class:`Product` (returned unchanged).
    :return: [Product] The registry record.
    :raises ValueError: For an unknown handle, listing valid keys.

    Usage::

        info = ocean.product_info("kd")
        print(info.short_name, info.variable, info.units)
    """
    if isinstance(product, Product):
        return product
    text = str(product).strip()
    if text in PRODUCTS:
        return PRODUCTS[text]
    lowered = text.lower()
    for prod in PRODUCTS.values():
        if text == prod.short_name or lowered == prod.variable.lower():
            return prod
    raise ValueError(
        f"Unknown ocean product {product!r}. Choose one of: "
        f"{', '.join(sorted(PRODUCTS))} (or a MODISA_L3m_* "
        "short_name / variable name).")

#: Compositing tokens recognised in OBPG granule titles/URLs.
#: Dotted on purpose: a bare "MO" substring-matches "MODIS" itself.
_TEMPORAL_TOKENS = {
    "daily": ("L3M.DAY.",),
    "day": ("L3M.DAY.",),
    "8day": ("L3M.8D.",),
    "8-day": ("L3M.8D.",),
    "8d": ("L3M.8D.",),
    "monthly": ("L3M.MO.",),
    "mo": ("L3M.MO.",),
}

#: Mission-aggregate compositing codes (cumulative / multi-year
#: climatology). A dated temporal search overlaps these granules
#: because their span covers the query window; downloading one would
#: pull a mission-long file instead of the dated composite, so
#: :func:`chlorophyll_urls` always excludes them.
_AGGREGATE_TOKENS = (".CU.", ".MC.")


def _require_xarray():
    try:
        import xarray as xr  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "ocean NetCDF helpers need xarray. Install it with "
            "pip install PyEarthData[xarray]") from exc
    import xarray as xr
    return xr


def _require_pandas():
    try:
        import pandas as pd  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "ocean time-series helpers need pandas. Install it with "
            "pip install PyEarthData[dataframe]") from exc
    import pandas as pd
    return pd


def _require_matplotlib():
    try:
        import matplotlib  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "ocean plotting helpers need matplotlib. Install it with "
            "pip install PyEarthData[plot]") from exc
    import matplotlib
    return matplotlib


# -- Discovery ----------------------------------------------------------

def search_product(product, start, end, bbox=None, page_size=100,
                   max_pages=None, **kwargs):
    """
    Search granules of one ocean measure across all CMR pages.

    Pins the collection for ``product`` (see :data:`PRODUCTS`) and
    delegates pagination to
    :func:`pyearthdata.earthdata.search_granules_all`, so a
    multi-year pull (hundreds of granules) is collected in one call
    instead of a single 20-result page. Searching needs no token.

    :param product: Measure handle, as in :func:`product_info`
        (``"chl"``, ``"kd"``, ``"sst"``, ...).
    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param bbox: [tuple or None] ``(lon_min, lat_min, lon_max,
        lat_max)`` spatial filter. Antimeridian-crossing boxes
        (``lon_min > lon_max``) cannot be expressed as a CMR
        ``bounding_box``; pass ``None`` here and subset locally with
        :func:`subset_bbox` instead.
    :param page_size: [integer] Granules per CMR page.
    :param max_pages: [integer or None] Safety cap on pages.
    :return: [dict] Merged CMR JSON (``hits`` + ``feed.entry``).

    Usage::

        res = ocean.search_product("kd", "2020-08-01", "2020-08-31")
        urls = ocean.product_urls(res, product="kd")
    """
    info = product_info(product)
    validate_date_range(start, end)
    if bbox is not None:
        try:
            validate_bbox(bbox)
        except ValueError as exc:
            raise ValueError(
                f"{exc}. For an antimeridian-crossing box pass "
                "bbox=None to search_product() and subset the "
                "downloaded files with ocean.subset_bbox(), which "
                "is wrap-aware.") from exc
    return earthdata.search_granules_all(
        short_name=info.short_name,
        start=start, end=end, bbox=bbox,
        page_size=page_size, max_pages=max_pages, **kwargs)


def search_chlorophyll(start, end, bbox=None, page_size=100,
                       max_pages=None, **kwargs):
    """
    Search MODIS-Aqua L3m chlorophyll granules across all CMR pages.

    Chlorophyll-a convenience wrapper over :func:`search_product`
    pinned to :data:`COLLECTION_SHORT_NAME` (``MODISA_L3m_CHL``).

    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param bbox: [tuple or None] Spatial filter, as in
        :func:`search_product`.
    :param page_size: [integer] Granules per CMR page.
    :param max_pages: [integer or None] Safety cap on pages.
    :return: [dict] Merged CMR JSON (``hits`` + ``feed.entry``).

    Usage::

        res = ocean.search_chlorophyll("2020-08-01", "2020-08-31")
        urls = ocean.chlorophyll_urls(res)
    """
    return search_product("chl", start, end, bbox=bbox,
                          page_size=page_size, max_pages=max_pages,
                          **kwargs)


def product_urls(search_result, product="chl",
                 temporal_resolution=None, resolution="4km",
                 variable=None):
    """
    Extract ``.nc`` data URLs for one measure from a granule search.

    :func:`pyearthdata.earthdata.granule_urls` returns every data
    link (including browse/metadata); this helper keeps NetCDF
    granules for one variable only and can restrict to one
    compositing period so a daily pull never silently mixes 8-day
    files. Mission aggregates (``.CU.`` cumulative, ``.MC.``
    multi-year climatology) are always excluded — a dated search
    overlaps them, but they are mission-long files, not dated
    composites. Live CMR returns both 4 km and 9 km mappings per
    period, so ``resolution`` defaults to 4 km. Multi-variable
    collections (RRS, IOP, FLH) hold one granule per variable; the
    ``variable`` filter (default: the product's default variable)
    keeps only that measure's files.

    :param search_result: [dict] Result of :func:`search_product`
        or :func:`pyearthdata.earthdata.search_granules_all`.
    :param product: Measure handle, as in :func:`product_info`.
    :param temporal_resolution: [string or None] ``"daily"``,
        ``"8day"`` or ``"monthly"`` (aliases accepted, e.g.
        ``"8-day"``). ``None`` keeps every dated ``.nc`` granule.
    :param resolution: [string or None] Spatial mapping to keep,
        ``"4km"`` (default) or ``"9km"``; ``None`` keeps both.
    :param variable: [string or None] NetCDF variable whose
        granules to keep (matched as ``.<variable>.`` in the file
        name). ``None`` uses the product's default variable; pass
        ``""`` to keep every variable in the collection.
    :return: [list] De-duplicated ``.nc`` URLs in search order.

    Usage::

        urls = ocean.product_urls(res, product="kd",
                                  temporal_resolution="8day")
    """
    info = product_info(product)
    var = info.variable if variable is None else variable
    urls = earthdata.granule_urls(search_result)
    nc_urls = [u for u in urls if u.split("?")[0].lower().endswith(".nc")]
    nc_urls = [u for u in nc_urls
               if not any(tok in u.upper() for tok in _AGGREGATE_TOKENS)]
    if resolution is not None:
        token = f".{str(resolution).strip().upper()}."
        nc_urls = [u for u in nc_urls if token in u.upper()]
    if var:
        vtoken = f".{var}."
        nc_urls = [u for u in nc_urls if vtoken in u]
    if temporal_resolution is None:
        return nc_urls
    key = str(temporal_resolution).strip().lower()
    tokens = _TEMPORAL_TOKENS.get(key)
    if tokens is None:
        raise ValueError(
            "temporal_resolution must be 'daily', '8day' or "
            f"'monthly', got {temporal_resolution!r}")
    upper_tokens = [t.upper() for t in tokens]
    kept = []
    for url in nc_urls:
        hay = url.upper()
        if any(tok in hay for tok in upper_tokens):
            kept.append(url)
    return kept


def chlorophyll_urls(search_result, temporal_resolution=None,
                     resolution="4km"):
    """
    Extract ``.nc`` data URLs from a chlorophyll granule search.

    Chlorophyll-a convenience wrapper over :func:`product_urls`.

    :param search_result: [dict] Result of :func:`search_chlorophyll`.
    :param temporal_resolution: As in :func:`product_urls`.
    :param resolution: As in :func:`product_urls`.
    :return: [list] De-duplicated ``.nc`` URLs in search order.

    Usage::

        urls = ocean.chlorophyll_urls(res, temporal_resolution="8day")
    """
    return product_urls(search_result, product="chl",
                        temporal_resolution=temporal_resolution,
                        resolution=resolution)


def search_product_urls(product, start, end, bbox=None,
                        temporal_resolution=None, resolution="4km",
                        variable=None, **kwargs):
    """
    Search granules of one measure and return their ``.nc`` URLs.

    Convenience composition of :func:`search_product` and
    :func:`product_urls` — the one-liner to call before
    :func:`plan_download` / downloading.

    :param product: Measure handle, as in :func:`product_info`.
    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param bbox: [tuple or None] Spatial filter, as in
        :func:`search_product`.
    :param temporal_resolution: As in :func:`product_urls`.
    :param resolution: As in :func:`product_urls`.
    :param variable: As in :func:`product_urls`.
    :return: [list] De-duplicated ``.nc`` download URLs.

    Usage::

        urls = ocean.search_product_urls(
            "kd", "2020-08-01", "2020-10-31",
            temporal_resolution="daily")
    """
    result = search_product(product, start, end, bbox=bbox, **kwargs)
    return product_urls(result, product=product,
                        temporal_resolution=temporal_resolution,
                        resolution=resolution, variable=variable)


def search_chlorophyll_urls(start, end, bbox=None,
                            temporal_resolution=None, resolution="4km",
                            **kwargs):
    """
    Search chlorophyll granules and return their ``.nc`` URLs.

    Chlorophyll-a convenience wrapper over :func:`search_product_urls`.

    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param bbox: [tuple or None] Spatial filter, as in
        :func:`search_chlorophyll`.
    :param temporal_resolution: As in :func:`product_urls`.
    :param resolution: As in :func:`product_urls`.
    :return: [list] De-duplicated ``.nc`` download URLs.

    Usage::

        urls = ocean.search_chlorophyll_urls(
            "2020-08-01", "2020-10-31", temporal_resolution="daily")
    """
    return search_product_urls(
        "chl", start, end, bbox=bbox,
        temporal_resolution=temporal_resolution,
        resolution=resolution, **kwargs)


def plan_download(urls, dest_dir=".", avg_mb_per_file=None):
    """
    Summarise a pending granule download before any bytes move.

    Logs (and returns) the file count and, when a per-file size
    estimate is supplied or derivable from files already on disk,
    the approximate total volume. Call this before
    :func:`pyearthdata.earthdata.download_urls` so a
    100s-of-files pull is never a surprise. Prefer 8-day or monthly
    granules for multi-year work: at 4 km a global daily L3m file
    is tens of MB, so many years of dailies is intractable while
    8-day composites are ~1/8 the count.

    :param urls: [list] Download URLs, e.g. from
        :func:`chlorophyll_urls`.
    :param dest_dir: [string or path-like] Intended download dir;
        files already present are measured for a size estimate.
    :param avg_mb_per_file: [float or None] Assumed mean file size
        in MB when no local sample exists. OBPG 4 km L3m ``.nc``
        files are typically ~5-30 MB depending on period/compression.
    :return: [dict] ``count``, ``existing``, ``pending``,
        ``est_total_mb`` (``None`` if unknowable), ``dest_dir``.

    Usage::

        plan = ocean.plan_download(urls, "data/")
        print(plan["count"], "granules to fetch")
    """
    from urllib.parse import urlparse
    urls = list(urls)
    dest = Path(dest_dir)
    existing_sizes = []
    pending = 0
    for url in urls:
        name = Path(urlparse(url).path).name
        target = dest / name if name else None
        if target is not None and target.exists() \
                and target.stat().st_size > 0:
            existing_sizes.append(target.stat().st_size)
        else:
            pending += 1
    if avg_mb_per_file is not None:
        est_total_mb = float(avg_mb_per_file) * len(urls)
    elif existing_sizes:
        avg_bytes = sum(existing_sizes) / len(existing_sizes)
        est_total_mb = avg_bytes * len(urls) / 1e6
    else:
        est_total_mb = None
    plan = {
        "count": len(urls),
        "existing": len(existing_sizes),
        "pending": pending,
        "est_total_mb": est_total_mb,
        "dest_dir": str(dest),
    }
    if est_total_mb is not None:
        logger.info(
            "Download plan: %d granules (%d new) to %s, "
            "est. %.1f MB total", plan["count"], pending, dest,
            est_total_mb)
        print(f"[ocean] download plan: {plan['count']} granules "
              f"({pending} new) -> {dest}, est. {est_total_mb:.1f} MB")
    else:
        logger.info("Download plan: %d granules (%d new) to %s",
                    plan["count"], pending, dest)
        print(f"[ocean] download plan: {plan['count']} granules "
              f"({pending} new) -> {dest} (size unknown; pass "
              "avg_mb_per_file= to estimate)")
    return plan


# Backwards-friendly short alias.
summarize_download = plan_download


# -- NetCDF reading -----------------------------------------------------

# Filename date patterns in OBPG L3m titles, newest first:
#   AQUA_MODIS.20200807.L3m...  /  A2020214.L3m... (year+DOY)
_FILENAME_DATE_RES = [
    re.compile(r"(20\d{2})(\d{2})(\d{2})"),          # YYYYMMDD
    re.compile(r"[A-Z](20\d{2})(\d{3})(?!\d)"),      # A + YYYYDOY
    re.compile(r"(20\d{2})-(\d{2})-(\d{2})"),        # YYYY-MM-DD
]


def _parse_time_from_name(name):
    """Best-effort granule date from an OBPG filename, or None."""
    import datetime as _dt
    text = str(name)
    for pattern in _FILENAME_DATE_RES:
        m = pattern.search(text)
        if not m:
            continue
        try:
            if len(m.groups()) == 3 and len(m.group(3)) == 2 \
                    and "-" in text[m.start():m.end()]:
                return _dt.datetime(int(m.group(1)), int(m.group(2)),
                                    int(m.group(3)))
            if len(m.groups()) == 3:
                # Could be YYYYMMDD (3 groups from first pattern) or
                # YYYYDOY handled below by group sizes.
                g = m.groups()
                if len(g[1]) == 3:  # YYYYDOY
                    base = _dt.datetime(int(g[0]), 1, 1)
                    return base + _dt.timedelta(days=int(g[1]) - 1)
                return _dt.datetime(int(g[0]), int(g[1]), int(g[2]))
            if len(m.groups()) == 2:  # YYYYDOY
                base = _dt.datetime(int(m.group(1)), 1, 1)
                return base + _dt.timedelta(days=int(m.group(2)) - 1)
        except (ValueError, OverflowError):
            continue
    return None


def _dataset_time(ds, path=None):
    """Resolve a single timestamp for one L3m file's dataset."""
    import numpy as np
    # 1) An explicit time coordinate/dimension wins.
    for coord in ("time", "Time"):
        if coord in ds.coords:
            try:
                values = np.atleast_1d(ds[coord].values)
                if values.size:
                    import pandas as pd
                    return pd.to_datetime(values[0])
            except Exception:
                pass
    # 2) Global attributes written by OBPG.
    for attr in ("time_coverage_start", "time_coverage_mid",
                 "start_date", "StartDate"):
        raw = ds.attrs.get(attr)
        if raw:
            try:
                import pandas as pd
                return pd.to_datetime(str(raw))
            except Exception:
                pass
    # 3) Filename.
    if path is not None:
        parsed = _parse_time_from_name(Path(path).name)
        if parsed is not None:
            import pandas as pd
            return pd.to_datetime(parsed)
    return None


def _clean_variable(da, variable=None):
    """Mask fill/invalid values of any measure to NaN.

    The file's ``valid_min``/``valid_max`` attributes win when
    present. Without them, only the physical floor for
    concentration-like retrievals (``chlor_a`` and friends, which
    never yield zero/negative values) is applied; measures that can
    legitimately go negative (e.g. SST) are left alone.
    """
    import numpy as np
    name = variable or getattr(da, "name", None) or ""
    fill = da.attrs.get("_FillValue", None)
    if fill is not None:
        try:
            da = da.where(da != fill)
        except Exception:
            pass
    vmin = da.attrs.get("valid_min", None)
    vmax = da.attrs.get("valid_max", None)
    if vmin is None and vmax is None:
        if name in ("chlor_a", "poc", "pic", "Kd_490", "par"):
            da = da.where(da > 0)
        return da
    try:
        lo = float(vmin) if vmin is not None else -np.inf
    except (TypeError, ValueError):
        lo = -np.inf
    try:
        hi = float(vmax) if vmax is not None else np.inf
    except (TypeError, ValueError):
        hi = np.inf
    da = da.where((da >= lo) & (da <= hi))
    if name == "chlor_a":
        da = da.where(da > 0)
    return da


# Backwards-compatible private alias.
_clean_chlor_a = _clean_variable


def _normalise_lon(ds):
    """Return dataset with longitude in [-180, 180) when it is 0-360."""
    import numpy as np
    lon_name = "lon" if "lon" in ds.coords else (
        "longitude" if "longitude" in ds.coords else None)
    if lon_name is None:
        return ds, None
    lon = ds[lon_name].values
    if lon.size and float(np.nanmax(lon)) > 180.0:
        ds = ds.assign_coords(
            {lon_name: ((lon + 180.0) % 360.0) - 180.0})
        ds = ds.sortby(lon_name)
    return ds, lon_name


def bbox_crosses_antimeridian(bbox):
    """
    Return True when a bbox wraps the antimeridian.

    A crossing box has ``lon_min > lon_max`` (e.g.
    ``(170, 50, -170, 60)`` spans 170E through 180 to 170W).
    :func:`pyearthdata.utils.validate_bbox` rejects such boxes, so
    CMR searches cannot use them — but local subsetting can, via
    :func:`subset_bbox`. Plain ``lon_min == lon_max`` is not crossing.

    :param bbox: [tuple] ``(lon_min, lat_min, lon_max, lat_max)``.
    :return: [bool] True for a wrap-crossing box.

    Usage::

        ocean.bbox_crosses_antimeridian((170, 50, -170, 60))  # True
    """
    try:
        lon_min, _lat_min, lon_max, _lat_max = [float(v) for v in bbox]
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "bbox must be (lon_min, lat_min, lon_max, lat_max), "
            f"got {bbox!r}") from exc
    return lon_min > lon_max


def subset_bbox(ds, bbox, variable=VARIABLE):
    """
    Subset a dataset to a bbox, aware of the antimeridian.

    This is the wrap-aware counterpart to plain ``.sel()`` slicing:
    a crossing box (``lon_min > lon_max``, e.g. ``(170, 50, -170,
    60)``) is split into ``[lon_min, 180]`` and ``[-180, lon_max]``
    slices concatenated along longitude. Non-crossing boxes defer to
    :func:`pyearthdata.utils.validate_bbox`, so inverted latitudes
    still fail. ``utils.validate_bbox`` itself is deliberately not
    changed — its strict semantics guard every other module.

    Longitudes stored as 0-360 are first normalised to [-180, 180).
    Latitude slices handle both ascending and descending ``lat``
    coordinates (OBPG L3m stores north-to-south).

    :param ds: ``xarray.Dataset`` with ``lat``/``lon`` coordinates.
    :param bbox: [tuple] ``(lon_min, lat_min, lon_max, lat_max)``;
        ``lon_min > lon_max`` means the box crosses 180/-180.
    :param variable: [string] Variable kept in the result (other
        data variables are dropped for memory). Pass ``None`` to
        keep the whole dataset.
    :return: ``xarray.Dataset`` subset (possibly empty in lon/lat).

    Usage::

        sub = ocean.subset_bbox(ds, (170.0, 50.0, -170.0, 60.0))
    """
    xr = _require_xarray()
    try:
        lon_min, lat_min, lon_max, lat_max = [float(v) for v in bbox]
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "bbox must be (lon_min, lat_min, lon_max, lat_max), "
            f"got {bbox!r}") from exc
    if not (-90.0 <= lat_min <= 90.0 and -90.0 <= lat_max <= 90.0):
        raise ValueError(f"latitude out of range in bbox {bbox!r}")
    if lat_min > lat_max:
        raise ValueError(f"Inverted bounding box: {bbox!r}")
    for lon in (lon_min, lon_max):
        if not -180.0 <= lon <= 180.0:
            raise ValueError(f"longitude {lon} out of range [-180, 180]")
    crossing = lon_min > lon_max
    if not crossing:
        validate_bbox(bbox)
    work, lon_name = _normalise_lon(ds)
    lat_name = "lat" if "lat" in work.coords else (
        "latitude" if "latitude" in work.coords else None)
    if lat_name is None or lon_name is None:
        raise ValueError("dataset needs lat/lon coordinates")
    # Latitude: honour stored order.
    lat_vals = work[lat_name].values
    lat_slice = slice(lat_max, lat_min) if lat_vals[0] > lat_vals[-1] \
        else slice(lat_min, lat_max)
    work = work.sel({lat_name: lat_slice})
    if crossing:
        left = work.sel({lon_name: slice(lon_min, 180.0)})
        right = work.sel({lon_name: slice(-180.0, lon_max)})
        work = xr.concat([left, right], dim=lon_name)
    else:
        work = work.sel({lon_name: slice(lon_min, lon_max)})
    if variable is not None:
        if variable not in work:
            raise ValueError(
                f"variable {variable!r} not in dataset "
                f"(have {sorted(work.data_vars)})")
        work = work[[variable]]
    return work


def open_ocean(paths, product="chl", variable=None, bbox=None):
    """
    Open downloaded L3m ``.nc`` files of one measure, time-stacked.

    Mirrors :func:`pyearthdata.era5.open_dataset` error style: xarray
    is lazy-imported with the ``PyEarthData[xarray]`` install hint.
    Each file contributes one time step (resolved from its ``time``
    coordinate, OBPG global attributes, or filename — see
    :func:`_dataset_time`); files are sorted by that time and
    concatenated. Fill/invalid values of the measure are masked to
    NaN (file ``valid_min``/``valid_max`` honoured), and the result
    is optionally subset to ``bbox`` (wrap-aware, see
    :func:`subset_bbox`). Requires the ``xarray`` extra.

    :param paths: [list] Downloaded ``.nc`` paths (a single path is
        also accepted).
    :param product: Measure handle, as in :func:`product_info`;
        supplies the default variable and units.
    :param variable: [string or None] Variable to keep. ``None``
        uses the product's default variable (e.g. ``Rrs_443`` for
        ``product="rrs"``); pass another name (``"Rrs_488"``) for
        multi-variable collections.
    :param bbox: [tuple or None] Optional subset box; may cross the
        antimeridian.
    :return: ``xarray.Dataset`` with dimensions ``(time, lat, lon)``
        and the single variable, sorted by time.

    Usage::

        ds = ocean.open_ocean(sorted(Path("data").glob("*.nc")),
                              product="kd", bbox=(-150, 50, -130, 60))
    """
    info = product_info(product)
    var = variable if variable is not None else info.variable
    xr = _require_xarray()
    if isinstance(paths, (str, Path)):
        paths = [paths]
    files = [Path(p) for p in paths]
    if not files:
        raise ValueError("paths must contain at least one .nc file")
    pieces = []
    for path in files:
        if not path.exists():
            raise FileNotFoundError(f"No such file: {path}")
        ds = xr.open_dataset(path)
        try:
            if var not in ds:
                raise ValueError(
                    f"variable {var!r} not in {path.name} "
                    f"(have {sorted(ds.data_vars)})")
            da = _clean_variable(ds[var], variable=var)
            stamp = _dataset_time(ds, path)
            if stamp is None:
                raise ValueError(
                    f"cannot determine a date for {path.name}: no "
                    "time coordinate, OBPG time attributes, or "
                    "parseable filename date")
            piece = da.to_dataset(name=var)
            piece = piece.assign_coords(time=stamp)
            if "time" not in piece.dims:
                piece = piece.expand_dims("time")
            pieces.append(piece.load())
        finally:
            ds.close()
    combined = xr.concat(pieces, dim="time").sortby("time")
    if combined.sizes.get("time", 0) > 1:
        import numpy as np
        times = combined["time"].values
        if len(np.unique(times)) != len(times):
            combined = combined.groupby("time").mean(skipna=True)
    combined[var].attrs.setdefault("units", info.units)
    if var == info.variable:
        combined[var].attrs["units"] = info.units
    combined[var].attrs.setdefault("long_name", info.description)
    if bbox is not None:
        combined = subset_bbox(combined, bbox, variable=var)
    return combined


def open_chlorophyll(paths, bbox=None, variable=VARIABLE):
    """
    Open downloaded chlorophyll ``.nc`` files, time-stacked.

    Chlorophyll-a convenience wrapper over :func:`open_ocean`.

    :param paths: [list] Downloaded ``.nc`` paths.
    :param bbox: [tuple or None] Optional wrap-aware subset box.
    :param variable: [string] Variable to keep (default
        :data:`VARIABLE`).
    :return: ``xarray.Dataset`` with dimensions ``(time, lat, lon)``.

    Usage::

        ds = ocean.open_chlorophyll(sorted(Path("data").glob("*.nc")))
    """
    return open_ocean(paths, product="chl", variable=variable, bbox=bbox)


# -- Region time series ---------------------------------------------------

def region_timeseries(ds, bbox=None, variable=VARIABLE):
    """
    Cosine-latitude weighted spatial statistics per time step.

    For every time slice this computes the weighted mean (weights
    ``cos(latitude)``, so high-latitude pixels do not dominate), the
    plain median, and — critically — the valid-pixel fraction, so
    cloud/land gaps stay visible instead of silently biasing the
    mean. Fill/invalid values must already be NaN (see
    :func:`open_chlorophyll`); NaNs are excluded from every statistic
    and counted against coverage. Requires the ``dataframe`` extra
    (pandas) and, for the dataset itself, ``xarray``.

    :param ds: ``xarray.Dataset`` from :func:`open_ocean` (or any
        dataset with ``(time, lat, lon)`` and the variable).
    :param bbox: [tuple or None] Optional wrap-aware subset applied
        first (see :func:`subset_bbox`).
    :param variable: [string] Variable to summarise.
    :return: ``pandas.DataFrame`` indexed by ``time`` with columns
        ``<variable>_mean`` (cosine-weighted), ``<variable>_median``,
        ``<variable>_std`` (cosine-weighted), ``valid_fraction``
        (0-1), ``n_valid`` and ``n_total``. For the default
        variable these are ``chlor_a_mean`` etc.

    Usage::

        frame = ocean.region_timeseries(ds, bbox=(-150, 50, -130, 60))
        print(frame[["chlor_a_mean", "valid_fraction"]].head())
    """
    pd = _require_pandas()
    _require_xarray()
    import numpy as np
    work = subset_bbox(ds, bbox, variable=variable) \
        if bbox is not None else ds
    if variable not in work:
        raise ValueError(f"variable {variable!r} not in dataset")
    da = work[variable]
    lat_name = "lat" if "lat" in da.coords else "latitude"
    if "time" not in da.dims:
        da = da.expand_dims("time")
    weights_1d = np.cos(np.deg2rad(
        np.asarray(da[lat_name].values, dtype=float)))
    rows = []
    times = pd.to_datetime(da["time"].values)
    for i, stamp in enumerate(times):
        field = da.isel(time=i)
        values = np.asarray(field.values, dtype=float)
        if lat_name in field.dims:
            axis = list(field.dims).index(lat_name)
            shape = [1] * values.ndim
            shape[axis] = weights_1d.size
            w = np.broadcast_to(weights_1d.reshape(shape), values.shape)
        else:  # pragma: no cover - single-latitude degenerate field
            w = np.ones_like(values)
        valid = np.isfinite(values)
        n_total = int(values.size)
        n_valid = int(valid.sum())
        frac = float(n_valid / n_total) if n_total else float("nan")
        if n_valid == 0:
            rows.append((stamp, np.nan, np.nan, np.nan, frac, 0, n_total))
            continue
        wv = np.where(valid, w, 0.0)
        wsum = float(wv.sum())
        mean = float((np.where(valid, values, 0.0) * wv).sum() / wsum) \
            if wsum > 0 else float("nan")
        var = float((wv * (np.where(valid, values, mean) - mean) ** 2
                      ).sum() / wsum) if wsum > 0 else float("nan")
        rows.append((stamp, mean, float(np.nanmedian(values)), 
                     float(np.sqrt(max(var, 0.0))), frac, n_valid, n_total))
    frame = pd.DataFrame(
        rows, columns=["time", f"{variable}_mean", f"{variable}_median",
                       f"{variable}_std", "valid_fraction", "n_valid",
                       "n_total"])
    frame = frame.set_index("time").sort_index()
    frame.index.name = "time"
    return frame


# -- Climatology, anomaly and event metrics -----------------------------

def _period_key(index, period):
    """Group key (int/str) per timestamp for climatology binning."""
    import pandas as pd
    idx = pd.DatetimeIndex(index)
    if callable(period):
        return [period(ts) for ts in idx]
    key = str(period).lower()
    if key in ("doy", "dayofyear"):
        return list(idx.dayofyear)
    if key in ("month",):
        return list(idx.month)
    if key in ("8day", "8-day", "8d"):
        return [int((d - 1) // 8) for d in idx.dayofyear]
    if key in ("month-day", "mmdd", "day"):
        return [ts.strftime("%m-%d") for ts in idx]
    raise ValueError(
        "period must be 'doy', 'month', '8day', 'month-day' or a "
        f"callable, got {period!r}")


def climatology_anomaly(series, event_year=None, baseline_years=None,
                        period="doy", value_col=None):
    """
    Baseline climatology and event-year anomaly for one region.

    Groups a region time series (see :func:`region_timeseries`) into
    calendar periods, builds the baseline mean/std from
    ``baseline_years``, then aligns the ``event_year`` observations
    to that climatology. Anomalies are reported in the measure's
    own units and percent, and the event valid-pixel fraction
    travels alongside so cloudy periods cannot masquerade as
    signal. Requires pandas.

    :param series: ``pandas.DataFrame`` indexed by time with
        ``value_col`` and ``valid_fraction`` columns.
    :param event_year: [integer or None] Year treated as the event.
        ``None`` (default) uses the latest year in ``series``.
    :param baseline_years: [iterable or None] Baseline years.
        ``None`` (default) uses every year except ``event_year``.
    :param period: Binning for the climatology: ``"doy"`` (default),
        ``"month"``, ``"8day"``, ``"month-day"`` or a callable
        ``Timestamp -> hashable``. Use ``"8day"`` for 8-day composites
        and ``"doy"``/``"month-day"`` for daily series.
    :param value_col: [string or None] Measure column to analyse
        (e.g. ``"chlor_a_mean"``). ``None`` uses the frame's first
        ``<variable>_mean`` column.
    :return: ``pandas.DataFrame`` indexed by event time with columns
        ``period``, ``event`` (event mean), ``baseline_mean``,
        ``baseline_std``, ``baseline_n`` (baseline obs per period),
        ``anomaly`` (event - baseline, measure units), ``anomaly_pct``
        (percent vs baseline) and ``valid_fraction``.

    Usage::

        anom = ocean.climatology_anomaly(region_frame, event_year=2020)
        print(anom["anomaly_pct"].max())
    """
    pd = _require_pandas()
    if value_col is None:
        candidates = [c for c in series.columns
                      if str(c).endswith("_mean")]
        if not candidates:
            raise ValueError(
                "series has no '<variable>_mean' column; pass "
                "value_col= explicitly")
        value_col = candidates[0]
    if value_col not in series.columns:
        raise ValueError(f"series has no column {value_col!r}")
    _index = pd.to_datetime(series.index)
    if event_year is None:
        event_year = int(_index.year.max())
    if baseline_years is None:
        baseline_years = sorted(set(_index.year) - {int(event_year)})
    baseline_years = [int(y) for y in baseline_years]
    if int(event_year) in baseline_years:
        raise ValueError(
            f"event_year {event_year} must not be in baseline_years")
    work = series.copy()
    work.index = pd.to_datetime(work.index)
    work = work.sort_index()
    work["_period"] = _period_key(work.index, period)
    work["_year"] = work.index.year
    base = work[work["_year"].isin(baseline_years)]
    event = work[work["_year"] == int(event_year)]
    if event.empty:
        raise ValueError(f"series contains no {event_year} data")
    if base.empty:
        raise ValueError(
            f"series contains no baseline years {baseline_years}")
    grouped = base.groupby("_period")[value_col]
    stats = pd.DataFrame({
        "baseline_mean": grouped.mean(),
        "baseline_std": grouped.std(ddof=1),
        "baseline_n": grouped.count(),
    })
    out = event.join(stats, on="_period")
    out["event"] = out[value_col]
    out["anomaly"] = out["event"] - out["baseline_mean"]
    # Percent is undefined/unstable at a zero baseline; keep NaN
    # there rather than emitting inf into reports.
    denom = out["baseline_mean"].where(out["baseline_mean"] != 0)
    out["anomaly_pct"] = out["anomaly"] / denom * 100.0
    keep = ["_period", "event", "baseline_mean", "baseline_std",
            "baseline_n", "anomaly", "anomaly_pct"]
    if "valid_fraction" in out.columns:
        keep.append("valid_fraction")
    out = out[keep].rename(columns={"_period": "period"})
    out.index.name = "time"
    return out


def difference_series(event_anomaly, control_anomaly,
                      value_col="anomaly"):
    """
    Event-minus-control anomaly difference.

    Aligns two :func:`climatology_anomaly` frames on time (inner
    join, so mismatched compositing never fabricates pairs) and
    returns the differenced series. A localised event signal should
    appear here while region-wide seasonality cancels.

    :param event_anomaly: Anomaly frame for the event region.
    :param control_anomaly: Anomaly frame for the control region.
    :param value_col: [string] Column to difference (``"anomaly"``,
        ``"anomaly_pct"`` or ``"event"``).
    :return: ``pandas.DataFrame`` indexed by time with ``event``,
        ``control`` and ``difference`` (event - control) columns,
        plus both ``valid_fraction`` columns when present.

    Usage::

        diff = ocean.difference_series(event_anom, control_anom)
    """
    pd = _require_pandas()
    for name, frame in (("event", event_anomaly),
                        ("control", control_anomaly)):
        if value_col not in frame.columns:
            raise ValueError(f"{name} frame has no column {value_col!r}")
    cols_b = {value_col: "event"}
    cols_c = {value_col: "control"}
    if "valid_fraction" in event_anomaly.columns:
        cols_b["valid_fraction"] = "valid_fraction_event"
    if "valid_fraction" in control_anomaly.columns:
        cols_c["valid_fraction"] = "valid_fraction_control"
    # Subset before renaming: the anomaly frame already carries an
    # "event" column, so renaming first would duplicate the label.
    left = event_anomaly[list(cols_b)].rename(columns=cols_b)
    right = control_anomaly[list(cols_c)].rename(columns=cols_c)
    merged = left.join(right, how="inner")
    merged["difference"] = merged["event"] - merged["control"]
    merged.index.name = "time"
    return merged


def bloom_metrics(anomaly, event_date=None,
                  threshold_std=1.0, value_col="anomaly"):
    """
    Peak, onset and duration of an event from its anomaly frame.

    The peak anomaly (and its percent form/date), the onset lag
    after ``event_date`` (first post-event exceedance of
    ``baseline_mean + threshold_std * baseline_std``, i.e. baseline
    +1 sigma by default), and the duration above that threshold
    (total steps, longest consecutive run, first/last exceedance).
    Steps are the series' own cadence (days for daily, ~8 days for
    8-day composites); ``duration_days`` approximates elapsed time
    from the first to last exceedance inclusive of one step. When
    ``event_date`` is None, onset is the first exceedance in the
    series and ``onset_lag_days`` is None.

    :param anomaly: ``pandas.DataFrame`` from
        :func:`climatology_anomaly` (needs ``anomaly``,
        ``anomaly_pct``, ``baseline_mean``, ``baseline_std``).
    :param event_date: [date or None] Event date (YYYY-MM-DD);
        onset is measured from here. ``None`` measures onset from
        the start of the series.
    :param threshold_std: [float] Exceedance threshold in baseline
        standard deviations above the baseline mean.
    :param value_col: [string] Column tested for the peak (the
        threshold always uses ``anomaly`` vs baseline spread).
    :return: [dict] ``peak_anomaly``, ``peak_anomaly_pct``,
        ``peak_date``, ``peak_event`` (mg/m3), ``onset_date``,
        ``onset_lag_days``, ``duration_steps``,
        ``duration_longest_steps``, ``duration_days``,
        ``first_above``, ``last_above``, ``threshold_std``,
        ``n_event_steps``. Dates are ``pandas.Timestamp`` or None.

    Usage::

        metrics = ocean.bloom_metrics(anom, event_date="2020-08-07")
        print(metrics["peak_anomaly_pct"], metrics["onset_lag_days"])
    """
    pd = _require_pandas()
    import numpy as np
    for col in (value_col, "baseline_mean", "baseline_std"):
        if col not in anomaly.columns:
            raise ValueError(f"anomaly frame has no column {col!r}")
    work = anomaly.copy()
    work.index = pd.to_datetime(work.index)
    work = work.sort_index()
    event = pd.to_datetime(event_date) if event_date is not None else None
    if work.empty:
        raise ValueError("anomaly frame is empty")
    peak_pos = work[value_col].idxmax()
    peak_row = work.loc[peak_pos]
    threshold = work["baseline_mean"] \
        + float(threshold_std) * work["baseline_std"]
    above = work["event"] > threshold
    post = above[work.index >= event] if event is not None else above
    above_post = post[post]
    onset = above_post.index[0] if len(above_post) else None
    # Longest consecutive run of exceedances (in steps).
    longest = run = 0
    for flag in above.values:
        run = run + 1 if bool(flag) else 0
        longest = max(longest, run)
    if len(above_post):
        # Approximate duration in days from cadence.
        if len(work.index) > 1:
            step_days = float(np.median(np.diff(
                work.index.values).astype("timedelta64[D]").astype(float)))
            if not np.isfinite(step_days) or step_days <= 0:
                step_days = 1.0
        else:
            step_days = 1.0
        duration_days = float(
            (above_post.index[-1] - above_post.index[0]).days + step_days)
    else:
        duration_days = 0.0
    return {
        "peak_anomaly": float(peak_row[value_col])
        if value_col in peak_row else float("nan"),
        "peak_anomaly_pct": float(peak_row["anomaly_pct"])
        if "anomaly_pct" in peak_row and pd.notna(peak_row["anomaly_pct"])
        else float("nan"),
        "peak_date": peak_pos,
        "peak_event": float(peak_row["event"])
        if "event" in peak_row else float("nan"),
        "peak_baseline_mean": float(peak_row["baseline_mean"]),
        "onset_date": onset,
        "onset_lag_days": int((onset - event).days)
        if onset is not None and event is not None else None,
        "duration_steps": int(above_post.shape[0]),
        "duration_longest_steps": int(longest),
        "duration_days": duration_days,
        "first_above": above_post.index[0] if len(above_post) else None,
        "last_above": above_post.index[-1] if len(above_post) else None,
        "threshold_std": float(threshold_std),
        "n_event_steps": int(work.shape[0]),
    }


def bloom_extent(ds, threshold, variable=VARIABLE, bbox=None):
    """
    Fraction of valid pixels above a concentration threshold.

    Spatial-extent companion to :func:`bloom_metrics`: per time step,
    the share of valid (non-NaN) pixels whose value exceeds
    ``threshold`` (in the variable's units, typically baseline mean
    + 1 sigma for the region). Returns a small DataFrame so extent
    can be plotted and quoted alongside the mean anomaly.

    :param ds: ``xarray.Dataset`` from :func:`open_ocean`.
    :param threshold: [float] Threshold in the variable's units.
    :param variable: [string] Variable to test.
    :param bbox: [tuple or None] Optional wrap-aware subset.
    :return: ``pandas.DataFrame`` indexed by time with
        ``extent_fraction``, ``n_above``, ``n_valid``.

    Usage::

        ext = ocean.bloom_extent(ds, threshold=1.0,
                                 bbox=(-150, 50, -130, 60))
    """
    pd = _require_pandas()
    _require_xarray()
    import numpy as np
    work = subset_bbox(ds, bbox, variable=variable) \
        if bbox is not None else ds
    da = work[variable]
    if "time" not in da.dims:
        da = da.expand_dims("time")
    rows = []
    times = pd.to_datetime(da["time"].values)
    for i, stamp in enumerate(times):
        values = da.isel(time=i).values.astype(float)
        valid = np.isfinite(values)
        n_valid = int(valid.sum())
        n_above = int((valid & (values > float(threshold))).sum())
        rows.append((stamp, float(n_above / n_valid) if n_valid
                     else float("nan"), n_above, n_valid))
    frame = pd.DataFrame(rows, columns=["time", "extent_fraction",
                                        "n_above", "n_valid"])
    return frame.set_index("time").sort_index()


def plot_anomaly_series(anomaly, ax=None, label="Event region",
                        event_date=None, event_label="Event"):
    """
    Plot event series with its baseline band (quantitative, NetCDF).

    Draws the event-year mean and the baseline mean +/- 1 std band
    straight from the NetCDF-derived values. Valid-pixel fraction
    context belongs on a twin axis in the caller if wanted.
    Requires the ``plot`` extra (matplotlib), lazy-imported with the
    ``PyEarthData[plot]`` install hint like Pillow/xarray elsewhere.

    :param anomaly: ``pandas.DataFrame`` from
        :func:`climatology_anomaly`.
    :param ax: [matplotlib Axes or None] Axes to draw on; a new
        figure is created when ``None``.
    :param label: [string] Legend label for the event line.
    :param event_date: [date or None] When given, drawn as a
        vertical line labelled ``event_label``.
    :param event_label: [string] Legend label for ``event_date``.
    :return: ``matplotlib.axes.Axes`` drawn on.

    Usage::

        ax = ocean.plot_anomaly_series(anom, label="Region A")
    """
    _require_matplotlib()
    import matplotlib.pyplot as plt
    if ax is None:
        _, ax = plt.subplots(figsize=(10, 4))
    frame = anomaly.sort_index()
    ax.fill_between(frame.index, frame["baseline_mean"] - frame["baseline_std"],
                    frame["baseline_mean"] + frame["baseline_std"],
                    alpha=0.25, label="Baseline +/-1 std")
    ax.plot(frame.index, frame["baseline_mean"], "--",
            label="Baseline mean")
    ax.plot(frame.index, frame["event"], marker="o", ms=3, label=label)
    if event_date is not None:
        ax.axvline(_require_pandas().to_datetime(event_date),
                   color="k", ls=":", lw=1, label=event_label)
    ax.set_ylabel("Value (measure units)")
    ax.set_xlabel("Date")
    ax.legend(fontsize=8)
    return ax


def plot_chlorophyll_map(ds, time_index=0, ax=None, variable=VARIABLE,
                         vmin=0.0, vmax=2.0, title=None):
    """
    Plot one time slice of a measure as a quantitative map.

    Colours encode the NetCDF values directly (never GIBS tile
    colours); a colourbar in the variable's units is attached.
    Despite the historical name, any ``variable`` can be plotted.
    Requires the ``plot`` extra (matplotlib) and ``xarray``.

    :param ds: ``xarray.Dataset`` from :func:`open_ocean`.
    :param time_index: [integer] Time position to plot.
    :param ax: [matplotlib Axes or None] Axes to draw on.
    :param variable: [string] Variable to plot.
    :param vmin: [float] Colour-scale minimum (variable units).
    :param vmax: [float] Colour-scale maximum (variable units).
    :param title: [string or None] Panel title.
    :return: ``matplotlib.axes.Axes`` drawn on.

    Usage::

        ax = ocean.plot_chlorophyll_map(ds, time_index=30,
                                        title="Peak")
    """
    _require_matplotlib()
    _require_xarray()
    import matplotlib.pyplot as plt
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 5))
    da = ds[variable]
    if "time" in da.dims:
        da = da.isel(time=int(time_index))
    lon_name = "lon" if "lon" in da.coords else "longitude"
    lat_name = "lat" if "lat" in da.coords else "latitude"
    mesh = ax.pcolormesh(da[lon_name].values, da[lat_name].values,
                         da.values, shading="auto", vmin=vmin, vmax=vmax,
                         cmap="viridis")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    if title:
        ax.set_title(title)
    fig = ax.figure
    if fig is not None:
        units = da.attrs.get("units", "")
        cbar_label = f"{variable} ({units})" if units else variable
        fig.colorbar(mesh, ax=ax, label=cbar_label)
    return ax


#: Generic alias for :func:`plot_chlorophyll_map` (any variable).
plot_map = plot_chlorophyll_map


__all__ = [
    "PRODUCTS",
    "Product",
    "COLLECTION_SHORT_NAME",
    "COLLECTION_VERSION",
    "COLLECTION_VERSION_LABEL",
    "SPATIAL_RESOLUTION",
    "UNITS",
    "VARIABLE",
    "bbox_crosses_antimeridian",
    "bloom_extent",
    "bloom_metrics",
    "chlorophyll_urls",
    "climatology_anomaly",
    "difference_series",
    "list_products",
    "open_chlorophyll",
    "open_ocean",
    "plan_download",
    "plot_anomaly_series",
    "plot_chlorophyll_map",
    "plot_map",
    "product_info",
    "product_urls",
    "region_timeseries",
    "search_chlorophyll",
    "search_chlorophyll_urls",
    "search_product",
    "search_product_urls",
    "subset_bbox",
    "summarize_download",
]
