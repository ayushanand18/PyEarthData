"""
AIRS module: Get Data directly from AIRS aboard NASA's Aqua Satellite

Every function returns a streamed ``requests.Response`` holding one
WMTS image tile. Write it to disk with ``shutil.copyfileobj`` as in
the examples, or use :mod:`pyearthdata.gibs` for bounding-box
downloads over many tiles. Layer names, dates and formats are
validated before any network request is made.
"""

from .utils import format_date, get
from .utils import __airs_base_url__

_VALID_FORMATS = ("png", "jpeg", "jpg")

# Layer allow-lists per variable, kept from the original module so
# typos fail locally with the valid choices in the message.
_LAYERS = {
    "rel_humidity": (
        "AIRS_L2_RelativeHumidity_500hPa_Night",
        "AIRS_L2_RelativeHumidity_500hPa_Day",
        "AIRS_L2_RelativeHumidity_700hPa_Night",
        "AIRS_L2_RelativeHumidity_700hPa_Day",
        "AIRS_L2_RelativeHumidity_850hPa_Night",
        "AIRS_L2_RelativeHumidity_850hPa_Day",
        "AIRS_L2_Surface_Relative_Humidity_Day",
        "AIRS_L2_Surface_Relative_Humidity_Night",
    ),
    "co": (
        "AIRS_L2_Carbon_Monoxide_500hPa_Volume_Mixing_Ratio_Day",
        "AIRS_L2_Carbon_Monoxide_500hPa_Volume_Mixing_Ratio_Night",
    ),
    "dust": (
        "AIRS_L2_Dust_Score_Day",
        "AIRS_L2_Dust_Score_Night",
    ),
    "out_long_rad": (
        "AIRS_L3_All_Sky_Outgoing_Longwave_Radiation_Daily_Day",
        "AIRS_L3_All_Sky_Outgoing_Longwave_Radiation_Daily_Night",
    ),
    "precipitation": (
        "AIRS_Precipitation_Day",
        "AIRS_Precipitation_Night",
    ),
    "so2": (
        "AIRS_L2_Sulfur_Dioxide_Brightness_Temperature_Difference_Day",
        "AIRS_L2_Sulfur_Dioxide_Brightness_Temperature_Difference_Night",
        "AIRS_Prata_SO2_Index_Day",
        "AIRS_Prata_SO2_Index_Night",
    ),
    "temp": (
        "AIRS_L2_Surface_Air_Temperature_Day",
        "AIRS_L2_Surface_Air_Temperature_Night",
        "AIRS_L2_Surface_Skin_Temperature_Day",
        "AIRS_L2_Surface_Skin_Temperature_Night",
        "AIRS_L2_Temperature_500hPa_Day",
        "AIRS_L2_Temperature_500hPa_Night",
        "AIRS_L2_Temperature_700hPa_Day",
        "AIRS_L2_Temperature_700hPa_Night",
        "AIRS_L2_Temperature_850hPa_Day",
        "AIRS_L2_Temperature_850hPa_Night",
    ),
}


def _validate_layer(func_name, layer):
    allowed = _LAYERS[func_name]
    if layer not in allowed:
        raise ValueError(
            f"Invalid layer {layer!r} for {func_name}(). "
            f"Choose one of: {', '.join(allowed)}")


def _validate_format(fmt):
    low = str(fmt).lower()
    if low not in _VALID_FORMATS:
        raise ValueError(
            f"Invalid format {fmt!r}; choose one of: "
            f"{', '.join(_VALID_FORMATS)}")
    return "jpeg" if low == "jpg" else low


def _get_tile(layer, tilematrix, tilecol, tilerow, date, fmt,
              tilematrixset="EPSG4326_2km", **kwargs):
    """Fetch one WMTS tile. Shared by every public function here."""
    fmt = _validate_format(fmt)
    day = format_date(date)
    args = {
        "layer": layer,
        "tilematrixset": tilematrixset,
        "Service": "WMTS",
        "Request": "GetTile",
        "Version": "1.0.0",
        "Format": f"image/{fmt}",
        "TileMatrix": tilematrix,
        "TileCol": tilecol,
        "TileRow": tilerow,
        "TIME": day,
    }
    return get(__airs_base_url__, args, f"image/{fmt}", **kwargs)


def rel_humidity(layer, tilematrix, tilecol, tilerow, date,
                 format="png", **kwargs):
    """
    Get Relative Humidity

    :param layer: [string] choose between
        AIRS_L2_RelativeHumidity_500hPa_Night
        AIRS_L2_RelativeHumidity_500hPa_Day
        AIRS_L2_RelativeHumidity_700hPa_Night
        AIRS_L2_RelativeHumidity_700hPa_Day
        AIRS_L2_RelativeHumidity_850hPa_Night
        AIRS_L2_RelativeHumidity_850hPa_Day
        AIRS_L2_Surface_Relative_Humidity_Day
        AIRS_L2_Surface_Relative_Humidity_Night

    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD. ``datetime.date``
        objects are also accepted.
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.rel_humidity(
                    layer="AIRS_L2_RelativeHumidity_500hPa_Night",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    _validate_layer("rel_humidity", layer)
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def co(layer, tilematrix, tilecol, tilerow, date, format="png",
       **kwargs):
    """
    Get Carbon monoxide data

    :param layer: [string] choose between
        AIRS_L2_Carbon_Monoxide_500hPa_Volume_Mixing_Ratio_Day
        AIRS_L2_Carbon_Monoxide_500hPa_Volume_Mixing_Ratio_Night
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.co(
                    layer="AIRS_L2_Carbon_Monoxide_500hPa_Volume_Mixing_Ratio_Day",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    _validate_layer("co", layer)
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def dust(layer, tilematrix, tilecol, tilerow, date, format="png",
         **kwargs):
    """
    Get dust score

    :param layer: [string]
        AIRS_L2_Dust_Score_Day
        AIRS_L2_Dust_Score_Night
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.dust(
                    layer="AIRS_L2_Dust_Score_Day",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    _validate_layer("dust", layer)
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def out_long_rad(layer, tilematrix, tilecol, tilerow, date,
                 format="png", **kwargs):
    """
    Get Outgoing Longwave Radiation

    :param layer: [string]
        AIRS_L3_All_Sky_Outgoing_Longwave_Radiation_Daily_Day
        AIRS_L3_All_Sky_Outgoing_Longwave_Radiation_Daily_Night
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.out_long_rad(
                    layer="AIRS_L3_All_Sky_Outgoing_Longwave_Radiation_Daily_Day",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    _validate_layer("out_long_rad", layer)
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def precipitation(layer, tilematrix, tilecol, tilerow, date,
                  format="png", **kwargs):
    """
    Get precipitation data

    :param layer: [string]
        AIRS_Precipitation_Day
        AIRS_Precipitation_Night
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.precipitation(
                    layer="AIRS_Precipitation_Day",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    _validate_layer("precipitation", layer)
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def so2(layer, tilematrix, tilecol, tilerow, date, format="png",
        **kwargs):
    """
    Get sulfur dioxide data

    :param layer: [string]
        AIRS_L2_Sulfur_Dioxide_Brightness_Temperature_Difference_Day
        AIRS_L2_Sulfur_Dioxide_Brightness_Temperature_Difference_Night
        AIRS_Prata_SO2_Index_Day
        AIRS_Prata_SO2_Index_Night
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.so2(
                    layer="AIRS_L2_Sulfur_Dioxide_Brightness_Temperature_Difference_Day",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    _validate_layer("so2", layer)
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def temp(layer, tilematrix, tilecol, tilerow, date, format="png",
         **kwargs):
    """
    Get temperature data

    :param layer: [string]
        AIRS_L2_Surface_Air_Temperature_Day
        AIRS_L2_Surface_Air_Temperature_Night
        AIRS_L2_Surface_Skin_Temperature_Day
        AIRS_L2_Surface_Skin_Temperature_Night
        AIRS_L2_Temperature_500hPa_Day
        AIRS_L2_Temperature_500hPa_Night
        AIRS_L2_Temperature_700hPa_Day
        AIRS_L2_Temperature_700hPa_Night
        AIRS_L2_Temperature_850hPa_Day
        AIRS_L2_Temperature_850hPa_Night
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.temp(
                    layer="AIRS_L2_Surface_Air_Temperature_Day",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    _validate_layer("temp", layer)
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def h2o_vapour(tilematrix, tilecol, tilerow, date, format="png",
               layer="AMSR2_Columnar_Water_Vapor_Day", **kwargs):
    """
    Get water vapour data

    :param layer: [string]
        AMSR2_Columnar_Water_Vapor_Day
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch tile as image/png
        response = airs.h2o_vapour(
                    layer="AMSR2_Columnar_Water_Vapor_Day",
                    tilecol=1,
                    tilematrix=3,
                    tilerow=1,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, **kwargs)


def map_underlay(tilematrix, tilecol, tilerow, date, format="jpeg",
                 layer="BlueMarble_NextGeneration", **kwargs):
    """
    Get earth satellite view underlaying the data.

    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilerow: [integer] Tile row.
    :param tilecol: [integer] Tile column.
    :param date: [date string] format YYYY-MM-DD
    :param format: [string] png/jpeg formats

    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # fetch background earth view tile as image/jpeg
        response = airs.map_underlay(
                    tilematrix=2,
                    tilecol=2,
                    tilerow=0,
                    date="2011-10-08")
        with open('img.png', 'wb') as out_file:
            shutil.copyfileobj(response.raw, out_file)
        del response
    """
    return _get_tile(layer, tilematrix, tilecol, tilerow, date,
                     format, tilematrixset="EPSG4326_500m", **kwargs)


__all__ = [
    "co",
    "dust",
    "h2o_vapour",
    "map_underlay",
    "out_long_rad",
    "precipitation",
    "rel_humidity",
    "so2",
    "temp",
]

