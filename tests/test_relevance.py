"""Hand-labeled bilingual retrieval checks. No model substitute is used here."""

import os
import socket
from pathlib import Path

import pytest

from cactusmemory import store
from cactusmemory.meaning import REV, Model, install
from cactusmemory.search import search

DOCS = {
    "quadrature.py": '''def integrate_simpson(values, dx):
    """Simpson's rule for numerical integration, fitting successive parabolas to samples."""
    return dx/3 * (values[0]+values[-1]+4*sum(values[1:-1:2])+2*sum(values[2:-1:2]))''',
    "thermo.md": "# Thermal equilibrium\nHeat flows from hot bodies to colder ones until their temperatures agree.",
    "optics.md": "# Refraction\nSnell's law describes how light bends when it crosses between materials.",
    "info.md": "# Shannon entropy\nThe uncertainty of discrete messages is measured in bits.",
    "orbit.md": "# Keplerian motion\nPlanets follow ellipses around a star swept out in equal times.",
    "diffusion.md": "# Brownian motion\nMicroscopic particles wander randomly after collisions with molecules.",
    "algebra.md": "# Autovalores\nVetores próprios de uma matriz mantêm sua direção após uma transformação linear.",
    "waves.md": "# Interference\nSuperposed waves cancel when their phases differ by half a period.",
    "biology.md": "# Membrana celular\nA bicamada lipídica separa o citoplasma do ambiente externo.",
    "motion.py": "def speed(distance, time):\n    return distance / time",
    "decay.md": "# Radioactivity\nHalf-life is the duration required for half the unstable nuclei to decay.",
    "geology.md": "# Continental drift\nTectonic plates transport continents across the planet.",
    "fluid.md": "# Viscosity\nThe shear stress in a Newtonian fluid varies with its velocity gradient.",
    "stats.md": "# Mediana\nO valor central de uma amostra ordenada é robusto a valores extremos.",
    "linear.py": "def slope(x,y):\n    return (y[1]-y[0])/(x[1]-x[0])",
    "mechanics.md": "# Potential energy\nThe height of a mass in a gravitational field changes its stored energy.",
}
LABELS = [
    ("area under a curve", "quadrature.py"),
    ("área sob a curva", "quadrature.py"),
    ("Where did I implement numerical integration?", "quadrature.py"),
    ("integrate_simpson", "quadrature.py"),
    ("entropy", "info.md"),
    ("por que a luz muda de direção", "optics.md"),
    ("time for radioactive material to halve", "decay.md"),
    ("movimento aleatório de partículas", "diffusion.md"),
    ("why do planets orbit", "orbit.md"),
    ("measure of central tendency resistant to outliers", "stats.md"),
    ("troca de calor entre dois objetos", "thermo.md"),
    ("eigenvectors", "algebra.md"),
]


def test_real_model(tmp_path, monkeypatch):
    folder = os.getenv("CACTUS_TEST_MODEL")
    if not folder:
        pytest.skip("Set CACTUS_TEST_MODEL to run verified E5")
    model = Model(Path(folder))
    root = tmp_path / "science"
    root.mkdir()
    for name, body in DOCS.items():
        (root / name).write_text(body)
    db = tmp_path / "db"
    store.init(db)

    def deny(*args, **kwargs):
        pytest.fail("Search tried to connect to the network")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)
    with store.connect(db) as con:
        store.reconcile(con, [root])
        model.fill(con, lambda: False, lambda s: None)
        report_scores(con, model)
        for engine in [None, model]:
            ranks = []
            for query, label in LABELS:
                top = [h.path.name for h in search(con, query, engine)[:5]]
                ranks.append(top.index(label) + 1 if label in top else 0)
            print(
                "hybrid" if engine else "keyword",
                ranks,
                sum(bool(i) for i in ranks),
                "/",
                len(LABELS),
            )
            assert ranks[3] == 1
            if engine:
                assert all(ranks[:2])
                assert sum(bool(rank) for rank in ranks) >= 10
        assert not search(con, '"area under a curve"', model)
        assert model.warmup > 0


def test_bad_model(tmp_path):
    with pytest.raises(FileNotFoundError):
        Model(tmp_path).load()
    (tmp_path / "onnx").mkdir()
    (tmp_path / "onnx/model.onnx").write_bytes(b"wrong")
    with pytest.raises(ValueError):
        install(tmp_path / "model", tmp_path, lambda: False, lambda s: None)
    assert not (tmp_path / "model").exists()
    with pytest.raises(store.Cancelled):
        install(tmp_path / "model", tmp_path, lambda: True, lambda s: None)


def report_scores(con, model):
    """Calibrate on unrelated topics alongside labeled development queries."""
    import numpy as np

    rows = con.execute(
        """SELECT p.path,v.vector FROM passages p JOIN vectors v
        ON p.digest=v.digest WHERE v.revision=?""",
        (REV,),
    ).fetchall()
    vectors = np.array([np.frombuffer(r[1], "<f2") for r in rows], dtype="float32")
    names = [Path(r[0]).name for r in rows]
    negatives = [
        "sourdough bread recipe",
        "como afinar um violino",
        "install printer drivers",
        "airport boarding pass",
        "football match results",
    ]
    for q, label in LABELS + [(q, None) for q in negatives]:
        scores = vectors @ model.encode([q], query=True)[0]
        target = max((s for s, name in zip(scores, names) if name == label), default=0)
        if label is None:
            assert not search(con, q, model)
        print(
            q,
            "target/top/median",
            round(float(target), 4),
            round(float(max(scores)), 4),
            round(float(np.median(scores)), 4),
        )
