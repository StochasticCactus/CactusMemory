import json

import pytest
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from cactusmemory import store
from cactusmemory.extract import VERSION
from cactusmemory.meaning import REV, Model
from cactusmemory.search import search

QUOTE = "Particles drift past a copper prism"


def fixtures(root):
    root.mkdir()
    (root / ".git").mkdir()
    (root / ".gitignore").write_text("ignored.py\ncache-dir/\n")
    (root / "cache-dir").mkdir()
    for name in [
        "ignored.py",
        "cache-dir/f.txt",
        "secret.txt",
        ".hidden.txt",
        "skip.md",
    ]:
        (root / name).write_text("forbidden")
    (root / "link.md").symlink_to(root / "ignored.py")
    (root / "note.md").write_text(
        "---\ntitle: Notes\nfolder: CalmNotes\ncreated: today\n---\n# Termodinâmica\nentropy Ω\n"
    )
    (root / "theory.tex").write_text(
        "\\section{Energia}\n\\Delta E = 0 \\label{eq:zero}\n"
    )
    (root / "note.txt").write_text("C only")
    (root / "impl.py").write_text("def integrate_simpson(x):\n    return x\n")
    (root / "impl.cpp").write_text("int main() { /* C++ */ }\n")
    (root / "a.c").write_text("int feature_c(void);")
    (root / "a.rs").write_text("fn feature_rust() {}")
    (root / "a.f90").write_text("subroutine feature_fortran()\nend")
    (root / "a.sh").write_text("feature_shell() { true; }")
    cells = [
        {"cell_type": "raw", "source": "hiddencell"},
        {"cell_type": "markdown", "source": ["# entropy"]},
        {
            "id": "cell3",
            "cell_type": "code",
            "source": f"open({str(root / 'executed')!r},'w')\nstar_flux()",
            "execution_count": 88,
            "outputs": [{"text": "hiddenoutput"}],
        },
    ]
    (root / "lab.ipynb").write_text(json.dumps(dict(cells=cells, nbformat=4)))
    (root / "bad.pdf").write_bytes(b"bad")
    pdf = PdfWriter()
    pdf.add_blank_page(width=120, height=120)
    pdf.encrypt("password")
    pdf.write(root / "locked.pdf")
    doc = Canvas(str(root / "book.pdf"))
    for i in range(1, 5):
        if i != 2:
            doc.drawString(40, 500, QUOTE if i == 3 else "entropy")
        doc.showPage()
    doc.save()
    return root


@pytest.fixture
def library(tmp_path):
    root = fixtures(tmp_path / "data")
    db = tmp_path / "index"
    store.init(db)
    con = store.connect(db)
    _, issues = store.reconcile(con, [root], ["skip.md"])
    yield con, root, issues
    con.close()


def test_formats(library):
    con, root, issues = library

    def hit(q):
        return search(con, q)[0].passage

    assert hit(f'"{QUOTE}"').page == 3
    assert hit("termodinamica").start == 6
    assert hit("calmnotes").end == 7
    assert "Ω" in hit("Ω").body
    assert hit(r"\Delta").start == 1
    assert hit("integrate_simpson").title == "integrate_simpson"
    assert len(search(con, "C++")) == 1
    assert hit("star_flux").cell == 3 and hit("star_flux").cell_id == "cell3"
    assert hit("star_flux").end == 2
    assert not (root / "executed").exists()
    for lang in ["rust", "c", "fortran", "shell"]:
        assert hit("feature_" + lang)
    for q in [
        "forbidden",
        "hiddenoutput",
        "hiddencell",
        '"; DROP TABLE files;--',
        '"integrate simpson"',
    ]:
        assert not search(con, q)
    assert len(issues) == 3
    assert len(search(con, "entropy")) == 3
    assert any(h.more for h in search(con, "entropy"))
    assert con.execute(
        "SELECT repo,relative FROM files WHERE relative='impl.py'"
    ).fetchone()[0] == str(root)


def test_changes_missing_mount_and_restart(library):
    con, root, _ = library
    (root / "sub").mkdir()
    (root / "sub/note.md").write_text("entropy duplicate")
    store.reconcile(con, [root, root / "sub"])
    assert len(search(con, "entropy")) == 4
    (root / "sub/note.md").unlink()
    (root / "impl.py").rename(root / "new.py")
    (root / "note.md").write_text("Unrelated")
    with pytest.raises(store.Cancelled):
        store.reconcile(con, [root], stop=lambda: True)
    db = con.execute("PRAGMA database_list").fetchone()[2]
    con.close()
    with store.connect(db) as c:
        store.reconcile(c, [root])
        store.reconcile(c, [root])
        assert len(search(c, "entropy")) == 2
        assert search(c, "integrate_simpson")[0].path.name == "new.py"
        root.rename(root.with_name("unmounted"))
        assert store.reconcile(c, [root])[1]
        assert len(search(c, "entropy")) == 2
        assert not store.current(root / "note.md", "old")


def test_vectors(library):
    import numpy as np

    c, root, _ = library

    class Fake(Model):
        def encode(self, texts, query=False):
            return np.ones((len(texts), 384), dtype="float32")

    model = Fake(None)
    model.fill(c, lambda: False, lambda s: None)
    assert c.execute(
        "SELECT count(*) FROM vectors WHERE revision=?", (REV,)
    ).fetchone()[0]
    assert search(c, "nonsense", model)
    assert not search(c, '"nonsense"', model)
    store.forget(c, root)
    assert not search(c, "entropy")
    assert not c.execute("SELECT * FROM vectors").fetchone()
    assert (root / "book.pdf").exists()


def test_version():
    assert VERSION >= 1


def test_partial_restart_and_reuse(tmp_path):
    import numpy as np

    root = tmp_path / "root"
    root.mkdir()
    for i in range(20):
        (root / f"{i}.md").write_text(f"# Part {i}\nparticle {i}\n# Note\ncommon")
    db = tmp_path / "data.db"
    store.init(db)
    calls = []

    class Counting(Model):
        def encode(self, texts, query=False):
            if not query:
                calls.extend(texts)
            return np.ones((len(texts), 384), dtype="float32")

    interrupted = []
    with store.connect(db) as con:
        with pytest.raises(store.Cancelled):
            store.reconcile(
                con, [root], stop=lambda: bool(interrupted), progress=interrupted.append
            )
        assert len(search(con, "particle")) == 1
    with store.connect(db) as con:
        store.reconcile(con, [root])
        model = Counting(None)
        with pytest.raises(store.Cancelled):
            model.fill(con, lambda: len(calls) >= 12, lambda s: None)
        assert len(search(con, "particle", model)) == 20
        model.fill(con, lambda: False, lambda s: None)
        calls.clear()
        (root / "3.md").write_text("# Part 3\nparticle replacement\n# Note\ncommon")
        store.reconcile(con, [root])
        model.fill(con, lambda: False, lambda s: None)
        assert len(calls) == 1
        assert "replacement" in calls[0]
        assert not search(con, '"particle 3"')
        store.forget(con)
        assert not con.execute("SELECT * FROM vectors").fetchone()


def test_private_exclusions_and_nested_negation(tmp_path):
    db = tmp_path / "private" / "index"
    store.init(db)
    assert db.stat().st_mode & 0o077 == 0
    root = tmp_path / "root"
    folder = root / "sub"
    folder.mkdir(parents=True)
    (root / ".gitignore").write_text("*.md\n")
    (folder / ".gitignore").write_text("!keep.md\n")
    (folder / "keep.md").write_text("included")
    (folder / "drop.md").write_text("ignored")
    (folder / "bin.txt").write_bytes(b"binary\n" * 500 + b"\x00")
    with store.connect(db) as con:
        store.reconcile(con, [root])
        assert search(con, "included")
        assert not search(con, "ignored")
        assert not search(con, "binary")
        store.reconcile(con, [root], ["sub/"])
        assert not search(con, "included")


def test_file_and_path_queries(tmp_path):
    root = tmp_path / "root"
    folder = root / "Área 1"
    folder.mkdir(parents=True)
    target = folder / "wham_analysis.py"
    target.write_text("def compute_pmf(): pass")
    (root / "other.txt").write_text("wham_analysis.py")
    db = tmp_path / "db"
    store.init(db)
    with store.connect(db) as con:
        store.reconcile(con, [root])
        for query in [
            "wham_analysis",
            "WHAM_ANALYSIS.PY",
            "area 1/wham_analysis.py",
            str(target),
            '"wham_analysis.py"',
        ]:
            result = search(con, query)[0]
            assert result.path == target and result.match == "Path"
        assert search(con, "compute_pmf")[0].match == "Keyword"


def test_quoted_boundaries(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "sample.txt").write_text(
        "first\nsecond\n" + "x\n" * 29 + "Free Energy  \n    barrier\n"
    )
    (root / "long.txt").write_text("x" * 1247 + "splitword here")
    (root / "other.txt").write_text("between files")
    (root / "notebook.ipynb").write_text(
        json.dumps(
            {"cells": [{"cell_type": "code", "source": s} for s in ["left", "right"]]}
        )
    )
    db = tmp_path / "db"
    store.init(db)
    with store.connect(db) as con:
        store.reconcile(con, [root])
        assert search(con, '"first second"')
        hit = search(con, '"free   energy barrier"')[0]
        assert hit.passage.start <= 32 and hit.passage.end == 33
        assert "Free Energy" in hit.passage.body
        assert search(con, '"splitword here"')
        assert not search(con, '"left right"')
        assert not search(con, '"barrier between"')
        assert not search(con, '"first third"')


def test_exclusion_prunes_cached_text_and_vectors(tmp_path):
    import numpy as np

    class Fake(Model):
        def encode(self, texts, query=False):
            return np.ones((len(texts), 384), dtype="float32")

    root = tmp_path / "root"
    sub = root / "private" / "deeper"
    sub.mkdir(parents=True)
    (sub / "cached.txt").write_text("sensitive")
    db = tmp_path / "db"
    store.init(db)
    with store.connect(db) as con:
        store.reconcile(con, [root])
        Fake(None).fill(con, lambda: False, lambda s: None)
        assert con.execute("SELECT * FROM vectors").fetchone()
        store.prune(con, [str(root)], ["private/"])
        for table in ["files", "terms", "passages", "vectors"]:
            assert not con.execute(f"SELECT * FROM {table}").fetchone()
        assert (sub / "cached.txt").read_text() == "sensitive"
