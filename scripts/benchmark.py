"""Synthetic workload. Use an empty temporary directory, never the user's index."""

import json
import os
import platform
import statistics
import tempfile
import time
from pathlib import Path

import psutil

from cactusmemory import store
from cactusmemory.extract import Passage
from cactusmemory.meaning import Model
from cactusmemory.search import search

TOPICS = [
    "entropy",
    "isotope",
    "oscillator",
    "viscosity",
    "spectrum",
    "displacement",
    "temperatura",
    "potencial",
    "pressão",
    "torque",
    "lattice",
    "dipole",
]
N = 100000


def benchmark(path):
    proc = psutil.Process()
    db = path / "bench.db"
    store.init(db)
    con = store.connect(db)

    def stats():
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        print(
            json.dumps(
                dict(
                    disk_MiB=round(db.stat().st_size / 2**20, 2),
                    rss_MiB=round(proc.memory_info().rss / 2**20, 2),
                    peak_rss_native=__import__("resource").getrusage(0).ru_maxrss,
                )
            ),
            flush=True,
        )

    print(platform.platform(), platform.machine(), flush=True)
    start = time.monotonic()
    for book in range(N // 100):
        name = f"/synthetic/book{book}.pdf"
        with con:
            con.execute(
                "INSERT INTO files VALUES(?,?,?,?,?,?)",
                (name, "/synthetic", "test", "", "", ""),
            )
            for page in range(100):
                i = book * 100 + page
                topic = TOPICS[i % len(TOPICS)]
                store.insert(
                    con,
                    name,
                    Passage(
                        "Lab",
                        f"{topic} measurement {i} in sample {i % 349}",
                        1,
                        1,
                        page + 1,
                    ),
                )
    print("Keyword build seconds", time.monotonic() - start, flush=True)
    stats()

    def measure(model):
        times = []
        queries = [
            f"{TOPICS[i % 12]} sample{i}" if i % 2 else f"{TOPICS[i % 12]} {i * 123}"
            for i in range(44)
        ]
        for q in queries:
            start = time.monotonic()
            search(con, q, model)
            times.append((time.monotonic() - start) * 1000)
        times = times[4:]
        print(
            "Hybrid" if model else "Keyword",
            "ms median/p95",
            statistics.median(times),
            sorted(times)[37],
            flush=True,
        )
        stats()

    measure(None)
    if folder := os.getenv("CACTUS_TEST_MODEL"):
        model = Model(Path(folder))
        start = time.monotonic()
        model.fill(
            con,
            lambda: False,
            lambda s: print(s, flush=True) if s.endswith("000 passages") else None,
        )
        print(
            "E5 warmup / additional build seconds",
            model.warmup,
            time.monotonic() - start,
            flush=True,
        )
        measure(model)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        benchmark(Path(root))
