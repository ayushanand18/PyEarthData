.. _guide:

User Guide
==========

Point time series (no API key)
------------------------------

The fastest path to data is a point query. Open-Meteo covers
forecast and ERA5 history; NASA POWER covers solar and
meteorology parameters on daily, hourly and monthly scales.

.. code-block:: python

   from pyearthdata import openmeteo, power

   # ERA5 history, 1940-present, as a DataFrame (needs [dataframe])
   res = openmeteo.historical(22.0, 77.0, "2014-12-01", "2014-12-05",
                              hourly=["temperature_2m", "precipitation"])
   frame = openmeteo.to_dataframe(res)

   # NASA POWER daily point series
   res = power.point(77, 22, "2014-12-01", "2014-12-05",
                     parameters=["T2M", "RH2M", "PRECTOTCORR"])
   frame = power.to_dataframe(res)

Satellite tiles by lat/lon
--------------------------

WMTS tile columns and rows are derived from coordinates, so
callers never hand-compute them.

.. code-block:: python

   from pyearthdata import gibs

   col, row = gibs.latlon_to_tile(22.0, 77.0, 3)
   response = gibs.get_tile("AIRS_L2_Surface_Air_Temperature_Day",
                            3, col, row, "2011-10-08")
   gibs.save_tile(response, "tile.png")

   # Whole bounding box, downloaded concurrently and mosaicked
   # (stitching needs the [image] extra)
   tiles = gibs.fetch_tiles_for_bbox(
       "AIRS_L2_Surface_Air_Temperature_Day",
       (76.0, 21.0, 78.0, 23.0), 3, "2011-10-08")
   gibs.stitch_tiles(tiles).save("mosaic.png")

   # Discover layers instead of guessing names
   print(gibs.list_layers(search="temperature")[:5])

Finding and downloading NASA files
----------------------------------

.. code-block:: python

   from pyearthdata import earthdata

   cols = earthdata.search_collections(keyword="MODIS temperature")
   granules = earthdata.search_granules(
       short_name="MOD11A1", start="2020-01-01", end="2020-01-05",
       bbox=(76.0, 21.0, 78.0, 23.0))
   urls = earthdata.granule_urls(granules)
   # Needs EARTHDATA_TOKEN set; existing files are skipped
   paths = earthdata.download_urls(urls, "data/")

ERA5 gridded downloads
----------------------

.. code-block:: python

   from pyearthdata import era5

   req = era5.build_request(
       "reanalysis-era5-single-levels",
       ["2m_temperature", "total_precipitation"],
       "2020-01-01", "2020-01-31", area=(76, 21, 78, 23))
   era5.download("reanalysis-era5-single-levels", req, "era5.nc")
   ds = era5.open_dataset("era5.nc")  # needs the [xarray] extra

Caching and retries
-------------------

Every request goes through one pooled session with retries on
429/5xx (honouring ``Retry-After``). Set ``PYEARTHDATA_CACHE_DIR``
to cache responses on disk and avoid repeat calls to rate-limited
services, or drive requests through an explicit client.

.. code-block:: python

   from pyearthdata.utils import Client

   client = Client(cache_dir=".cache", timeout=(10, 60))
   data = client.get_json("https://api.open-meteo.com/v1/forecast",
                          {"latitude": 22, "longitude": 77})
