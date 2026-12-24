"""
Fetching NASA/POWER CERES/MERRA2 Native Resolution Daily Data

Point and regional time series from the NASA POWER API. Use
:func:`point` for one lat/lon, :func:`region` for a bounding box.
:func:`get_temp` is kept as a backwards-compatible alias.
Convert results with :func:`to_dataframe` (needs the ``dataframe``
extra) or keep the parsed JSON dict.
"""

import warnings

from .utils import (get_json, validate_bbox, validate_date_range,
                    validate_lat_lon)

_BASE_URL = "https://power.larc.nasa.gov/api/temporal"
_TEMPORAL = ("daily", "hourly", "monthly", "climatology")
_COMMUNITIES = ("RE", "AG", "SB")

#: Commonly used POWER parameters. Any parameter documented at
#: https://power.larc.nasa.gov/parameters/ may be requested; unknown
#: names fail locally so typos do not waste an API call.
PARAMETERS = frozenset([
    "T2M", "T2MDEW", "T2MWET", "TS", "T2M_RANGE", "T2M_MAX", "T2M_MIN",
    "QV2M", "RH2M", "PRECTOTCORR", "PRECTOT", "SNODP", "FROST_DAYS",
    "PS", "WS10M", "WS10M_MAX", "WS10M_MIN", "WS10M_RANGE",
    "WD10M", "WS50M", "WS50M_MAX", "WS50M_MIN", "WD50M",
    "ALLSKY_SFC_SW_DWN", "CLRSKY_SFC_SW_DWN", "ALLSKY_SFC_LW_DWN",
    "CLRSKY_SFC_LW_DWN", "ALLSKY_SFC_PAR_TOT", "CLRSKY_SFC_PAR_TOT",
    "ALLSKY_SFC_UVA", "ALLSKY_SFC_UVB", "ALLSKY_SFC_UV_INDEX",
    "T2M_MAX", "EVPTRNS", "GWETROOT", "GWETPROF", "GWETTOP",
    "TO3", "AOD_55", "PHIS", "CLOUD_AMT",
])

_DEFAULT_PARAMETERS = ("T2M", "PRECTOTCORR", "RH2M")


def _normalise_parameters(parameters):
    if parameters is None:
        return ",".join(_DEFAULT_PARAMETERS)
    if isinstance(parameters, str):
        names = [p.strip().upper() for p in parameters.split(",")
                 if p.strip()]
    else:
        names = [str(p).strip().upper() for p in parameters]
    if not names:
        raise ValueError("parameters must not be empty")
    unknown = [n for n in names if n not in PARAMETERS]
    if unknown:
        raise ValueError(
            f"Unknown POWER parameter(s): {', '.join(unknown)}. "
            f"See https://power.larc.nasa.gov/parameters/ for the "
            f"full list.")
    return ",".join(names)


def _validate_common(temporal, community):
    if temporal not in _TEMPORAL:
        raise ValueError(
            f"temporal must be one of {_TEMPORAL}, got {temporal!r}")
    if str(community).upper() not in _COMMUNITIES:
        raise ValueError(
            f"community must be one of {_COMMUNITIES}, "
            f"got {community!r}")
    return str(community).upper()


def _api_dates(start, end, temporal):
    """Return (start, end) strings in the format POWER expects."""
    first, last = validate_date_range(start, end)
    if temporal == "monthly":
        return first.strftime("%Y%m"), last.strftime("%Y%m")
    if temporal == "climatology":
        # Climatology uses MMDD ranges; keep the year POWER ignores
        # out of the request by sending the documented form.
        return first.strftime("%m%d"), last.strftime("%m%d")
    return first.strftime("%Y%m%d"), last.strftime("%Y%m%d")


def point(longitude, latitude, start, end, parameters=None,
          community="RE", temporal="daily", **kwargs):
    """
    Fetch a time series for one (lat, lon) point from NASA POWER.

    :param longitude: [Float] Longitude e.g. 77.0000
    :param latitude: [Float] Latitude e.g. 22.0000
    :param start: Start date. ``YYYYMMDD``, ``YYYY-MM-DD`` or a
        ``datetime.date``. Monthly requests use year-month precision.
    :param end: End date, same formats as ``start``.
    :param parameters: [string, list or None] POWER parameter names,
        comma-separated or a list, e.g. ``["T2M", "RH2M"]``. Defaults
        to T2M, PRECTOTCORR, RH2M. See :data:`PARAMETERS`.
    :param community: [string] POWER community: RE, AG or SB.
    :param temporal: [string] One of daily, hourly, monthly,
        climatology.
    :return: [dict] Parsed JSON response from the POWER API. Use
        :func:`to_dataframe` for a tabular view.

    Usage::

        res = power.point(77, 22, "2014-12-01", "2014-12-05",
                          parameters=["T2M", "RH2M"])
        frame = power.to_dataframe(res)
    """
    validate_lat_lon(latitude, longitude)
    community = _validate_common(temporal, community)
    start_s, end_s = _api_dates(start, end, temporal)
    args = {
        "parameters": _normalise_parameters(parameters),
        "community": community,
        "longitude": longitude,
        "latitude": latitude,
        "start": start_s,
        "end": end_s,
        "format": "JSON",
        "user": "DAV",
    }
    url = f"{_BASE_URL}/{temporal}/point"
    return get_json(url, args, **kwargs)


def region(bbox, start, end, parameters=None, community="RE",
           temporal="daily", **kwargs):
    """
    Fetch a gridded time series for a bounding box from NASA POWER.

    :param bbox: [tuple] ``(lon_min, lat_min, lon_max, lat_max)``
        in degrees.
    :param start: Start date, as in :func:`point`.
    :param end: End date, as in :func:`point`.
    :param parameters: POWER parameters, as in :func:`point`.
    :param community: [string] POWER community: RE, AG or SB.
    :param temporal: [string] One of daily, hourly, monthly,
        climatology. Regional hourly requests are not offered by
        POWER and will fail at the API.
    :return: [dict] Parsed JSON response from the POWER API.

    Usage::

        res = power.region((76.0, 21.0, 78.0, 23.0),
                           "2014-12-01", "2014-12-05")
    """
    lon_min, lat_min, lon_max, lat_max = validate_bbox(bbox)
    community = _validate_common(temporal, community)
    start_s, end_s = _api_dates(start, end, temporal)
    args = {
        "parameters": _normalise_parameters(parameters),
        "community": community,
        "latitude-min": lat_min,
        "latitude-max": lat_max,
        "longitude-min": lon_min,
        "longitude-max": lon_max,
        "start": start_s,
        "end": end_s,
        "format": "JSON",
        "user": "DAV",
    }
    url = f"{_BASE_URL}/{temporal}/regional"
    return get_json(url, args, **kwargs)


def to_dataframe(data):
    """
    Convert a POWER point response to a pandas DataFrame.

    Requires the ``dataframe`` extra:
    ``pip install PyEarthData[dataframe]``.

    :param data: [dict] Response dict from :func:`point`.
    :return: ``pandas.DataFrame`` indexed by date, one column per
        parameter.

    Usage::

        frame = power.to_dataframe(power.point(77, 22,
                                    "2014-12-01", "2014-12-05"))
    """
    try:
        import pandas as pd
    except ImportError as exc:
        raise ImportError(
            "to_dataframe() needs pandas. Install it with "
            "pip install PyEarthData[dataframe]") from exc
    try:
        series = data["properties"]["parameter"]
    except (TypeError, KeyError) as exc:
        raise ValueError(
            "data is not a POWER point response: missing "
            "properties.parameter") from exc
    frame = pd.DataFrame(series)
    frame.index.name = "date"
    # POWER dates are YYYYMMDD strings; parse them when possible.
    try:
        frame.index = pd.to_datetime(frame.index, format="%Y%m%d")
    except (ValueError, TypeError):
        pass
    return frame.sort_index()


def get_temp(longitude, latitude, start, end, **kwargs):
    """
    Fetch temperature data at a specific date and (lat, lon) pair

    .. deprecated::
        Use :func:`point` with explicit ``parameters`` instead.
        ``get_temp`` keeps the original parameter set
        (QV2M, RH2M, PRECTOTCORR) for backwards compatibility.

    :param longitude: [Float] Longitude e.g. 77.0000
    :param latitude: [Float] Latitude
    :param start: [Integer] Start date. format YYYYMMDD
    :param end: [Integer] End Date. format YYYYMMDD

    :return: [dict] Parsed JSON response from the POWER API.

    Usage::

        res = power.get_temp(77, 22, 20141201, 20141205)
        print(res["geometry"])
    """
    warnings.warn(
        "power.get_temp() is deprecated; use power.point() with "
        "explicit parameters instead.",
        DeprecationWarning, stacklevel=2)
    return point(longitude, latitude, start, end,
                 parameters=["QV2M", "RH2M", "PRECTOTCORR"], **kwargs)


__all__ = ["PARAMETERS", "get_temp", "point", "region", "to_dataframe"]
