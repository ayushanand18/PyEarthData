"""Shared pytest fixtures.

HTTP is replayed from VCR cassettes in ``tests/cassettes`` so CI
never calls live NASA/Open-Meteo services. Re-record with:
``pytest --vcr-record=once`` (needs network + valid responses).
CI runs with ``--vcr-record=none``.
"""
import os
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def vcr_cassette_dir():
    return str(Path(__file__).parent / "cassettes")


@pytest.fixture(scope="session")
def vcr_config():
    return {
        # Query strings carry dates/coords that drift between runs;
        # method+host+path identify the endpoint under test.
        "match_on": ["method", "scheme", "host", "path"],
        "filter_headers": ["authorization", "Authorization"],
        "decode_compressed_response": True,
    }


def pytest_collection_modifyitems(config, items):
    """Skip live tests unless PYEARTHDATA_LIVE=1 is set."""
    if os.environ.get("PYEARTHDATA_LIVE") == "1":
        return
    skip_live = pytest.mark.skip(
        reason="live test: set PYEARTHDATA_LIVE=1 to run")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)
