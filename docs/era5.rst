.. _era5:

ERA5 Module
===========

Copernicus ERA5 reanalysis via the Climate Data Store (CDS).
Downloads need the ``cds`` extra and a CDS API key configured in
``~/.cdsapirc``; request building validates locally first.

.. py:module:: pyearthdata.era5

.. autofunction:: build_request
.. autofunction:: download
.. autofunction:: open_dataset
.. autodata:: DATASETS
.. autodata:: VARIABLES
