"""Small offline checks. The public corpus and model are opt-in."""

import hashlib
import io
import json
import os
import socket
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from scripts import science


def test_suite_pins_and_pairs(tmp_path):
    papers = science.load_suite()
    assert len(papers) == 18
    assert sum(len(p["cases"]) for p in papers) == 54
    assert {p["split"] for p in papers} == {"dev", "test"}
    suite = tmp_path / "bad.json"
    suite.write_text(json.dumps(papers + [papers[0]]))
    with pytest.raises(ValueError, match="duplicate paper"):
        science.load_suite(suite)


def test_first_citation_and_truncation():
    ordered = [("a", 1), ("a", 3), ("b", 2), ("c", 1), ("d", 1), ("e", 1), ("f", 1)]
    first = science.score(ordered, "a", [3])
    assert first["rank"] == 1 and not first["page_hit"]
    second = science.score(ordered, "b", [1, 2])
    assert second["rank"] == 2 and second["page_hit"]
    miss = science.score(ordered, "f", [1])
    assert miss["rank"] is None and not miss["page_hit"]
    assert science.metrics([first, second, miss]) == {
        "queries": 3,
        "paper@1": 1,
        "paper@5": 2,
        "page@5": 1,
        "MRR@5": 0.5,
    }


def test_download_rejects_wrong_bytes(tmp_path, monkeypatch):
    paper = science.load_suite()[0]

    monkeypatch.setattr(science.time, "sleep", lambda _: None)

    def wrong(url, timeout):
        assert url.startswith("https://arxiv.org/pdf/" + paper["id"])
        return io.BytesIO(b"not the pinned file")

    monkeypatch.setattr(science.urllib.request, "urlopen", wrong)
    with pytest.raises(ValueError, match="Wrong PDF"):
        science.fetch([paper], tmp_path)
    assert not list(tmp_path.iterdir())


def test_fetch_retries_partial_transfer_and_reuses_cache(tmp_path, monkeypatch):
    paper = science.load_suite()[0]
    paper["sha256"] = hashlib.sha256(b"complete").hexdigest()
    chunks = iter([b"partial", b"complete"])
    monkeypatch.setattr(science.time, "sleep", lambda _: None)
    monkeypatch.setattr(
        science.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(next(chunks))
    )
    science.fetch([paper], tmp_path)
    science.fetch([paper], tmp_path)
    assert (tmp_path / science.filename(paper)).read_bytes() == b"complete"


@pytest.mark.parametrize("with_model", [False, True])
def test_offline_pdfs_and_split(tmp_path, monkeypatch, with_model):
    model = None
    if with_model:
        if not (folder := os.getenv("CACTUS_TEST_MODEL")):
            pytest.skip("Set CACTUS_TEST_MODEL to run verified E5")
        model = science.Model(Path(folder))

    def deny(*args, **kwargs):
        pytest.fail("Tried to use the network")

    monkeypatch.setattr(socket, "getaddrinfo", deny)
    monkeypatch.setattr(socket.socket, "connect", deny)
    papers = science.load_suite()[:2]
    cache = tmp_path / "cache"
    cache.mkdir()
    for paper in papers:
        path = cache / science.filename(paper)
        c = Canvas(str(path))
        c.drawString(10, 500, "Unrelated introduction")
        c.showPage()
        topic = "diffusion" if paper["split"] == "dev" else "quadrupole"
        c.drawString(10, 500, topic)
        c.save()
        paper["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        paper["cases"] = [
            dict(pages=[2], pt="Onde vejo " + topic + "?", en="Where is " + topic + "?")
        ]
    # Unlisted files cannot enter the benchmark.
    (cache / "other.pdf").write_bytes(b"unreadable")
    report = science.run(papers, cache, tmp_path / "work", model, "dev")
    assert report["passages"] == 4 and report["papers"] == 2
    modes = {"keyword", "semantic", "hybrid"} if with_model else {"keyword"}
    assert {r["mode"] for r in report["results"]} == modes
    assert len(report["results"]) == 2 * len(modes)
    assert all(
        r["split"] == "dev" and r["rank"] == 1 and r["page_hit"]
        for r in report["results"]
        if r["mode"] == "keyword"
    )
    papers[1]["cases"][0]["pages"] = [3]
    with pytest.raises(ValueError, match="Missing evidence"):
        science.run(papers, cache, tmp_path / "again", None, "dev")
