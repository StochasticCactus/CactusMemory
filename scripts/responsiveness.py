"""Compare query-to-result latency with a 5 ms Qt timer on a disposable index.

Use CACTUS_TEST_MODEL for real query inference. Synthetic zero vectors exercise
the full scan without timing passage embedding or measuring relevance.
"""

import os
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter as now
from time import sleep

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from cactusmemory import store
from cactusmemory.engine import Engine
from cactusmemory.extract import Passage
from cactusmemory.meaning import REV
from cactusmemory.search import search
from cactusmemory.window import Window

if __name__ == "__main__":
    app = QApplication([])
    timer = QTimer(interval=5, timerType=Qt.PreciseTimer)
    ticks = []
    timer.timeout.connect(lambda: ticks.append(now()))
    timer.start()

    def wait(done):
        start = now()
        while not done():
            if now() - start > 35:
                raise TimeoutError
            app.processEvents()
            sleep(0.001)

    def settle(dt=0.04):
        t = now()
        wait(lambda: now() - t > dt)

    with tempfile.TemporaryDirectory() as d:
        e = Engine(Path(d) / "private")
        model = os.environ.get("CACTUS_TEST_MODEL")
        if model:
            e.model.folder = Path(model).resolve()
        e.save(roots=["/synthetic"], paused=True)
        w = Window(e)
        w.present()
        with store.connect(e.db) as con:
            with con:
                for i in range(10000):
                    name = f"/synthetic/Área Pesquisa/run-{i}/energy-{i}.txt"
                    con.execute(
                        "INSERT INTO files VALUES(?,?,?,?,?,?)",
                        (name, "/synthetic", "test", "", "", ""),
                    )
                    for j in range(10):
                        store.insert(
                            con,
                            name,
                            Passage(
                                "Simulation",
                                f"entropy potential trajectory {i} {j} frame {i % 749}",
                                1,
                                1,
                            ),
                        )
                con.execute(
                    "INSERT INTO vectors SELECT digest,?,zeroblob(768) FROM passages",
                    (REV,),
                )
            for q in [
                "potential",
                "energy-486.txt",
                "undeclared",
                '"rare phrase"',
                "ext:txt potential",
            ]:
                t = now()
                hits = search(con, q)
                print(q, round((now() - t) * 1000, 1), len(hits))
            values = []
            for _ in range(5):
                t = now()
                w.populate(e.generation, hits)
                app.processEvents()
                values.append((now() - t) * 1000)
                settle()
            print("populate ms", len(hits), "rows median", median(values))

        def probe(q):
            ticks.clear()
            t = now()
            w.field.setText(q)
            key = now()
            wait(lambda: not w.pending)
            first = now()
            wait(lambda: not getattr(w, "refining", False))
            end = now()
            settle()
            print(
                q,
                "key, first, final, max tick gap",
                [
                    round(x * 1000, 1)
                    for x in (
                        key - t,
                        first - t,
                        end - t,
                        max(b - a for a, b in zip(ticks, ticks[1:])),
                    )
                ],
                flush=True,
            )

        probe("potential")
        if model:
            e.save(meaning=True)
            probe("entropy")
            probe("trajectory")
            probe("potential")
        e.shutdown()
