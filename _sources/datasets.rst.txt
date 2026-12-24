.. _datasets:

Datasets
========

What each module fetches, from where, and what it needs.

.. list-table::
   :header-rows: 1
   :widths: 14 26 26 14 20

   * - Module
     - Source
     - Data
     - Auth
     - Returns
   * - ``openmeteo``
     - Open-Meteo (forecast models, ERA5 archive, CAMS)
     - Point forecast (16 days), ERA5 history (1940-), air quality
     - None (non-commercial)
     - JSON dict, DataFrame
   * - ``power``
     - NASA POWER (CERES/MERRA2)
     - Point and regional solar/meteorology, daily/hourly/monthly
     - None
     - JSON dict, DataFrame
   * - ``airs``
     - NASA GIBS WMTS (AIRS on Aqua)
     - Humidity, CO, dust, OLR, precipitation, SO2, temperature tiles
     - None
     - Image tile (Response)
   * - ``gibs``
     - NASA GIBS WMTS (all layers)
     - Any GIBS imagery layer, single tile or bounding box
     - None
     - Image tiles, mosaic
   * - ``earthdata``
     - NASA CMR / CMR-STAC (EOSDIS DAACs)
     - Dataset discovery, granule search and download
     - Token to download
     - JSON dict, files
   * - ``era5``
     - Copernicus CDS (ERA5, ERA5-Land)
     - Gridded reanalysis, single/pressure levels, NetCDF/GRIB
     - CDS API key + ``[cds]``
     - NetCDF/GRIB file, xarray
   * - ``ocean``
     - NASA Earthdata OBPG (MODIS-Aqua L3m via CMR)
     - Ocean measures (chlor_a, Kd_490, POC/PIC, PAR, FLH, Rrs, IOP, SST), daily/8-day/monthly, 4 km
     - Token to download + ``[xarray]``
     - xarray Dataset, DataFrame

Notes
-----

- Open-Meteo free use is non-commercial; see the Open-Meteo terms
  for commercial use.
- POWER asks bulk downloaders to request one point per 0.5 degree
  grid cell; the shared cache (``PYEARTHDATA_CACHE_DIR``) helps
  avoid repeat requests for the same cell.
- Earthdata search is open; only granule download needs a token.
- ERA5 requests are queued by CDS and can take minutes to hours
  for large areas. ``era5.build_request`` validates first so bad
  requests fail locally.
