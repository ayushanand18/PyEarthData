.. _earthdata:

Earthdata Module
================

Search the NASA Common Metadata Repository (CMR), the catalogue
behind Earthdata Search, and download granule files. Searching
needs no account; downloading needs an Earthdata Login token in
the ``EARTHDATA_TOKEN`` environment variable.

.. py:module:: pyearthdata.earthdata

.. autofunction:: search_collections
.. autofunction:: search_granules
.. autofunction:: search_granules_all
.. autofunction:: granule_urls
.. autofunction:: stac_search
.. autofunction:: get_token
.. autofunction:: download_urls
.. autofunction:: download_granules
.. autodata:: CMR_URL
.. autodata:: STAC_URL
