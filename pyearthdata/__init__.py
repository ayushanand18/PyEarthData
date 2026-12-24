"""
PyEarthData package
~~~~~~~~~~~~~~~~~~~~~

PyEarthData fetches Earth surface and atmospheric data from free
public APIs (NASA GIBS/AIRS, NASA POWER, Open-Meteo, NASA Earthdata,
Copernicus CDS) and returns it in analysis-ready Python structures.

Example usage:

# Import entire package
import pyearthdata
# or import modules as needed
## airs -- AIRS tiles from NASA's Aqua satellite
from pyearthdata import airs
## power -- NASA POWER point and regional time series
from pyearthdata import power
## openmeteo -- forecast, ERA5 history and air quality (no key)
from pyearthdata import openmeteo
## gibs -- any GIBS WMTS layer, plus lat/lon tile helpers
from pyearthdata import gibs
## earthdata -- NASA CMR/STAC discovery (downloads need a token)
from pyearthdata import earthdata
## era5 -- Copernicus ERA5 via CDS (needs the cds extra + API key)
from pyearthdata import era5
## ocean -- MODIS-Aqua ocean products (OBPG L3m measures)
from pyearthdata import ocean
"""

try:
    from ._version import __version__
except ImportError:
    __version__ = "unknown"

__title__ = "PyEarthData"
__author__ = "Ayush Anand"
__license__ = "MIT"

__all__ = [
    "airs",
    "earthdata",
    "era5",
    "gibs",
    "ocean",
    "openmeteo",
    "power",
]
