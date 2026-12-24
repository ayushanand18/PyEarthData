.. _gibs:

GIBS Module
===========

Get Data from any layer served by NASA's Global Imagery Browse
Services (GIBS) WMTS endpoint. Use the AIRS module for the curated
AIRS layer shortcuts; use this module for every other GIBS layer
and for bounding-box downloads.

.. py:module:: pyearthdata.gibs

.. autofunction:: get_tile
.. autofunction:: get_capabilities
.. autofunction:: list_layers
.. autofunction:: fetch_tiles_for_bbox
.. autofunction:: save_tile
.. autofunction:: stitch_tiles
.. autofunction:: latlon_to_tile
.. autofunction:: tile_bounds
.. autofunction:: tiles_for_bbox
.. autodata:: CAPABILITIES_URL
