"""
ERA5 module: Copernicus ERA5 via the Climate Data Store (CDS)

Validated request building plus download through the CDS API.
Downloads need the ``cds`` extra (``pip install PyEarthData[cds]``)
and a CDS API key in ``~/.cdsapirc`` (see
https://cds.climate.copernicus.eu/how-to-api). Request building
(:func:`build_request`) needs neither and fails locally on bad
variables, areas or dates instead of after a long CDS queue wait.
Open it with :func:`open_dataset` (needs the ``xarray`` extra).
"""

from .utils import validate_bbox, validate_date_range

#: CDS dataset identifiers supported by :func:`build_request`.
DATASETS = frozenset([
    "reanalysis-era5-single-levels",
    "reanalysis-era5-pressure-levels",
    "reanalysis-era5-land",
    "reanalysis-era5-single-levels-monthly-means",
    "reanalysis-era5-pressure-levels-monthly-means",
    "reanalysis-era5-land-monthly-means",
])

#: Common ERA5 variable names (CDS naming, underscores).
VARIABLES = frozenset([
    "2m_temperature", "2m_dewpoint_temperature",
    "10m_u_component_of_wind", "10m_v_component_of_wind",
    "mean_sea_level_pressure", "surface_pressure",
    "total_precipitation", "surface_solar_radiation_downwards",
    "surface_thermal_radiation_downwards", "sea_surface_temperature",
    "soil_temperature_level_1", "volumetric_soil_water_layer_1",
    "temperature", "geopotential", "u_component_of_wind",
    "v_component_of_wind", "specific_humidity",
    "relative_humidity", "vertical_velocity",
])

_PRESSURE_LEVELS = frozenset([
    "1", "2", "3", "5", "7", "10", "20", "30", "50", "70", "100",
    "125", "150", "175", "200", "225", "250", "300", "350", "400",
    "450", "500", "550", "600", "650", "700", "750", "775", "800",
    "825", "850", "875", "900", "925", "950", "975", "1000",
])


def _as_list(value, kind):
    if value is None:
        return None
    if isinstance(value, str):
        items = [v.strip() for v in value.split(",") if v.strip()]
    else:
        items = [str(v).strip() for v in value]
    if not items:
        raise ValueError(f"{kind} must not be empty")
    return items


def build_request(dataset, variables, start, end, area=None,
                  pressure_levels=None, times=None,
                  data_format="netcdf"):
    """
    Build and validate a CDS API request dict (no network call).

    :param dataset: [string] CDS dataset ID. See :data:`DATASETS`.
    :param variables: [string or list] ERA5 variable names in CDS
        naming. See :data:`VARIABLES`; unknown names raise here so
        typos fail locally instead of in the CDS queue.
    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param area: [tuple or None] ``(lon_min, lat_min, lon_max,
        lat_max)``. Converted to CDS ``[north, west, south, east]``
        order. ``None`` requests the global field.
    :param pressure_levels: [list or None] Pressure levels in hPa,
        required for pressure-level datasets, e.g. ``["500",
        "850"]``.
    :param times: [list or None] UTC times, e.g. ``["00:00",
        "12:00"]``. Defaults to all four synoptic hours subset
        ``00/06/12/18`` -- pass explicitly for hourly data.
    :param data_format: [string] ``"netcdf"`` or ``"grib"``.
    :return: [dict] Request dict ready for :func:`download`.

    Usage::

        req = era5.build_request(
            "reanalysis-era5-single-levels",
            ["2m_temperature", "total_precipitation"],
            "2020-01-01", "2020-01-31", area=(76, 21, 78, 23))
    """
    if dataset not in DATASETS:
        raise ValueError(
            f"Unknown dataset {dataset!r}. Choose one of: "
            f"{', '.join(sorted(DATASETS))}")
    names = _as_list(variables, "variables")
    unknown = [n for n in names if n not in VARIABLES]
    if unknown:
        raise ValueError(
            f"Unknown ERA5 variable(s): {', '.join(unknown)}. "
            "Use CDS names such as '2m_temperature'; see the CDS "
            "dataset page for the full list.")
    first, last = validate_date_range(start, end)
    if data_format not in ("netcdf", "grib"):
        raise ValueError(
            f"data_format must be 'netcdf' or 'grib', "
            f"got {data_format!r}")
    years = sorted({str(y) for y in range(first.year, last.year + 1)})
    # CDS splits year/month/day. Multi-year spans request every
    # month; single-year spans restrict months (and, for a single
    # month, days) to the requested range.
    months = [f"{m:02d}" for m in range(1, 13)]
    if first.year == last.year:
        months = [f"{m:02d}"
                  for m in range(first.month, last.month + 1)]
    days = [f"{d:02d}" for d in range(1, 32)]
    if first.year == last.year and first.month == last.month:
        days = [f"{d:02d}"
                for d in range(first.day, last.day + 1)]
    request = {
        "product_type": ["reanalysis"],
        "variable": names,
        "year": years,
        "month": months,
        "day": days,
        "time": _as_list(times, "times") or
                ["00:00", "06:00", "12:00", "18:00"],
        "data_format": data_format,
        "download_format": "unarchived",
    }
    if area is not None:
        lon_min, lat_min, lon_max, lat_max = validate_bbox(area)
        request["area"] = [lat_max, lon_min, lat_min, lon_max]
    needs_levels = "pressure-levels" in dataset
    if needs_levels:
        levels = _as_list(pressure_levels, "pressure_levels")
        if not levels:
            raise ValueError(
                f"Dataset {dataset} needs pressure_levels, "
                "e.g. ['500', '850']")
        bad = [lv for lv in levels if lv not in _PRESSURE_LEVELS]
        if bad:
            raise ValueError(
                f"Invalid pressure level(s): {', '.join(bad)}")
        request["pressure_level"] = levels
    elif pressure_levels is not None:
        raise ValueError(
            f"Dataset {dataset} is a single-level/land dataset; "
            "pressure_levels do not apply")
    return request


def download(dataset, request, target, **kwargs):
    """
    Download an ERA5 request through the CDS API.

    Requires the ``cds`` extra and a CDS API key configured in
    ``~/.cdsapirc``. CDS queues requests server-side, so large
    areas can take minutes to hours; ``build_request`` validation
    runs first so bad requests never enter the queue.

    :param dataset: [string] CDS dataset ID. See :data:`DATASETS`.
    :param request: [dict] Request from :func:`build_request`.
    :param target: [string or path-like] Output file, e.g.
        ``"era5.nc"``.
    :return: [pathlib.Path] The downloaded file path.

    Usage::

        req = era5.build_request(
            "reanalysis-era5-single-levels", ["2m_temperature"],
            "2020-01-01", "2020-01-31")
        era5.download("reanalysis-era5-single-levels", req,
                      "era5.nc")
    """
    try:
        import cdsapi
    except ImportError as exc:
        raise ImportError(
            "era5.download() needs cdsapi. Install it with "
            "pip install PyEarthData[cds] and configure your CDS "
            "API key (see https://cds.climate.copernicus.eu/"
            "how-to-api)") from exc
    if dataset not in DATASETS:
        raise ValueError(f"Unknown dataset {dataset!r}")
    if not isinstance(request, dict) or "variable" not in request:
        raise ValueError(
            "request must be a dict from era5.build_request()")
    from pathlib import Path
    dest = Path(target)
    dest.parent.mkdir(parents=True, exist_ok=True)
    client = cdsapi.Client(**kwargs)
    client.retrieve(dataset, request, str(dest))
    return dest


def open_dataset(path, **kwargs):
    """
    Open a downloaded ERA5 file as an xarray Dataset.

    Requires the ``xarray`` extra:
    ``pip install PyEarthData[xarray]``.

    :param path: [string or path-like] NetCDF/GRIB file from
        :func:`download`.
    :return: ``xarray.Dataset`` (lazy; call ``.load()`` to read).

    Usage::

        ds = era5.open_dataset("era5.nc")
        print(ds["t2m"])
    """
    try:
        import xarray as xr
    except ImportError as exc:
        raise ImportError(
            "open_dataset() needs xarray. Install it with "
            "pip install PyEarthData[xarray]") from exc
    return xr.open_dataset(path, **kwargs)


__all__ = [
    "DATASETS",
    "VARIABLES",
    "build_request",
    "download",
    "open_dataset",
]
