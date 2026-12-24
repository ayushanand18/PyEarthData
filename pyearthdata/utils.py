"""
Utility Functions for PyEarthData package

Shared HTTP client, validation helpers and WMTS tile maths used by
every data module. The public helpers in this module are:

* ``get`` -- backwards-compatible GET returning a ``requests.Response``
* ``Client`` -- reusable client with pooling, retries and disk cache
* ``PyEarthDataError`` -- single exception type for failed requests
* ``latlon_to_tile``, ``tile_bounds``, ``tiles_for_bbox`` -- tile maths
* ``parse_date``, ``format_date`` -- date normalisation helpers
"""
import hashlib
import json
import math
import os
import threading
from datetime import date, datetime
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter

try:
    from urllib3.util.retry import Retry
except ImportError:  # pragma: no cover - urllib3 is a requests dependency
    Retry = None

__airs_base_url__ = "https://map1.vis.earthdata.nasa.gov/wmts-geo/wmts.cgi"
__gibs_base_url__ = __airs_base_url__

_DEFAULT_TIMEOUT = (10, 60)
_RETRY_STATUSES = (429, 500, 502, 503, 504)


class PyEarthDataError(Exception):
    """Raised when a remote data request fails.

    Wraps ``requests`` exceptions so callers only need to catch one
    exception type regardless of the upstream service.
    """


def _default_cache_dir():
    base = os.environ.get("PYEARTHDATA_CACHE_DIR")
    if base:
        return Path(base)
    xdg = os.environ.get("XDG_CACHE_HOME")
    root = Path(xdg) if xdg else Path.home() / ".cache"
    return root / "pyearthdata"


def _cache_key(url, params):
    items = sorted((params or {}).items(), key=lambda kv: str(kv[0]))
    raw = url + "?" + "&".join(f"{k}={v}" for k, v in items)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class Client:
    """Reusable HTTP client with pooling, retries and optional cache.

    :param cache_dir: [path-like or None] Directory for the on-disk
        response cache. ``None`` disables caching. Use
        ``Client(cache_dir="~/.cache/pyearthdata")`` or set the
        ``PYEARTHDATA_CACHE_DIR`` environment variable and call
        :func:`get` to enable caching without code changes.
    :param timeout: [tuple] ``(connect, read)`` timeout in seconds.
    :param max_retries: [integer] Retries on 429/5xx responses.
        ``urllib3`` honours the ``Retry-After`` header when present.

    Usage::

        client = Client(cache_dir=".cache")
        response = client.get("https://example.org", {"a": "1"})
        data = client.get_json("https://example.org", {"a": "1"})
    """

    def __init__(self, cache_dir=None, timeout=_DEFAULT_TIMEOUT,
                 max_retries=3):
        self.timeout = timeout
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self._local = threading.local()
        self._max_retries = max_retries
        self._session = self._make_session(max_retries)

    def _make_session(self, max_retries):
        session = requests.Session()
        if Retry is not None:
            retry = Retry(
                total=max_retries,
                backoff_factor=0.5,
                status_forcelist=list(_RETRY_STATUSES),
                allowed_methods=["GET", "HEAD"],
                respect_retry_after_header=True,
            )
            adapter = HTTPAdapter(max_retries=retry, pool_connections=10,
                                  pool_maxsize=10)
        else:  # pragma: no cover
            adapter = HTTPAdapter(pool_connections=10, pool_maxsize=10)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update({"User-Agent": "PyEarthData"})
        return session

    @property
    def session(self):
        """The underlying ``requests.Session`` (connection pooled)."""
        return self._session

    def _cache_path(self, url, params):
        return self.cache_dir / (_cache_key(url, params) + ".bin")

    def _meta_path(self, url, params):
        return self.cache_dir / (_cache_key(url, params) + ".json")

    def get(self, url, params=None, timeout=None, use_cache=True,
            **kwargs):
        """GET ``url`` and return a ``requests.Response``.

        :param url: [string] Request URL.
        :param params: [dict or None] Query parameters.
        :param timeout: [tuple or None] Override the client timeout.
        :param use_cache: [bool] Read/write the disk cache when a
            ``cache_dir`` is configured.
        :return: ``requests.Response`` with streamed content.
        :raises PyEarthDataError: On HTTP or connection failure.
        """
        cache_file = meta_file = None
        if use_cache and self.cache_dir is not None:
            cache_file = self._cache_path(url, params)
            meta_file = self._meta_path(url, params)
            if cache_file.exists() and meta_file.exists():
                try:
                    meta = json.loads(meta_file.read_text())
                    cached = requests.Response()
                    cached.status_code = meta.get("status_code", 200)
                    cached.headers.update(meta.get("headers", {}))
                    cached._content = cache_file.read_bytes()
                    cached.url = url
                    return cached
                except (ValueError, OSError):
                    pass  # fall through to a live request
        try:
            out = self._session.get(
                url, params=params, stream=True,
                timeout=timeout or self.timeout, **kwargs)
            out.raise_for_status()
        except requests.RequestException as exc:
            raise PyEarthDataError(str(exc)) from exc
        if cache_file is not None:
            try:
                content = out.content
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                cache_file.write_bytes(content)
                meta_file.write_text(json.dumps({
                    "status_code": out.status_code,
                    "headers": dict(out.headers),
                    "url": url,
                }))
                out._content = content
            except OSError:
                pass  # caching is best-effort, never fail the request
        return out

    def get_json(self, url, params=None, **kwargs):
        """GET ``url`` and return the parsed JSON body as a dict.

        :param url: [string] Request URL.
        :param params: [dict or None] Query parameters.
        :return: [dict] Parsed JSON response.
        :raises PyEarthDataError: On HTTP failure or invalid JSON.
        """
        out = self.get(url, params=params, **kwargs)
        try:
            return out.json()
        except ValueError as exc:
            raise PyEarthDataError(
                f"Invalid JSON from {url}: {exc}") from exc

    def clear_cache(self):
        """Delete every cached response. No-op without a cache dir."""
        if self.cache_dir is None or not self.cache_dir.exists():
            return
        for path in self.cache_dir.glob("*"):
            try:
                path.unlink()
            except OSError:
                pass


_default_client = None
_default_lock = threading.Lock()


def _get_default_client():
    global _default_client
    if _default_client is None:
        with _default_lock:
            if _default_client is None:
                env_dir = os.environ.get("PYEARTHDATA_CACHE_DIR")
                _default_client = Client(cache_dir=env_dir or None)
    return _default_client


def get(url, args, ctype=None, **kwargs):
    """Return the response for a GET request (backwards compatible).

    Thin wrapper over :class:`Client` kept so existing code such as
    ``from pyearthdata.utils import get`` keeps working unchanged.
    New code should prefer ``Client`` for explicit timeout/cache
    control.

    :param url: [string] Request URL.
    :param args: [dict] Query parameters.
    :param ctype: [string or None] Expected content type. Kept for
        backwards compatibility; the value is not enforced.
    :param timeout: [tuple] ``(connect, read)`` timeout in seconds.
    :param use_cache: [bool] Use the disk cache when configured via
        the ``PYEARTHDATA_CACHE_DIR`` environment variable.
    :return: ``requests.Response`` (streamed).
    :raises PyEarthDataError: On HTTP or connection failure.

    Usage::

        response = get("https://example.org", {"a": "1"}, "image/png")
    """
    timeout = kwargs.pop("timeout", None)
    use_cache = kwargs.pop("use_cache", True)
    return _get_default_client().get(
        url, params=args, timeout=timeout, use_cache=use_cache, **kwargs)


def get_json(url, args=None, **kwargs):
    """GET ``url`` and return parsed JSON. See :meth:`Client.get_json`.

    :param url: [string] Request URL.
    :param args: [dict or None] Query parameters.
    :return: [dict] Parsed JSON response.
    """
    return _get_default_client().get_json(url, params=args, **kwargs)


# -- Validation and date helpers -------------------------------------

def validate_lat_lon(latitude, longitude):
    """Validate a latitude/longitude pair.

    :param latitude: [float] Latitude in degrees, -90 to 90.
    :param longitude: [float] Longitude in degrees, -180 to 180.
    :raises ValueError: If either value is out of range.
    """
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"latitude/longitude must be numbers, got "
            f"{latitude!r}, {longitude!r}") from exc
    if not -90.0 <= lat <= 90.0:
        raise ValueError(f"latitude {lat} out of range [-90, 90]")
    if not -180.0 <= lon <= 180.0:
        raise ValueError(f"longitude {lon} out of range [-180, 180]")


def validate_bbox(bbox):
    """Validate a ``(lon_min, lat_min, lon_max, lat_max)`` bounding box.

    :param bbox: [tuple] Bounding box in degrees.
    :return: [tuple] The box as floats ``(lon_min, lat_min, lon_max, lat_max)``.
    :raises ValueError: If the box is malformed or inverted.
    """
    try:
        lon_min, lat_min, lon_max, lat_max = [float(v) for v in bbox]
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "bbox must be (lon_min, lat_min, lon_max, lat_max), "
            f"got {bbox!r}") from exc
    validate_lat_lon(lat_min, lon_min)
    validate_lat_lon(lat_max, lon_max)
    if lon_min > lon_max or lat_min > lat_max:
        raise ValueError(f"Inverted bounding box: {bbox!r}")
    return (lon_min, lat_min, lon_max, lat_max)


def parse_date(value):
    """Parse a date from a string, ``date`` or ``datetime``.

    :param value: [string, date or datetime] ``YYYY-MM-DD``,
        ``YYYYMMDD``, a ``datetime.date`` or ``datetime.datetime``.
    :return: [datetime.date] The parsed date.
    :raises ValueError: If the value cannot be parsed.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, int):
        text = str(value)
        try:
            return datetime.strptime(text, "%Y%m%d").date()
        except ValueError as exc:
            raise ValueError(
                f"Cannot parse date from {value!r}; "
                "expected YYYYMMDD") from exc
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"Cannot parse date from {value!r}; expected YYYY-MM-DD")


def format_date(value, fmt="%Y-%m-%d"):
    """Format a date-like value. See :func:`parse_date` for inputs.

    :param value: [string, date or datetime] Date to format.
    :param fmt: [string] ``strftime`` format string.
    :return: [string] Formatted date.
    """
    return parse_date(value).strftime(fmt)


def validate_date_range(start, end):
    """Validate that ``start`` is not after ``end``.

    :param start: Start date (any :func:`parse_date` input).
    :param end: End date (any :func:`parse_date` input).
    :return: [tuple] ``(start, end)`` as ``datetime.date`` objects.
    :raises ValueError: If ``start`` is after ``end``.
    """
    first = parse_date(start)
    last = parse_date(end)
    if first > last:
        raise ValueError(f"start {first} is after end {last}")
    return first, last


# -- WMTS tile maths (EPSG:4326) --------------------------------------
# The GIBS geographic tiling scheme splits the world into
# 2**(z+1) columns and 2**z rows at TileMatrix ``z``, so each tile
# spans 180 / 2**z degrees in both directions.

def latlon_to_tile(latitude, longitude, tilematrix):
    """Convert a lat/lon point to a WMTS TileCol/TileRow pair.

    :param latitude: [float] Latitude in degrees, -90 to 90.
    :param longitude: [float] Longitude in degrees, -180 to 180.
    :param tilematrix: [integer] WMTS TileMatrix (zoom), 0 or higher.
    :return: [tuple] ``(tilecol, tilerow)`` integers.
    :raises ValueError: On out-of-range coordinates or zoom.

    Usage::

        tilecol, tilerow = latlon_to_tile(22.0, 77.0, 3)
    """
    validate_lat_lon(latitude, longitude)
    try:
        z = int(tilematrix)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"tilematrix must be an integer, got {tilematrix!r}") from exc
    if z < 0:
        raise ValueError(f"tilematrix must be >= 0, got {z}")
    n_col = 2 ** (z + 1)
    n_row = 2 ** z
    col = int(math.floor((float(longitude) + 180.0) / 360.0 * n_col))
    row = int(math.floor((90.0 - float(latitude)) / 180.0 * n_row))
    col = min(max(col, 0), n_col - 1)
    row = min(max(row, 0), n_row - 1)
    return col, row


def tile_bounds(tilecol, tilerow, tilematrix):
    """Return the geographic bounds of one WMTS tile.

    :param tilecol: [integer] Tile column.
    :param tilerow: [integer] Tile row.
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :return: [tuple] ``(lon_min, lat_min, lon_max, lat_max)`` degrees.
    """
    z = int(tilematrix)
    n_col = 2 ** (z + 1)
    n_row = 2 ** z
    lon_min = -180.0 + float(tilecol) * 360.0 / n_col
    lon_max = -180.0 + float(tilecol + 1) * 360.0 / n_col
    lat_max = 90.0 - float(tilerow) * 180.0 / n_row
    lat_min = 90.0 - float(tilerow + 1) * 180.0 / n_row
    return (lon_min, lat_min, lon_max, lat_max)


def tiles_for_bbox(bbox, tilematrix):
    """List every tile covering a bounding box.

    :param bbox: [tuple] ``(lon_min, lat_min, lon_max, lat_max)``.
    :param tilematrix: [integer] WMTS TileMatrix (zoom).
    :return: [list] ``[(tilecol, tilerow), ...]`` in row-major order.

    Usage::

        tiles = tiles_for_bbox((76.0, 21.0, 78.0, 23.0), 3)
    """
    lon_min, lat_min, lon_max, lat_max = validate_bbox(bbox)
    col_min, row_max = latlon_to_tile(lat_min, lon_min, tilematrix)
    col_max, row_min = latlon_to_tile(lat_max, lon_max, tilematrix)
    # latlon_to_tile clamps the far edge into the last tile, which is
    # exactly what coverage needs; rows run north to south.
    tiles = []
    for row in range(row_min, row_max + 1):
        for col in range(col_min, col_max + 1):
            tiles.append((col, row))
    return tiles


def fetch_concurrently(func, items, max_workers=8):
    """Run ``func(item)`` for each item in a thread pool.

    Order of results matches ``items``. Uses only the standard
    library so concurrent tile/granule downloads need no extra
    dependency.

    :param func: [callable] Function applied to each item.
    :param items: [iterable] Inputs.
    :param max_workers: [integer] Maximum worker threads.
    :return: [list] Results in input order.
    """
    from concurrent.futures import ThreadPoolExecutor
    items = list(items)
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(pool.map(func, items))


__all__ = [
    "Client",
    "PyEarthDataError",
    "fetch_concurrently",
    "format_date",
    "get",
    "get_json",
    "latlon_to_tile",
    "parse_date",
    "tile_bounds",
    "tiles_for_bbox",
    "validate_bbox",
    "validate_date_range",
    "validate_lat_lon",
]

