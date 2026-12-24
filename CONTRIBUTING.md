# Contributing to PyEarthData

Thanks for helping. The bar is simple: new public methods are
documented, tested offline, and add no core dependency.

## Setup

```bash
git clone https://github.com/ayushanand18/PyEarthData.git
cd PyEarthData
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev,docs]"
```

## Rules

- Core dependency stays `requests` only. New capabilities go in an
  optional extra in `pyproject.toml` (`dataframe`, `xarray`, `cds`,
  `image`), imported lazily with an install hint.
- Every public function validates inputs locally (dates, lat/lon,
  layer/variable names) and raises `ValueError` before any network
  call. HTTP failures raise `pyearthdata.utils.PyEarthDataError`.
- Docstrings use the existing Sphinx `:param:` style with a
  `Usage::` example. Add the symbol to its module page in `docs/`
  — `python scripts/check_docs_coverage.py` must pass, and CI
  builds docs with `sphinx -W`.
- Tests never call live services. Mock the module-level `get` /
  `get_json`, or add a pytest-vcr cassette under `tests/cassettes`
  (record once with `pytest --vcr-record=once`). Live checks go in
  `tests/test_live.py` behind `PYEARTHDATA_LIVE=1`.

## Checks

```bash
pytest --vcr-record=none
python scripts/check_docs_coverage.py
python -m sphinx -W --keep-going -b html docs docs/_build/html
python -m build && twine check dist/*
```

## Adding a dataset

1. One module per source, one consistent shape: point/region or
   search/download functions returning dicts, plus `to_dataframe`
   (pandas extra) or `open_dataset` (xarray extra) where tabular.
2. Accept `datetime.date` as well as strings for dates.
3. Document the source, variables, resolution, auth and licence in
   `docs/datasets.rst` and add a `docs/<module>.rst` page.
