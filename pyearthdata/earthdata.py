"""
Earthdata module: NASA CMR/STAC discovery and granule download

Searches the NASA Common Metadata Repository (CMR), the catalogue
behind Earthdata Search. Searching needs no account. Downloading
granule files needs an Earthdata Login token: set the
``EARTHDATA_TOKEN`` environment variable (or pass ``token=``).

Use :func:`search_collections` to find datasets,
:func:`search_granules` to find files inside one dataset, and
:func:`download_urls` to fetch them concurrently.
"""

import os
from pathlib import Path
from urllib.parse import urlparse

from .utils import (fetch_concurrently, format_date, get,
                    get_json, validate_bbox, validate_date_range)

CMR_URL = "https://cmr.earthdata.nasa.gov/search"
STAC_URL = "https://cmr.earthdata.nasa.gov/stac"


def _temporal_range(start, end):
    """CMR temporal filter string, or None."""
    if start is None and end is None:
        return None
    if start is None or end is None:
        raise ValueError("start and end must be given together")
    first, last = validate_date_range(start, end)
    return (f"{format_date(first)}T00:00:00Z,"
            f"{format_date(last)}T23:59:59Z")


def _bbox_param(bbox):
    if bbox is None:
        return None
    lon_min, lat_min, lon_max, lat_max = validate_bbox(bbox)
    return f"{lon_min},{lat_min},{lon_max},{lat_max}"


def search_collections(keyword=None, short_name=None, provider=None,
                       temporal=None, bbox=None, page_size=20,
                       page_num=1, **kwargs):
    """
    Search NASA datasets (collections) in the CMR catalogue.

    :param keyword: [string or None] Free-text keyword.
    :param short_name: [string or None] Dataset short name, e.g.
        ``"MOD11A1"``.
    :param provider: [string or None] DAAC provider, e.g.
        ``"LPDAAC"``.
    :param temporal: [tuple or None] ``(start, end)`` dates limiting
        dataset coverage.
    :param bbox: [tuple or None] ``(lon_min, lat_min, lon_max,
        lat_max)`` spatial filter.
    :param page_size: [integer] Results per page (max 2000).
    :param page_num: [integer] Page number, starting at 1.
    :return: [dict] Parsed CMR JSON: ``hits`` plus ``feed.entry``
        list of collection records.

    Usage::

        res = earthdata.search_collections(keyword="MODIS temperature")
        print(res["hits"], res["feed"]["entry"][0]["title"])
    """
    args = {"page_size": int(page_size), "page_num": int(page_num)}
    if keyword:
        args["keyword"] = keyword
    if short_name:
        args["short_name"] = short_name
    if provider:
        args["provider"] = provider
    span = _temporal_range(*(temporal or (None, None)))
    if span:
        args["temporal"] = span
    box = _bbox_param(bbox)
    if box:
        args["bounding_box"] = box
    return get_json(f"{CMR_URL}/collections.json", args, **kwargs)


def search_granules(short_name=None, collection_concept_id=None,
                    start=None, end=None, bbox=None, page_size=20,
                    page_num=1, **kwargs):
    """
    Search data files (granules) inside one NASA dataset.

    At least one of ``short_name`` or ``collection_concept_id`` is
    required; the CMR rejects unfiltered granule searches.

    :param short_name: [string or None] Dataset short name.
    :param collection_concept_id: [string or None] CMR collection
        concept ID, e.g. from :func:`search_collections`.
    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param bbox: [tuple or None] ``(lon_min, lat_min, lon_max,
        lat_max)`` spatial filter.
    :param page_size: [integer] Results per page.
    :param page_num: [integer] Page number, starting at 1.
    :return: [dict] Parsed CMR JSON with ``feed.entry`` granules.
        Each entry carries download ``links``.

    Usage::

        res = earthdata.search_granules(
            short_name="MOD11A1", start="2020-01-01",
            end="2020-01-05", bbox=(76.0, 21.0, 78.0, 23.0))
        urls = earthdata.granule_urls(res)
    """
    if not short_name and not collection_concept_id:
        raise ValueError(
            "search_granules needs short_name or "
            "collection_concept_id; unfiltered granule searches "
            "are rejected by the CMR")
    args = {"page_size": int(page_size), "page_num": int(page_num)}
    if short_name:
        args["short_name"] = short_name
    if collection_concept_id:
        args["collection_concept_id"] = collection_concept_id
    span = _temporal_range(start, end)
    if span:
        args["temporal"] = span
    box = _bbox_param(bbox)
    if box:
        args["bounding_box"] = box
    return get_json(f"{CMR_URL}/granules.json", args, **kwargs)


def search_granules_all(short_name=None, collection_concept_id=None,
                        start=None, end=None, bbox=None, page_size=100,
                        max_pages=None, **kwargs):
    """
    Search granules across every CMR page until ``hits`` is reached.

    :func:`search_granules` returns a single page (20 by default).
    Baseline studies need hundreds of granules, so this helper loops
    ``page_num`` until all ``hits`` are collected, de-duplicating
    entries by ``id`` (falling back to ``title``). The return shape
    matches :func:`search_granules` so :func:`granule_urls` works
    unchanged.

    :param short_name: [string or None] Dataset short name.
    :param collection_concept_id: [string or None] CMR collection
        concept ID.
    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param bbox: [tuple or None] ``(lon_min, lat_min, lon_max,
        lat_max)`` spatial filter.
    :param page_size: [integer] Results per page (CMR max 2000).
    :param max_pages: [integer or None] Safety cap on pages fetched.
        ``None`` follows ``hits`` (or the first short page, when the
        CMR body carries no ``hits`` — the live CMR puts the count in
        the ``CMR-Hits`` response header, which ``get_json`` drops)
        to completion.
    :return: [dict] Merged CMR JSON: ``hits`` plus ``feed.entry``
        with every page's granules in search order.

    Usage::

        res = earthdata.search_granules_all(
            short_name="MODISA_L3m_CHL", start="2020-08-01",
            end="2020-08-31")
        urls = earthdata.granule_urls(res)
    """
    if not short_name and not collection_concept_id:
        raise ValueError(
            "search_granules_all needs short_name or "
            "collection_concept_id; unfiltered granule searches "
            "are rejected by the CMR")
    page_size = int(page_size)
    entries = []
    seen = set()
    hits = None
    page_num = 1
    while True:
        page = search_granules(
            short_name=short_name,
            collection_concept_id=collection_concept_id,
            start=start, end=end, bbox=bbox,
            page_size=page_size, page_num=page_num, **kwargs)
        if hits is None and page.get("hits") is not None:
            try:
                hits = int(page["hits"])
            except (TypeError, ValueError):
                hits = None
        batch = (page.get("feed", {}) or {}).get("entry", []) or []
        for entry in batch:
            key = entry.get("id") or entry.get("title") or id(entry)
            if key not in seen:
                seen.add(key)
                entries.append(entry)
        if not batch:
            break
        if hits and len(entries) >= hits:
            break
        if len(batch) < page_size:
            break
        page_num += 1
        if max_pages is not None and page_num > int(max_pages):
            break
    return {"hits": hits if hits is not None else len(entries),
            "feed": {"entry": entries}}


def granule_urls(search_result):
    """
    Extract downloadable ``https`` URLs from a granule search.

    :param search_result: [dict] Result of :func:`search_granules`.
    :return: [list] Download URLs in search order, duplicates removed.

    Usage::

        urls = earthdata.granule_urls(result)
    """
    entries = (search_result or {}).get("feed", {}).get("entry", [])
    urls, seen = [], set()
    for entry in entries:
        for link in entry.get("links", []):
            href = link.get("href", "")
            if href.startswith("https://") and href not in seen:
                # CMR links mix browse/metadata with data; data
                # links are marked inherited or carry a file title.
                rel = link.get("rel", "")
                if "data#" in rel or link.get("inherited"):
                    seen.add(href)
                    urls.append(href)
    return urls


def stac_search(collections=None, bbox=None, start=None, end=None,
                limit=20, provider="LPCLOUD", **kwargs):
    """
    Search the CMR SpatioTemporal Asset Catalog (STAC) API.

    :param collections: [list or None] STAC collection IDs.
    :param bbox: [list or None] ``[lon_min, lat_min, lon_max,
        lat_max]``.
    :param start: Start date (YYYY-MM-DD or ``datetime.date``).
    :param end: End date (YYYY-MM-DD or ``datetime.date``).
    :param limit: [integer] Maximum features to return.
    :param provider: [string] CMR STAC provider catalogue, e.g.
        ``"LPCLOUD"`` (default), ``"ORNL_CLOUD"``, ``"POCLOUD"``.
    :return: [dict] STAC FeatureCollection JSON.

    Usage::

        fc = earthdata.stac_search(
            collections=["hlss30"], bbox=[76, 21, 78, 23],
            start="2020-01-01", end="2020-02-01")
    """
    query = {"limit": int(limit)}
    if collections:
        query["collections"] = list(collections)
    if bbox is not None:
        validate_bbox(tuple(bbox))
        query["bbox"] = list(bbox)
    if start is not None or end is not None:
        if start is None or end is None:
            raise ValueError("start and end must be given together")
        validate_date_range(start, end)
        query["datetime"] = (
            f"{format_date(start)}T00:00:00Z/"
            f"{format_date(end)}T23:59:59Z")
    # CMR-STAC search is a POST with a JSON body; reuse the shared
    # client session so retries/timeouts still apply.
    import requests as _requests

    from .utils import PyEarthDataError, _get_default_client
    client = _get_default_client()
    try:
        out = client.session.post(
            f"{STAC_URL}/{provider}/search", json=query,
            timeout=client.timeout)
        out.raise_for_status()
        return out.json()
    except _requests.RequestException as exc:
        raise PyEarthDataError(str(exc)) from exc
    except ValueError as exc:
        raise PyEarthDataError(
            f"Invalid JSON from CMR-STAC: {exc}") from exc


def get_token(token=None):
    """
    Resolve an Earthdata download token.

    :param token: [string or None] Explicit token. When ``None``,
        the ``EARTHDATA_TOKEN`` environment variable is used.
    :return: [string or None] The token, or ``None`` if unset.
        Searching works without a token; downloading does not.
    """
    return token or os.environ.get("EARTHDATA_TOKEN") or None


def download_urls(urls, dest_dir=".", token=None, max_workers=4,
                  **kwargs):
    """
    Download granule files concurrently into a directory.

    Existing files are skipped, so re-running resumes an
    interrupted batch. Filenames come from the URL path.

    :param urls: [list] Download URLs, e.g. from
        :func:`granule_urls`.
    :param dest_dir: [string or path-like] Output directory.
    :param token: [string or None] Earthdata token. Defaults to
        the ``EARTHDATA_TOKEN`` environment variable.
    :param max_workers: [integer] Download threads.
    :return: [list] Written (or existing) file paths, in URL order.
    :raises ValueError: If no token is available.

    Usage::

        paths = earthdata.download_urls(urls, "data/")
    """
    resolved = get_token(token)
    if not resolved:
        raise ValueError(
            "Downloading needs an Earthdata token. Set the "
            "EARTHDATA_TOKEN environment variable or pass token=.")
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    headers = {"Authorization": f"Bearer {resolved}"}

    def _one(url):
        name = Path(urlparse(url).path).name or "granule"
        target = dest / name
        if target.exists() and target.stat().st_size > 0:
            return target
        resp = get(url, {}, None, headers=headers, **kwargs)
        # Stream to disk in chunks so a large L3m granule (tens of
        # MB) is never held fully in memory alongside its siblings.
        # Responses without iter_content (test doubles) fall back to
        # the in-memory body.
        iter_content = getattr(resp, "iter_content", None)
        if callable(iter_content):
            with open(target, "wb") as fh:
                for chunk in iter_content(chunk_size=8192):
                    if chunk:
                        fh.write(chunk)
        else:
            target.write_bytes(resp.content)
        return target

    return fetch_concurrently(_one, list(urls),
                              max_workers=max_workers)


#: Backwards-friendly alias.
download_granules = download_urls

__all__ = [
    "CMR_URL",
    "STAC_URL",
    "download_granules",
    "download_urls",
    "get_token",
    "granule_urls",
    "search_collections",
    "search_granules",
    "search_granules_all",
    "stac_search",
]
