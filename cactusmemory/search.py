"""Independent candidate lists, fused only when the local model is ready."""

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from .extract import KINDS, Passage, fold
from .filters import parse
from .store import Cancelled


@dataclass
class Hit:
    path: Path
    stamp: str
    passage: Passage
    more: list = field(default_factory=list)
    match: str = "Keyword"
    query: str = ""

    @property
    def reference(self):
        return f"{self.path} · {self.passage.location}"

    @property
    def kind(self):
        return KINDS[self.path.suffix.lower()]


def scope(con, query, stop):
    """Filter files once per query, before any passage or vector limits."""
    allowed = set()
    for path, stamp in con.execute("SELECT path,fingerprint FROM files"):
        if stop():
            raise Cancelled
        if query.matches(path, stamp):
            allowed.add(path)
    if query.excluded:
        for path, title, body in con.execute(
            "SELECT p.path,t.title,t.body FROM passages p JOIN terms t ON t.rowid=p.id"
        ):
            if stop():
                raise Cancelled
            if path in allowed and any(
                term in body or term in title or term in fold(Path(path).name)
                for term in query.excluded
            ):
                allowed.discard(path)
    return allowed


def paths(con, q, stop, limit, allowed):
    """Match once per file. Directory queries use explicit path components."""
    found = []
    candidates = (
        allowed
        if allowed is not None
        else (r[0] for r in con.execute("SELECT path FROM files"))
    )
    for path in candidates:
        if stop():
            raise Cancelled
        # Only directory queries need to normalize the full path.
        part = path if "/" in q else path.rsplit("/", 1)[-1]
        value = part.lower() if part.isascii() else fold(part)
        name = value.rsplit("/", 1)[-1]
        if not q or value == q or name == q:
            rank = 0
        elif name.rsplit(".", 1)[0] == q or value.endswith("/" + q):
            rank = 1
        elif "/" in q and q in value:
            rank = 2
        else:
            continue
        found.append((rank, path))
    count = 0
    for _, path in sorted(found):
        row = con.execute(
            "SELECT id FROM passages WHERE path=? ORDER BY id LIMIT 1", (path,)
        ).fetchone()
        if row:
            yield row[0]
            count += 1
            if count >= limit:
                break


def phrases(con, q, stop, filtered):
    """Stream adjacent chunks, retaining just enough context for a split phrase."""
    q = " ".join(q.split())
    previous = None
    last_end = 0
    tail = ""
    spans = []
    matches = {}
    rows = con.execute(
        """SELECT p.id,p.path,p.page,p.cell,p.start,p.end,t.body
        FROM passages p JOIN terms t ON t.rowid=p.id"""
        + (" WHERE in_scope(p.path)" if filtered else "")
        + " ORDER BY p.id"
    )
    for key, path, page, cell, start, end, body in rows:
        if stop():
            raise Cancelled
        group = path, page, cell
        if previous != group:
            tail, spans = "", []
        elif last_end != start or body[:1].isspace():
            if not tail.endswith(" "):
                tail += " "
        previous, last_end = group, end
        text = tail + " ".join(body.split())
        spans.append((len(tail), key))
        pos = text.find(q)
        if pos >= 0:
            _, first = next(span for span in reversed(spans) if span[0] <= pos)
            matches[first] = (key, end) if first != key else None
            if len(matches) >= 300:
                break
        # Preserve whitespace at an artificial split inside a single long line.
        if body and body[-1].isspace() and not text.endswith(" "):
            text += " "
        cut = max(0, len(text) - len(q) + 1)
        tail = text[cut:]
        while len(spans) > 1 and spans[1][0] <= cut:
            spans.pop(0)
        spans = [(offset - cut, k) for offset, k in spans]
    return matches


_WORD = re.compile(r"[^\W_]+")
_COMMON = frozenset(
    "a an the of under on for with i did where how in to is do "
    "o as os um uma de da para em no na sob que por como".split()
)
# Keep the initial FTS candidates unchanged, but ignore additional question
# words and conjunctions when measuring how much of a query a passage covers.
_SKIP_COVERAGE = _COMMON.union(
    "e and or ou das dos why when can does what which are was were ao se eu qual".split()
)


def lexical(con, q, filtered):
    # Unary + keeps SQLite from driving the FTS scan with individual row IDs.
    # Rank once and test membership before LIMIT, even for very common terms.
    condition = (
        " AND +rowid IN (SELECT id FROM passages WHERE in_scope(path))"
        if filtered
        else ""
    )
    words = _WORD.findall(q)
    special = bool(re.search(r"[^\w\s]|_", q)) and " " not in q
    literal = special or not words
    if not literal and len(words) > 1:
        words = [w for w in words if w not in _COMMON] or words
    if not words:
        return [
            r[0]
            for r in con.execute(
                "SELECT rowid FROM terms WHERE instr(body,?)"
                + condition
                + " LIMIT 300",
                (q,),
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
    sql += condition + " ORDER BY rank LIMIT 300"
    rows = con.execute(sql, args)
    return [
        r[0]
        for r in sorted(rows, key=lambda r: (q != r[1], q not in r[1], q not in r[2]))
    ]


@dataclass
class Candidates:
    query: str
    q: str
    files: list
    keys: list
    spans: dict
    allowed: set | None


def group_hits(con, candidates, keys, stop, limit):
    q, query = candidates.q, candidates.query
    spans, files = candidates.spans, candidates.files
    keywords = set(candidates.keys)
    groups = {}
    ids = list(dict.fromkeys(files + keys))
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    rows = con.execute(
        f"""SELECT p.path,f.fingerprint,title,body,start,end,page,cell,cell_id,context,p.id
        FROM passages p JOIN files f ON f.path=p.path WHERE p.id IN ({placeholders})""",
        tuple(map(int, ids)),
    )
    by_id = {row[-1]: row for row in rows}
    for key in ids:
        if stop():
            raise Cancelled
        row = by_id.get(key)
        if not row:
            continue
        passage = Passage(*row[2:-1])
        if span := spans.get(key):
            last, end = span
            chunks = con.execute(
                """SELECT start,end,body FROM passages
                WHERE path=? AND id BETWEEN ? AND ? ORDER BY id""",
                (row[0], key, last),
            )
            # Preserve original case and accents in the displayed excerpt.
            pieces = []
            previous_end = 0
            for a, b, body in chunks:
                if pieces and a != previous_end:
                    pieces.append("\n")
                pieces.append(body)
                previous_end = b
            passage = replace(passage, end=end, body="".join(pieces))
        match = "Keyword" if key in keywords else "Meaning"
        if key in files:
            match = "Path" if q else "Filter"
        hit = Hit(Path(row[0]), row[1], passage, match=match, query=query.strip('"'))
        if row[0] in groups:
            groups[row[0]].more.append(hit)
        elif len(groups) < limit:
            groups[row[0]] = hit
    return list(groups.values())


def _term(word: str) -> str:
    # Conservative regular plurals for scoring only. Never rewrite a literal
    # search, an indexed term or the text sent to the embedding model.
    if (
        len(word) > 4
        and word.isalpha()
        and word.endswith("s")
        and not word.endswith(("ss", "us", "is"))
    ):
        return word[:-1]
    return word


def _rank_passages(con, terms, keys, semantic, stop):
    """Use word coverage to choose the passage and a second hit to rank its source."""
    # Half weight at rank 11. A candidate appearing on both lists gets its
    # better score, not two full votes for possibly just one shared word.
    scores = {key: 0.5 / (1 + i / 10) for i, key in enumerate(keys)}
    # At most 100 semantic passages. FTS already stores accent-folded text.
    ranks = {key: i for i, key in enumerate(semantic)}
    marks = ",".join("?" for _ in semantic)
    rows = con.execute(
        f"""SELECT p.id,p.path,p.digest,t.body FROM passages p
        JOIN terms t ON t.rowid=p.id WHERE p.id IN ({marks})""",
        tuple(map(int, semantic)),
    )
    sources = {}
    for key, path, digest, body in rows:
        if stop():
            raise Cancelled
        matched = terms.intersection(_term(w) for w in _WORD.findall(body))
        score = 1 / (1 + ranks[key] / 10) + 0.4 * len(matched) / len(terms)
        scores[key] = max(scores.get(key, 0), score)
        sources.setdefault(path, []).append((score, key, digest))

    # Only the strongest distinct supporting passage counts. Do not let
    # long files or repeated identical pages accumulate unlimited evidence.
    for hits in sources.values():
        hits.sort(reverse=True)
        _, best, digest = hits[0]
        for score, _, other in hits[1:]:
            if other != digest:
                scores[best] += score / 2
                break
    return scores


def _fuse(con, q, keys, semantic, stop):
    if not semantic:
        return keys
    literal = " " not in q and re.search(r"[^\w\s]|_", q)
    terms = {_term(w) for w in _WORD.findall(q) if w not in _SKIP_COVERAGE}
    if " " in q and len(terms) > 1:
        scores = _rank_passages(con, terms, keys, semantic, stop)
    else:
        # Preserve existing behavior for symbols and single-term lookups.
        scores = {}
        for ranking in (keys, semantic):
            for i, key in enumerate(ranking):
                scores[key] = scores.get(key, 0) + 1 / (60 + i)
    if literal:
        for key in keys:
            scores[key] += 1
    elif keys:
        row = con.execute(
            "SELECT title FROM terms WHERE rowid=?", (keys[0],)
        ).fetchone()
        if row and row[0] == q:
            scores[keys[0]] = float("inf")
    return sorted(scores, key=scores.get, reverse=True)


def refine(con, candidates, model, stop, limit=50):
    """Reuse the exact keyword ranking when the optional vector pass finishes."""
    query, q, keys = candidates.query, candidates.q, candidates.keys
    filtered = candidates.allowed is not None
    con.set_progress_handler(lambda: int(stop()), 1500)
    try:
        if stop():
            raise Cancelled
        if filtered:
            con.create_function("in_scope", 1, candidates.allowed.__contains__)
            semantic = model.nearest(con, query, stop, filtered=True)
        else:
            semantic = model.nearest(con, query, stop)
        if stop():
            raise Cancelled
        keys = _fuse(con, q, keys, semantic, stop)
        return group_hits(con, candidates, keys, stop, limit)
    finally:
        con.set_progress_handler(None, 0)
        if filtered:
            con.create_function("in_scope", 1, None)


def search(con, query, model=None, stop=lambda: False, limit=50, *, defer=None):
    parsed = parse(query)
    filtered = bool(parsed.excluded or parsed.rules)
    query = parsed.text
    strict = len(query) > 1 and query[0] == query[-1] == '"'
    q = fold(query[1:-1] if strict else query).strip()
    if not q and (not filtered or strict):
        return []
    con.set_progress_handler(lambda: int(stop()), 1500)
    try:
        allowed = scope(con, parsed, stop) if filtered else None
        if filtered:
            if not allowed:
                return []
            con.create_function("in_scope", 1, allowed.__contains__)
        files = list(paths(con, q, stop, limit, allowed))
        spans = phrases(con, q, stop, filtered) if strict else {}
        keys = list(spans) if strict else lexical(con, q, filtered) if q else []
        candidates = Candidates(query, q, files, keys, spans, allowed)
        if model and q and not strict:
            if defer is None:
                return refine(con, candidates, model, stop, limit)
            defer(candidates)
        return group_hits(con, candidates, keys, stop, limit)
    finally:
        con.set_progress_handler(None, 0)
        if filtered:
            con.create_function("in_scope", 1, None)
