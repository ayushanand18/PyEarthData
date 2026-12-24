.. _utils:

Utilities
=========

Shared HTTP client, validation helpers and WMTS tile maths used
by every data module. Most users only need the tile helpers and,
occasionally, a custom ``Client`` with caching enabled.

.. py:module:: pyearthdata.utils

.. autoclass:: Client
   :members:
.. autoclass:: PyEarthDataError
.. autofunction:: get
.. autofunction:: get_json
.. autofunction:: fetch_concurrently
.. autofunction:: validate_lat_lon
.. autofunction:: validate_bbox
.. autofunction:: parse_date
.. autofunction:: format_date
.. autofunction:: validate_date_range
.. autofunction:: latlon_to_tile
.. autofunction:: tile_bounds
.. autofunction:: tiles_for_bbox
