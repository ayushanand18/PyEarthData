---
title: 'PyEarthData: grab Earth surface and atmosphere data in Python'
tags:
  - Python
  - earth science
  - remote sensing
  - climate
  - NASA
authors:
  - name: Ayush Anand
    affiliation: 1
affiliations:
  - name: Independent researcher
    index: 1
date: 24 December 2026
bibliography: paper.bib
---

# Summary

PyEarthData is a Python library that fetches Earth surface and
atmospheric data from free public services — NASA GIBS/AIRS and
POWER, Open-Meteo (including its ERA5 archive), the NASA Earthdata
Common Metadata Repository (CMR/STAC), and the Copernicus Climate
Data Store (ERA5) — and returns analysis-ready Python structures
instead of raw HTTP responses. One call takes a latitude/longitude
and a date range and returns a dictionary or pandas DataFrame;
one call takes a bounding box and returns concurrent satellite
image tiles mosaicked into a single image. The library depends
only on `requests`; pandas, xarray, CDS and imaging support are
optional extras, each imported lazily with an install hint.

# Statement of need

Earth scientists routinely spend more code on data access than on
analysis: every service has its own tiling scheme, parameter
vocabulary, date format, pagination, retry and authentication
rules. WMTS users must derive tile columns and rows from
coordinates by hand; POWER users must know parameter codes and
community names; Earthdata users must search a metadata catalogue
before they can download a file; ERA5 users must translate a date
range into the year/month/day lists the CDS API expects, and only
learn their request was invalid after a long server queue.

PyEarthData removes that per-service boilerplate. It validates
coordinates, dates, layer and variable names locally before any
network call; derives WMTS tiles from lat/lon or a bounding box;
pools connections, retries rate-limited (429/5xx) responses
honouring `Retry-After`, and optionally caches responses on disk
to protect upstream rate limits; and reshapes JSON time series
into DataFrames. Researchers who would otherwise write and debug
hundreds of lines of service-specific client code write one call,
and can move between a forecast, an ERA5 history and a satellite
tile without learning a new idiom each time.

# State of the field

General Earthdata clients such as `earthaccess` focus on NASA
archive search and download; `cdsapi` is the official thin client
for the Copernicus CDS; `openmeteo-requests` wraps one provider.
xarray, rioxarray and intake provide excellent labelled-array and
catalogue machinery once data is local, but do not fetch point
time series or WMTS tiles. PyEarthData sits in front of those
tools: it unifies the point, region, tile, search and gridded
request shapes across six services behind one validated API, and
hands results to pandas/xarray through optional converters rather
than reimplementing their functionality. Where a service already
has an official client (CDS), PyEarthData adds the validated
request builder whose absence is the common failure mode, and
delegates the transfer to that client.

# Acknowledgements

PyEarthData builds on data and services from NASA (GIBS, AIRS,
POWER, CMR), Open-Meteo, and the Copernicus Climate Change
Service (ERA5) [@hersbach2020era5; @nasa_power; @nasa_gibs;
@openmeteo; @nasa_cmr].

# References
