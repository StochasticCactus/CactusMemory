"""Independent candidate lists, fused only when the local model is ready."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from .extract import KINDS, Passage, fold
from .store import Cancelled


@dataclass
class Hit:
    path: Path
    stamp: str
    passage: Passage
    more: list = field(default_factory=list)

    @property
    def reference(self):
        return f"{self.path} · {self.passage.location}"

    @property
    def kind(self):
        return KINDS[self.path.suffix.lower()]


def lexical(con, q, strict):
    words = re.findall(r"[^\W_]+", q)
    special = bool(re.search(r"[^\w\s]|_", q)) and " " not in q
    literal = strict or special or not words
    if not literal and len(words) > 1:
        common = set(
            "a an the of under on for with i did where how in to is do a o as os um uma de do da para em no na sob que por como".split()
        )
        words = [w for w in words if w not in common] or words
    if not words:
        return [
            r[0]
            for r in con.execute(
                "SELECT rowid FROM terms WHERE instr(body,?) LIMIT 300", (q,)
            )
        ]
    expr = (" AND " if literal else " OR ").join(
        f'"{w}"' for w in dict.fromkeys(words[:24])
    )
    sql = """SELECT rowid,title,body FROM terms WHERE terms MATCH ?
           AND rank MATCH 'bm25(6.0,1.0,2.0,2.0)'"""
    args = [expr]
    if literal:
        sql += " AND instr(body,?)"
        args.append(q)
    sql += " ORDER BY rank LIMIT 300"
    rows = con.execute(sql, args)
    return [
        r[0]
        for r in sorted(rows, key=lambda r: (q != r[1], q not in r[1], q not in r[2]))
    ]


def search(con, query, model=None, stop=lambda: False, limit=50):
    query = query.strip()[:512]
    strict = len(query) > 1 and query[0] == query[-1] == '"'
    q = fold(query[1:-1] if strict else query).strip()
    if not q:
        return []
    con.set_progress_handler(lambda: int(stop()), 1500)
    try:
        keys = lexical(con, q, strict)
        if model and not strict:
            semantic = model.nearest(con, query, stop)
            scores = {}
            for ranking in [keys, semantic]:
                for i, key in enumerate(ranking):
                    scores[key] = scores.get(key, 0) + 1 / (60 + i)
            if " " not in q and re.search(r"[^\w\s]|_", q):
                for key in keys:
                    scores[key] += 1
            elif keys:
                row = con.execute(
                    "SELECT title FROM terms WHERE rowid=?", (keys[0],)
                ).fetchone()
                if row and row[0] == q:
                    scores[keys[0]] += 1
            keys = sorted(scores, key=scores.get, reverse=True)
        groups = {}
        for key in keys:
            if stop():
                raise Cancelled
            row = con.execute(
                """SELECT p.path,f.fingerprint,title,body,start,end,page,cell,cell_id,context
                FROM passages p JOIN files f ON f.path=p.path WHERE p.id=?""",
                (int(key),),
            ).fetchone()
            if not row:
                continue
            hit = Hit(Path(row[0]), row[1], Passage(*row[2:]))
            if row[0] in groups:
                groups[row[0]].more.append(hit)
            elif len(groups) < limit:
                groups[row[0]] = hit
        return list(groups.values())
    finally:
        con.set_progress_handler(None, 0)
