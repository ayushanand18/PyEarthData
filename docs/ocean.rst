.. _ocean:

Ocean Colour Module
===================

MODIS-Aqua Level-3 mapped ocean products (OBPG, 4 km SMI) for
quantitative ocean-colour analysis of any region, period and
measure — chlorophyll-a, diffuse attenuation, particulate carbon,
PAR, fluorescence, reflectance, inherent optical properties and
sea-surface temperature (see ``PRODUCTS``). Every number comes
from the NetCDF values, never from GIBS tile colours. NetCDF
helpers need the ``xarray`` extra, time-series helpers need
``dataframe``, and plotting helpers need ``plot``.

.. py:module:: pyearthdata.ocean

.. autofunction:: list_products
.. autofunction:: product_info
.. autofunction:: search_product
.. autofunction:: product_urls
.. autofunction:: search_product_urls
.. autofunction:: search_chlorophyll
.. autofunction:: chlorophyll_urls
.. autofunction:: search_chlorophyll_urls
.. autofunction:: plan_download
.. autofunction:: summarize_download
.. autofunction:: open_ocean
.. autofunction:: open_chlorophyll
.. autofunction:: subset_bbox
.. autofunction:: bbox_crosses_antimeridian
.. autofunction:: region_timeseries
.. autofunction:: climatology_anomaly
.. autofunction:: difference_series
.. autofunction:: bloom_metrics
.. autofunction:: bloom_extent
.. autofunction:: plot_anomaly_series
.. autofunction:: plot_chlorophyll_map
.. autofunction:: plot_map
.. autoclass:: Product
.. autodata:: PRODUCTS
.. autodata:: COLLECTION_SHORT_NAME
.. autodata:: COLLECTION_VERSION
.. autodata:: COLLECTION_VERSION_LABEL
.. autodata:: VARIABLE
.. autodata:: UNITS
.. autodata:: SPATIAL_RESOLUTION
