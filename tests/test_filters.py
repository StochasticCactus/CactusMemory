import os
from datetime import datetime
from zipfile import ZipFile

import numpy as np
import pytest

from cactusmemory import store
from cactusmemory.extract import FORMATS
from cactusmemory.filters import FilterError
from cactusmemory.meaning import Model
from cactusmemory.reader import context
from cactusmemory.search import search


def test_filter_before_candidate_caps(tmp_path):
    root = tmp_path / "Área 1"
    root.mkdir()
    (root / "noise.md").write_text("# WHAM\nWHAM\n" * 310)
    path = root / "script.py"
    path.write_text("def histogram():\n    # WHAM force constant\n    pass")
    stamp = datetime(2025, 1, 20, 13).timestamp()
    os.utime(path, (stamp, stamp))
    db = tmp_path / "index"
    store.init(db)

    class Fake(Model):
        def encode(self, texts, query=False):
            if query:
                assert texts == ["unrelated"]
            return np.ones((len(texts), 384), dtype="float32")

    with store.connect(db) as con:
        store.reconcile(con, [root])
        for query in [
            "type:code WHAM",
            "lang:python histogram",
            "WHAM ext:.py",
            'path:"area 1" "force constant"',
            "date:2025-01-20",
            "after:2025-01-20 before:2025-01-21 WHAM",
            "code:histogram",
            "-type:markdown WHAM",
            "WHAM exclude:noise",
            "WHAM -noise",
            "script.py -path:noise",
            "code:true",
            'ext:py "WHAM"',
        ]:
            assert [h.path for h in search(con, query)] == [path], query
        assert not search(con, "script.py -type:code")
        assert not search(con, "WHAM -path:noise -histogram")
        with pytest.raises(FilterError):
            search(con, "before:2025-02-29")
        m = Fake(None)
        m.fill(con, lambda: False, lambda _: None)
        assert search(con, "ext:py unrelated", m)[0].path == path
        assert not search(con, 'ext:py "unrelated"', m)
        assert len(search(con, "WHAM")) >= 1


def test_extra_formats_are_opt_in_and_read_only(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    for ext in "mdp itp top xvg sbatch slurm r m jl java go js csv tsv bib ris json toml yaml ini".split():
        (root / f"run.{ext}").write_text("first\nentropy")
    (root / "article.html").write_text("<script>ignored()</script><p>entropy</p>")
    (root / "note.rtf").write_text(r"{\rtf1\ansi entropy}")
    for ext, name, body in [
        ("docx", "word/document.xml", "<root><p><t>entropy</t></p></root>"),
        ("odt", "content.xml", "<root><p>entropy</p></root>"),
        ("epub", "ch.xhtml", "<p>entropy</p>"),
        (
            "docx",
            "word/document.xml",
            '<!DOCTYPE foo [<!ENTITY x "hidden">]><p>&x;</p>',
        ),
    ]:
        with ZipFile(
            root / (("bad" if "DOCTYPE" in body else "book") + "." + ext), "w"
        ) as z:
            z.writestr(name, body)
    db = tmp_path / "index"
    store.init(db)
    with store.connect(db) as con:
        store.reconcile(con, [root])
        assert not search(con, "entropy")
        _, issues = store.reconcile(con, [root], formats=FORMATS)
        assert len(issues) == 1 and "bad.docx" in issues[0]
        assert not search(con, "ignored")
        hits = search(con, "entropy")
        assert len(hits) == 25
        for hit in hits:
            assert "entropy" in context(hit, lambda: False)[0]
        assert len(search(con, "type:gromacs")) == 4
        store.prune(con, [str(root)], [], formats=[])
        assert not search(con, "entropy")


def test_common_term_filter_uses_one_ranked_scan(tmp_path):
    from cactusmemory.extract import Passage

    db = tmp_path / "index"
    store.init(db)
    with store.connect(db) as con:
        for path in ["/archive/log.txt", "/active/log.txt"]:
            con.execute(
                "INSERT INTO files VALUES(?,?,?,?,?,?)", (path, "/", "test", "", "", "")
            )
            for line in range(1, 1501):
                store.insert(con, path, Passage("Log", "entropy", line, line))
        # Bound VM work instead of asserting wall time on shared CI machines.
        checks = 0

        def stop():
            nonlocal checks
            checks += 1
            return checks > 3000

        hits = search(con, "path:active entropy", stop=stop)
        assert len(hits) == 1 and hits[0].path.parent.name == "active"
        assert len(hits[0].more) == 299
