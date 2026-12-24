#!/usr/bin/env python3
"""Micro-benchmark for the shared HTTP client (no network).

Simulates a 50 ms-latency service with a stub session and reports
cold vs cached vs concurrent throughput, so the claims in the
docs (pooling, disk cache, thread-pool fetch) stay honest.

Usage: python benchmarks/benchmark_client.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pyearthdata.utils import Client, fetch_concurrently  # noqa: E402


class FakeResponse:
    def __init__(self, delay=0.05):
        time.sleep(delay)
        self._content = b'{"ok": true}'
        self.content = self._content
        self.status_code = 200
        self.headers = {}
        self.url = "https://example.org"

    def raise_for_status(self):
        return None

    def json(self):
        return {"ok": True}


class FakeSession:
    def __init__(self):
        self.headers = {}
        self.calls = 0

    def get(self, url, params=None, stream=True, timeout=None, **kw):
        self.calls += 1
        return FakeResponse()

    def mount(self, *args, **kwargs):
        pass


def bench(label, func, repeats=1):
    start = time.perf_counter()
    for _ in range(repeats):
        func()
    elapsed = time.perf_counter() - start
    print(f"{label:34s} {elapsed * 1000:8.1f} ms")
    return elapsed


def main():
    import tempfile
    tmp = tempfile.mkdtemp(prefix="pyearthdata-bench-")
    N = 20

    cold = Client(cache_dir=None)
    cold._session = FakeSession()
    bench(f"sequential, no cache ({N} req)",
          lambda: [cold.get_json("https://example.org", {"i": i})
                   for i in range(N)])

    cached = Client(cache_dir=tmp)
    fake = FakeSession()
    cached._session = fake
    bench(f"sequential, cold cache ({N} req)",
          lambda: [cached.get_json("https://example.org", {"i": i})
                   for i in range(N)])
    bench(f"sequential, warm cache ({N} req)",
          lambda: [cached.get_json("https://example.org", {"i": i})
                   for i in range(N)])
    print(f"{'network calls after warm pass':34s} {fake.calls:8d}")

    pool = Client(cache_dir=None)
    pool._session = FakeSession()
    bench(f"concurrent x8, no cache ({N} req)",
          lambda: fetch_concurrently(
              lambda i: pool.get_json("https://example.org",
                                      {"i": i}),
              range(N), max_workers=8))


if __name__ == "__main__":
    main()
