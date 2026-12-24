"""
GIBS module: any NASA GIBS WMTS layer, not only AIRS

Generalises :mod:`pyearthdata.airs` to every layer served by the
NASA Global Imagery Browse Services (GIBS) WMTS endpoint. Layers
are discovered from the service GetCapabilities document, so new
GIBS layers work without code changes. Tile maths lives in
:mod:`pyearthdata.utils`; this module re-exports it for
convenience.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

from .utils import (fetch_concurrently, format_date, get,
                    latlon_to_tile, tile_bounds, tiles_for_bbox)
from .utils import __airs_base_url__ as _WMTS_URL

#: Default WMTS GetCapabilities document (geographic / best layers).
CAPABILITIES_URL = (
    "https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/"
    "1.0.0/WMTSCapabilities.xml")

_VALID_FORMATS = ("png", "jpeg", "jpg")


def _validate_format(fmt):
    low = str(fmt).lower()
    if low not in _VALID_FORMATS:
        raise ValueError(
            f"Invalid format {fmt!r}; choose one of: "
            f"{', '.join(_VALID_FORMATS)}")
    return "jpeg" if low == "jpg" else low


def get_tile(layer, tilematrix, tilecol, tilerow, date, format="png",
             tilematrixset="EPSG4326_2km", base_url=None, **kwargs):
    """
    Fetch one WMTS tile for any GIBS layer.

    :param layer: [string] GIBS layer identifier, e.g.
        ``"AIRS_L2_Surface_Air_Temperature_Day"``. See
        :func:`list_layers` for discovery.
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param tilecol: [integer] Tile column. See
        :func:`pyearthdata.utils.latlon_to_tile`.
    :param tilerow: [integer] Tile row.
    :param date: [date string] format YYYY-MM-DD. ``datetime.date``
        objects are also accepted.
    :param format: [string] png/jpeg formats
    :param tilematrixset: [string] WMTS TileMatrixSet name.
    :param base_url: [string or None] WMTS endpoint override.
    :return: A streamed ``requests.Response`` holding the tile image.

    Usage::

        # tile covering (22N, 77E) at zoom 3
        col, row = gibs.latlon_to_tile(22.0, 77.0, 3)
        response = gibs.get_tile(
            "AIRS_L2_Surface_Air_Temperature_Day", 3, col, row,
            "2011-10-08")
    """
    if not layer or not str(layer).strip():
        raise ValueError("layer must be a non-empty string")
    fmt = _validate_format(format)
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
        "TIME": format_date(date),
    }
    return get(base_url or _WMTS_URL, args, f"image/{fmt}", **kwargs)


def get_capabilities(url=None, **kwargs):
    """
    Fetch and parse the GIBS WMTS GetCapabilities document.

    :param url: [string or None] Capabilities URL. Defaults to
        :data:`CAPABILITIES_URL`.
    :return: [list] Layer dicts with ``identifier``, ``title`` and
        ``formats`` keys, in document order.

    Usage::

        layers = gibs.get_capabilities()
        print(layers[0]["identifier"])
    """
    response = get(url or CAPABILITIES_URL, {}, "application/xml",
                   **kwargs)
    content = response.content
    return _parse_capabilities(content)


def _parse_capabilities(xml_bytes):
    """Parse WMTS capabilities XML into layer dicts (testable)."""
    root = ET.fromstring(xml_bytes)

    def local(tag):
        return tag.rsplit("}", 1)[-1]

    layers = []
    for elem in root.iter():
        if local(elem.tag) != "Layer":
            continue
        identifier = title = None
        formats = []
        for child in elem.iter():
            name = local(child.tag)
            if name == "Identifier" and identifier is None:
                identifier = (child.text or "").strip()
            elif name == "Title" and title is None:
                title = (child.text or "").strip()
            elif name == "Format" and child.text:
                formats.append(child.text.strip())
        if identifier:
            layers.append({"identifier": identifier,
                           "title": title or "",
                           "formats": formats})
    return layers


def list_layers(search=None, url=None, **kwargs):
    """
    List GIBS layer identifiers, optionally filtered by text.

    :param search: [string or None] Case-insensitive substring
        matched against identifier and title, e.g. ``"AIRS"``.
    :param url: [string or None] Capabilities URL override.
    :return: [list] Layer identifier strings.

    Usage::

        names = gibs.list_layers(search="temperature")
    """
    layers = get_capabilities(url=url, **kwargs)
    if search is None:
        return [layer["identifier"] for layer in layers]
    needle = str(search).lower()
    return [layer["identifier"] for layer in layers
            if needle in layer["identifier"].lower()
            or needle in layer["title"].lower()]


def fetch_tiles_for_bbox(layer, bbox, tilematrix, date, format="png",
                         tilematrixset="EPSG4326_2km",
                         max_workers=8, **kwargs):
    """
    Fetch every tile covering a bounding box, concurrently.

    :param layer: [string] GIBS layer identifier.
    :param bbox: [tuple] ``(lon_min, lat_min, lon_max, lat_max)``.
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :param date: [date string] format YYYY-MM-DD.
    :param format: [string] png/jpeg formats
    :param tilematrixset: [string] WMTS TileMatrixSet name.
    :param max_workers: [integer] Download threads.
    :return: [list] Dicts with ``tilecol``, ``tilerow``, ``bounds``
        and ``response`` keys, in row-major order. Use
        :func:`stitch_tiles` to mosaic them into one image.

    Usage::

        tiles = gibs.fetch_tiles_for_bbox(
            "AIRS_L2_Surface_Air_Temperature_Day",
            (76.0, 21.0, 78.0, 23.0), 3, "2011-10-08")
    """
    coords = tiles_for_bbox(bbox, tilematrix)

    def _one(pair):
        col, row = pair
        resp = get_tile(layer, tilematrix, col, row, date,
                        format=format, tilematrixset=tilematrixset,
                        **kwargs)
        return {"tilecol": col, "tilerow": row,
                "bounds": tile_bounds(col, row, tilematrix),
                "response": resp}

    return fetch_concurrently(_one, coords, max_workers=max_workers)


def save_tile(response, path):
    """
    Write a streamed tile response to a file.

    :param response: ``requests.Response`` from :func:`get_tile`
        or any :mod:`pyearthdata.airs` function.
    :param path: [string or path-like] Output file path. Parent
        directories are created.
    :return: [pathlib.Path] The written file path.

    Usage::

        gibs.save_tile(response, "tile.png")
    """
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Tiles are small; reading content handles both streamed and
    # cached responses without depending on the raw stream state.
    dest.write_bytes(response.content)
    return dest


def stitch_tiles(tiles):
    """
    Mosaic bbox tiles into a single image (needs Pillow).

    Requires the ``image`` extra:
    ``pip install PyEarthData[image]``.

    :param tiles: [list] Tile dicts from
        :func:`fetch_tiles_for_bbox` (responses are read in full).
    :return: ``PIL.Image.Image`` mosaic in row-major tile order.

    Usage::

        image = gibs.stitch_tiles(tiles)
        image.save("mosaic.png")
    """
    try:
        from PIL import Image
    except ImportError as exc:
        raise ImportError(
            "stitch_tiles() needs Pillow. Install it with "
            "pip install PyEarthData[image]") from exc
    import io
    if not tiles:
        raise ValueError("tiles must not be empty")
    cols = sorted({t["tilecol"] for t in tiles})
    rows = sorted({t["tilerow"] for t in tiles})
    by_pos = {(t["tilecol"], t["tilerow"]): t for t in tiles}
    images = {}
    width = height = None
    for pos, tile in by_pos.items():
        data = tile["response"].content
        img = Image.open(io.BytesIO(data)).convert("RGBA")
        images[pos] = img
        width, height = img.size
    mosaic = Image.new("RGBA", (width * len(cols), height * len(rows)))
    for r_i, row in enumerate(rows):
        for c_i, col in enumerate(cols):
            img = images.get((col, row))
            if img is not None:
                mosaic.paste(img, (c_i * width, r_i * height))
    return mosaic


# Re-exported tile maths (implemented in pyearthdata.utils).
__all__ = [
    "CAPABILITIES_URL",
    "fetch_tiles_for_bbox",
    "get_capabilities",
    "get_tile",
    "latlon_to_tile",
    "list_layers",
    "save_tile",
    "stitch_tiles",
    "tile_bounds",
    "tiles_for_bbox",
]
