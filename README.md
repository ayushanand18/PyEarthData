# PyEarthData
[![pypi](https://img.shields.io/pypi/v/PyEarthData.svg)](https://pypi.python.org/pypi/PyEarthData) [![docs](https://github.com/ayushanand18/PyEarthData/actions/workflows/deploy-docs.yml/badge.svg)](https://ayushanand18.github.io/PyEarthData)

Python Package for grabbing Earth surface and atmospheric data.

[Source on GitHub at ayushanand18/PyEarthData](https://github.com/ayushanand18/PyEarthData)

## Introduction
PyEarthData is an easy-to-use python package that helps users fetch data remote sensing data about Earth's surface and atmospheric data. It allows users to fetch historic data about concentration of gases in atmosphere, relative humidity, surface temperature, etc from sensors aboard NASA's satellites.

## Main Features
+ Get historic and near real-time (NRT) data of Earth's surface and Atmosphere directly from [AIRS](https://airs.jpl.nasa.gov/) equipment aboard NASA's [aqua](https://aqua.nasa.gov/) satellite and combine it with any GIS tools easily using python. Query for concentration of gases in atmosphere, relative humidity, outgoing radiation, etc.
+ Get historic as well as near real-time (NRT) data of Earth Surface Temperature from NASA's POWER (Prediction of Worldwide Energy Resources).
+ Get forecast, ERA5 historical (back to 1940) and air-quality time series from Open-Meteo with no API key, any GIBS WMTS layer with lat/lon tile helpers, NASA Earthdata (CMR/STAC) discovery, and Copernicus ERA5 downloads via CDS.

## Installation
### Installation from PyPI
```python
pip install PyEarthData
```

### Install latest development version from GitHub
```python
pip install git+https://github.com/ayushanand18/PyEarthData.git
```

Optional extras: `PyEarthData[dataframe]` (pandas),
`PyEarthData[xarray]`, `PyEarthData[cds]` (Copernicus CDS),
`PyEarthData[image]` (Pillow tile stitching).

Install editable dev version from github for local development. System prerequisites: python3
```python
# fetch code
git clone git@github.com:ayushanand18/pyearthdata.git
cd PyEarthData
# install
python -m pip install -e ".[dev,docs]"
```

## Documentation
The official documentation is hosted on GitHub Pages https://ayushanand18.github.io/PyEarthData.

## Modules

### `airs`
AIRS module: Get Data directly from AIRS aboard NASA’s Aqua Satellite
```python
from pyearthdata import airs
```

### `power`
POWER module: Fetching NASA/POWER CERES/MERRA2 Native Resolution Daily Data
```python
from pyearthdata import power
```

### `openmeteo`
Open-Meteo: forecast, ERA5 historical and air-quality series (no API key)
```python
from pyearthdata import openmeteo
```

### `gibs`
GIBS module: any NASA GIBS WMTS layer, with lat/lon tile helpers
```python
from pyearthdata import gibs
```

### `earthdata`
Earthdata module: NASA CMR/STAC search and granule download
```python
from pyearthdata import earthdata
```

### `era5`
ERA5 module: Copernicus ERA5 via the Climate Data Store (CDS)
```python
from pyearthdata import era5
```

## Meta
+ License: MIT, see [LICENSE file](https://github.com/ayushanand18/PyEarthData/blob/main/LICENSE)
+ Help make this project even more useful! Please read the [contribute on GitHub](https://github.com/ayushanand18).

## Further Reading
+ For issues with the package itself, feel free to open an issue on GitHub!

----

```javascript
const pkg = {
    "name": "PyEarthData",
    "author": "Ayush Anand",
};
```
Made with ❤️ in Python
