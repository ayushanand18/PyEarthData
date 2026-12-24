"""
Open-Meteo module: forecast, history and air quality with no API key

Wraps the free Open-Meteo APIs (https://open-meteo.com). No account
or API key is needed for non-commercial use. ``forecast`` returns
model forecasts, ``historical`` (alias ``archive``) returns ERA5
reanalysis back to 1940, and ``air_quality`` returns CAMS pollutant
and pollen series. Convert any result with :func:`to_dataframe`.
"""

from .utils import (format_date, get_json, validate_date_range,
                    validate_lat_lon)

_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
_AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

#: Hourly variables accepted by the forecast and archive APIs.
HOURLY_VARIABLES = frozenset([
    "temperature_2m", "relative_humidity_2m", "dew_point_2m",
    "apparent_temperature", "precipitation_probability",
    "precipitation", "rain", "showers", "snowfall", "snow_depth",
    "weather_code", "pressure_msl", "surface_pressure",
    "cloud_cover", "cloud_cover_low", "cloud_cover_mid",
    "cloud_cover_high", "visibility", "evapotranspiration",
    "et0_fao_evapotranspiration", "vapour_pressure_deficit",
    "wind_speed_10m", "wind_speed_80m", "wind_speed_120m",
    "wind_speed_180m", "wind_direction_10m", "wind_direction_80m",
    "wind_direction_120m", "wind_direction_180m", "wind_gusts_10m",
    "temperature_80m", "temperature_120m", "temperature_180m",
    "soil_temperature_0cm", "soil_temperature_6cm",
    "soil_temperature_18cm", "soil_temperature_54cm",
    "soil_moisture_0_to_1cm", "soil_moisture_1_to_3cm",
    "soil_moisture_3_to_9cm", "soil_moisture_9_to_27cm",
    "soil_moisture_27_to_81cm", "uv_index", "uv_index_clear_sky",
    "is_day", "sunshine_duration", "wet_bulb_temperature_2m",
    "total_column_integrated_water_vapour", "cape", "lifted_index",
    "convective_inhibition", "freezing_level_height",
    "boundary_layer_height", "shortwave_radiation",
    "direct_radiation", "diffuse_radiation",
    "direct_normal_irradiance", "global_tilted_irradiance",
    "terrestrial_radiation",
])

#: Daily variables accepted by the forecast and archive APIs.
DAILY_VARIABLES = frozenset([
    "weather_code", "temperature_2m_max", "temperature_2m_min",
    "temperature_2m_mean", "apparent_temperature_max",
    "apparent_temperature_min", "sunrise", "sunset",
    "daylight_duration", "sunshine_duration", "uv_index_max",
    "uv_index_clear_sky_max", "precipitation_sum", "rain_sum",
    "showers_sum", "snowfall_sum", "precipitation_hours",
    "precipitation_probability_max", "wind_speed_10m_max",
    "wind_gusts_10m_max", "wind_direction_10m_dominant",
    "shortwave_radiation_sum", "et0_fao_evapotranspiration",
])

#: Hourly variables accepted by the air-quality API.
AIR_QUALITY_VARIABLES = frozenset([
    "pm10", "pm2_5", "carbon_monoxide", "carbon_dioxide",
    "nitrogen_dioxide", "sulphur_dioxide", "ozone",
    "aerosol_optical_depth", "dust", "uv_index",
    "uv_index_clear_sky", "ammonia", "methane",
    "alder_pollen", "birch_pollen", "grass_pollen",
    "mugwort_pollen", "olive_pollen", "ragweed_pollen",
    "european_aqi", "us_aqi",
])

_DEFAULT_HOURLY = ("temperature_2m", "relative_humidity_2m",
                   "precipitation")


def _join_variables(variables, allowed, kind):
    """Validate and comma-join a variable selection."""
    if variables is None:
        return None
    if isinstance(variables, str):
        names = [v.strip() for v in variables.split(",") if v.strip()]
    else:
        names = [str(v).strip() for v in variables]
    if not names:
        raise ValueError(f"{kind} variables must not be empty")
    unknown = [n for n in names if n not in allowed]
    if unknown:
        raise ValueError(
            f"Unknown {kind} variable(s): {', '.join(unknown)}. "
            f"See https://open-meteo.com/en/docs for valid names.")
    return ",".join(names)


def _base_args(latitude, longitude, hourly, daily, hourly_allowed,
               timezone):
    validate_lat_lon(latitude, longitude)
    args = {"latitude": latitude, "longitude": longitude,
            "timezone": timezone}
    joined = _join_variables(hourly, hourly_allowed, "hourly")
    if joined:
        args["hourly"] = joined
    joined_daily = _join_variables(daily, DAILY_VARIABLES, "daily")
    if joined_daily:
        args["daily"] = joined_daily
    return args


def forecast(latitude, longitude, hourly=None, daily=None,
             start_date=None, end_date=None, forecast_days=7,
             past_days=0, timezone="auto", **kwargs):
    """
    Fetch a weather forecast for one point from Open-Meteo.

    :param latitude: [Float] Latitude in degrees, -90 to 90.
    :param longitude: [Float] Longitude in degrees, -180 to 180.
    :param hourly: [string, list or None] Hourly variables, e.g.
        ``["temperature_2m", "precipitation"]``. Defaults to
        temperature, humidity and precipitation. See
        :data:`HOURLY_VARIABLES`.
    :param daily: [string, list or None] Daily variables. See
        :data:`DAILY_VARIABLES`.
    :param start_date: [date or None] First forecast date
        (YYYY-MM-DD). Overrides ``forecast_days`` windowing.
    :param end_date: [date or None] Last forecast date.
    :param forecast_days: [integer] Forecast length in days (1-16)
        when no explicit dates are given.
    :param past_days: [integer] Days of past forecast to include.
    :param timezone: [string] IANA timezone or ``"auto"``.
    :return: [dict] Parsed JSON response. Use :func:`to_dataframe`.

    Usage::

        res = openmeteo.forecast(22.0, 77.0,
                                 hourly=["temperature_2m"])
        frame = openmeteo.to_dataframe(res)
    """
    args = _base_args(latitude, longitude,
                      hourly if hourly is not None else _DEFAULT_HOURLY,
                      daily, HOURLY_VARIABLES, timezone)
    if start_date is not None or end_date is not None:
        if start_date is None or end_date is None:
            raise ValueError(
                "start_date and end_date must be given together")
        validate_date_range(start_date, end_date)
        args["start_date"] = format_date(start_date)
        args["end_date"] = format_date(end_date)
    else:
        args["forecast_days"] = int(forecast_days)
        if past_days:
            args["past_days"] = int(past_days)
    return get_json(_FORECAST_URL, args, **kwargs)


def historical(latitude, longitude, start_date, end_date, hourly=None,
               daily=None, timezone="auto", **kwargs):
    """
    Fetch ERA5 historical weather for one point from Open-Meteo.

    Data come from the ERA5/ERA5-Land reanalysis archive (1940 to
    present) served by the Open-Meteo Historical Weather API.

    :param latitude: [Float] Latitude in degrees, -90 to 90.
    :param longitude: [Float] Longitude in degrees, -180 to 180.
    :param start_date: First date (YYYY-MM-DD or ``datetime.date``).
    :param end_date: Last date (YYYY-MM-DD or ``datetime.date``).
    :param hourly: Hourly variables, as in :func:`forecast`.
    :param daily: Daily variables, as in :func:`forecast`.
    :param timezone: [string] IANA timezone or ``"auto"``.
    :return: [dict] Parsed JSON response. Use :func:`to_dataframe`.

    Usage::

        res = openmeteo.historical(22.0, 77.0, "2014-12-01",
                                   "2014-12-05",
                                   hourly=["temperature_2m"])
    """
    validate_date_range(start_date, end_date)
    args = _base_args(latitude, longitude,
                      hourly if hourly is not None else _DEFAULT_HOURLY,
                      daily, HOURLY_VARIABLES, timezone)
    args["start_date"] = format_date(start_date)
    args["end_date"] = format_date(end_date)
    return get_json(_ARCHIVE_URL, args, **kwargs)


#: Alias for :func:`historical`, matching the upstream API name.
archive = historical


def air_quality(latitude, longitude, hourly=None, start_date=None,
                end_date=None, forecast_days=5, past_days=0,
                domains="auto", timezone="auto", **kwargs):
    """
    Fetch air-quality data for one point from Open-Meteo (CAMS).

    :param latitude: [Float] Latitude in degrees, -90 to 90.
    :param longitude: [Float] Longitude in degrees, -180 to 180.
    :param hourly: [string, list or None] Air-quality variables,
        e.g. ``["pm2_5", "ozone", "european_aqi"]``. Defaults to
        PM2.5, PM10 and ozone. See :data:`AIR_QUALITY_VARIABLES`.
    :param start_date: [date or None] First date (YYYY-MM-DD).
    :param end_date: [date or None] Last date (YYYY-MM-DD).
    :param forecast_days: [integer] Forecast length when no dates
        are given.
    :param past_days: [integer] Days of past data to include.
    :param domains: [string] ``"auto"``, ``"cams_europe"`` or
        ``"cams_global"``.
    :param timezone: [string] IANA timezone or ``"auto"``.
    :return: [dict] Parsed JSON response. Use :func:`to_dataframe`.

    Usage::

        res = openmeteo.air_quality(28.6, 77.2,
                                    hourly=["pm2_5", "pm10"])
    """
    if domains not in ("auto", "cams_europe", "cams_global"):
        raise ValueError(
            "domains must be 'auto', 'cams_europe' or 'cams_global', "
            f"got {domains!r}")
    default_aq = ("pm2_5", "pm10", "ozone")
    args = _base_args(latitude, longitude,
                      hourly if hourly is not None else default_aq,
                      None, AIR_QUALITY_VARIABLES, timezone)
    args.pop("daily", None)
    args["domains"] = domains
    if start_date is not None or end_date is not None:
        if start_date is None or end_date is None:
            raise ValueError(
                "start_date and end_date must be given together")
        validate_date_range(start_date, end_date)
        args["start_date"] = format_date(start_date)
        args["end_date"] = format_date(end_date)
    else:
        args["forecast_days"] = int(forecast_days)
        if past_days:
            args["past_days"] = int(past_days)
    return get_json(_AIR_QUALITY_URL, args, **kwargs)


def to_dataframe(data, section="hourly"):
    """
    Convert an Open-Meteo response to a pandas DataFrame.

    Requires the ``dataframe`` extra:
    ``pip install PyEarthData[dataframe]``.

    :param data: [dict] Response from :func:`forecast`,
        :func:`historical` or :func:`air_quality`.
    :param section: [string] ``"hourly"`` or ``"daily"`` block to
        convert.
    :return: ``pandas.DataFrame`` indexed by time, one column per
        variable.

    Usage::

        frame = openmeteo.to_dataframe(
            openmeteo.forecast(22.0, 77.0))
    """
    try:
        import pandas as pd
    except ImportError as exc:
        raise ImportError(
            "to_dataframe() needs pandas. Install it with "
            "pip install PyEarthData[dataframe]") from exc
    if section not in ("hourly", "daily"):
        raise ValueError(
            f"section must be 'hourly' or 'daily', got {section!r}")
    try:
        block = data[section]
        times = block["time"]
    except (TypeError, KeyError) as exc:
        raise ValueError(
            f"data has no {section!r} block with a time axis") from exc
    cols = {k: v for k, v in block.items() if k != "time"}
    frame = pd.DataFrame(cols, index=pd.to_datetime(times))
    frame.index.name = "time"
    return frame


__all__ = [
    "AIR_QUALITY_VARIABLES",
    "DAILY_VARIABLES",
    "HOURLY_VARIABLES",
    "air_quality",
    "archive",
    "forecast",
    "historical",
    "to_dataframe",
]
