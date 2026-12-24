.. PyEarthData documentation master file, created by
   sphinx-quickstart on Tue Dec  6 10:43:49 2022.
   You can adapt this file completely to your liking, but it should at least
   contain the root `toctree` directive.

Welcome to PyEarthData's documentation!
=======================================

Python Package for grabbing earth surface and atmosphere data.

Installation
------------
Install from PyPI

.. code-block:: python

   pip install PyEarthData

Optional extras: ``PyEarthData[dataframe]`` (pandas),
``PyEarthData[xarray]``, ``PyEarthData[cds]`` (Copernicus CDS),
``PyEarthData[image]`` (Pillow tile stitching),
``PyEarthData[plot]`` (matplotlib figures).

Install latest development version from GitHub

.. code-block:: python

   pip install git+https://github.com/ayushanand18/PyEarthData.git

.. toctree::
   :maxdepth: 2
   :caption: Contents:

   guide
   datasets
   airs
   power
   openmeteo
   gibs
   earthdata
   era5
   ocean
   utils

Modules
-------
:doc:`airs <airs>`
####################

AIRS module: Get Data directly from AIRS aboard NASA's Aqua Satellite

.. code-block:: python

   from pyearthdata import airs

:doc:`power <power>`
######################

POWER module: Fetching NASA/POWER CERES/MERRA2 Native Resolution Daily Data

.. code-block:: python

   from pyearthdata import power

:doc:`openmeteo <openmeteo>`
##############################

Open-Meteo module: forecast, ERA5 historical and air-quality data with no API key

.. code-block:: python

   from pyearthdata import openmeteo

:doc:`gibs <gibs>`
####################

GIBS module: any NASA GIBS WMTS layer, with lat/lon tile helpers

.. code-block:: python

   from pyearthdata import gibs

:doc:`earthdata <earthdata>`
##############################

Earthdata module: NASA CMR/STAC search and granule download

.. code-block:: python

   from pyearthdata import earthdata

:doc:`era5 <era5>`
####################

ERA5 module: Copernicus ERA5 via the Climate Data Store (CDS)

.. code-block:: python

   from pyearthdata import era5

:doc:`ocean <ocean>`
######################

Ocean module: MODIS-Aqua ocean products (OBPG L3m) analysis

.. code-block:: python

   from pyearthdata import ocean

:doc:`utils <utils>`
######################

Utility functions: shared HTTP client, validation and tile maths

.. code-block:: python

   from pyearthdata import utils

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
