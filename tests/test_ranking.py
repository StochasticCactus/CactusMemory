"""Deterministic passage ordering with fixed semantic candidates."""

from contextlib import closing

import pytest

from cactusmemory import store
from cactusmemory.extract import Passage
from cactusmemory.search import refine, search


@pytest.fixture
def con(tmp_path):
    db = tmp_path / "index"
    store.init(db)
    with closing(store.connect(db)) as connection:
        yield connection


def source(con, title, *pages):
    name = title + ".pdf"
    with con:
        con.execute(
            "INSERT INTO files VALUES(?,?,?,?,?,?)", (name, ".", "stamp", "", name, "")
        )
        for number, body in enumerate(pages, 1):
            store.insert(con, name, Passage(title, body, 1, 1, page=number))
    return [
        row[0]
        for row in con.execute(
            "SELECT id FROM passages WHERE path=? ORDER BY page", (name,)
        )
    ]


class Fixed:
    def __init__(self, *ids):
        self.ids = ids

    def nearest(self, con, query, stop):
        return self.ids


def test_preview_and_refinement_choose_a_specific_page(con):
    a, b, detail = source(
        con, "Physics", "Introdução", "Resumo", "Vibração de um átomo no sólido."
    )
    (partial,) = source(con, "Lab", "Átomos e moléculas")
    model = Fixed(a, b, detail, partial)
    query = "movimento de átomos e sólidos"
    pending = []
    preview = search(con, query, model, defer=pending.append)
    assert preview[0].passage.title == "Lab"
    hits = refine(con, pending[0], model, lambda: False)
    assert hits == search(con, query, model)
    assert hits[0].passage.page == 3 and hits[0].passage.title == "Physics"
    assert {h.passage.page for h in hits[0].more} == {1, 2}
    assert hits[1].passage.title == "Lab"


def test_support_requires_distinct_passages_and_is_bounded(con):
    (first,) = source(con, "A", "First")
    repeated = source(con, "B", "Same", "Same", "Same")
    many = source(con, "C", *(f"Section {i}" for i in range(20)))
    query = "energy transfer"
    assert search(con, query, Fixed(first, *repeated))[0].passage.title == "A"
    assert search(con, query, Fixed(first, *many))[0].passage.title == "C"
    # Even many late hits should not outweigh a better supported paper.
    strong = source(con, "D", "Topic introduction", "Topic discussion")
    assert search(con, query, Fixed(*strong, *many))[0].passage.title == "D"


def test_exact_title_literal_and_empty_model(con):
    source(con, "Heat capacity", "Notes")
    a, b = source(con, "Other", "Heat capacity", "heat capacity data")
    model = Fixed(a, b)
    assert search(con, "heat capacity", model)[0].passage.title == "Heat capacity"
    assert search(con, '"heat capacity"', model) == search(con, '"heat capacity"')
    assert search(con, "heat capacity", Fixed()) == search(con, "heat capacity")


def test_incidental_overlap_does_not_outvote_a_semantic_leader(con):
    (leader,) = source(con, "Mechanics", "Particles wandering after collisions")
    (incidental,) = source(con, "Math", "random variable")
    others = [source(con, f"Other {i}", "Unrelated")[0] for i in range(4)]
    hits = search(con, "random motion", Fixed(leader, *others, incidental))
    assert hits[0].passage.title == "Mechanics"
    assert any(h.passage.title == "Math" for h in hits)
