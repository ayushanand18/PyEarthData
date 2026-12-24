# Changelog

1.1.0
------------------
+ core: shared HTTP client with pooling, retries (429/5xx,
  `Retry-After`) and optional disk cache (`PYEARTHDATA_CACHE_DIR`);
+ new `openmeteo` module: forecast, ERA5 historical and air-quality
  point series exportable to a Pandas DataFrame
+ new `gibs` module: any GIBS WMTS layer, GetCapabilities discovery,
  lat/lon tile maths, concurrent bounding-box fetch and stitching
+ new `earthdata` module: CMR collection/granule search, STAC
  search and concurrent granule download
+ new `era5` module: validated CDS request builder, download via
  `cdsapi` (extra), `open_dataset` via xarray (extra)
+ `power`: generalised `point`/`region` over daily/hourly/monthly
  with the full parameter vocabulary; `get_temp` kept as a
  deprecated alias; added exportable to Pandas DataFrame
+ `airs`: deduplicated onto one tile fetcher; `format` argument is
  honoured; invalid layers fail locally with valid choices listed
+ packaging: PEP 621, Python 3.10+, extras; core stays minimal deps
  only. Tests replay pytest-vcr cassettes; docs gate checks every
  public symbol is documented

1.0.0 (06-12-2022)
------------------
+ updated documentation, renamed package
+ updated all modules
+ setup automated workflows

0.2.0 (31-08-2022)
------------------
+ added `power` module to fetch surface temperature data directly from 
NASA POWER (Prediction of Worldwide Energy Resources).

0.1.0 (20-08-2022)
------------------
+ added `airs` module to fetch surface and atmospheric data directly from AIRS
aboard NASA's Aqua Satellite.
+ finished updating all functions to `airs` module.

0.0.1 (14-08-2022)
------------------
+ created the package.
+ creating setup files.
