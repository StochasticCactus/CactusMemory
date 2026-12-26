"""A single writer reconciles complete traversals. Readers see committed files via WAL."""

import hashlib
import os
import re
import sqlite3
from dataclasses import astuple
from pathlib import Path

from pathspec import GitIgnoreSpec

from .extract import KINDS, VERSION, extract, fold

SCHEMA = """
CREATE TABLE IF NOT EXISTS files(
 path TEXT PRIMARY KEY, root TEXT, fingerprint TEXT, repo TEXT, relative TEXT, issue TEXT);
CREATE TABLE IF NOT EXISTS passages(
 id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT REFERENCES files ON DELETE CASCADE,
 title TEXT, body TEXT, start INTEGER, end INTEGER, page INTEGER, cell INTEGER,
 cell_id TEXT, context TEXT, digest BLOB);
CREATE INDEX IF NOT EXISTS by_file ON passages(path);
CREATE INDEX IF NOT EXISTS by_digest ON passages(digest);
CREATE VIRTUAL TABLE IF NOT EXISTS terms USING fts5(title,body,context,filename);
CREATE TABLE IF NOT EXISTS vectors(
 digest BLOB, revision TEXT, vector BLOB, PRIMARY KEY(digest,revision));
CREATE TRIGGER IF NOT EXISTS erase AFTER DELETE ON passages BEGIN
 DELETE FROM terms WHERE rowid=old.id;
 DELETE FROM vectors WHERE digest=old.digest AND NOT EXISTS
 (SELECT 1 FROM passages WHERE digest=old.digest);
END;
"""


def connect(db):
    con = sqlite3.connect(db, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("pragma foreign_keys=on")
    con.execute("pragma cache_size=-8192")
    return con


def init(db):
    db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with connect(db) as con:
        db.chmod(0o600)
        con.execute("pragma journal_mode=wal")
        con.executescript(SCHEMA)


def fingerprint(path):
    s = path.stat(follow_symlinks=False)
    return (
        f"{VERSION}:{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}"
    )


def current(path, stamp):
    try:
        return path.resolve(strict=True) == path and fingerprint(path) == stamp
    except (OSError, RuntimeError):
        return False


def symbol_context(path, title):
    file = Path(path)
    if KINDS.get(file.suffix.lower()) in {
        "Python",
        "C",
        "C++",
        "Rust",
        "Shell",
        "Fortran",
    }:
        return (title + " " + file.stem).replace("_", " ")
    return ""


def insert(con, path, p):
    content = p.embedding_text
    if label := symbol_context(path, p.title):
        content += "\0" + label
    digest = hashlib.sha256(content.encode()).digest()
    key = con.execute(
        "INSERT INTO passages VALUES(NULL,?,?,?,?,?,?,?,?,?,?)",
        (str(path), *astuple(p), digest),
    ).lastrowid
    con.execute(
        "INSERT INTO terms(rowid,title,body,context,filename) VALUES(?,?,?,?,?)",
        (key, fold(p.title), fold(p.body), fold(p.context), fold(Path(path).name)),
    )


SKIP = {
    "node_modules",
    "venv",
    "env",
    "target",
    "vendor",
    "__pycache__",
    "build",
    "dist",
    "site-packages",
    "bower_components",
    "out",
    "cache",
    "coverage",
    "deriveddata",
    "pods",
    "cmakefiles",
}
SECRET = re.compile(
    r"(?i)(?:^|[._-])(?:secrets?|passwords?|credentials?|tokens?|private[_-]?key|api[_-]?key|id_rsa|id_ed25519|auth|apikey)(?:$|[._-])"
)


class Cancelled(Exception):
    pass


def walk(root, patterns, watch, stop):
    exclusions = GitIgnoreSpec.from_lines(patterns)

    def visit(folder, rules, repo):
        if stop():
            raise Cancelled
        watch.add(str(folder))
        if (folder / ".git").exists():
            repo = folder
            rules = []
        ignore = folder / ".gitignore"
        if not ignore.is_symlink() and ignore.is_file():
            watch.add(str(ignore))
            with ignore.open(errors="replace") as lines:
                rules = [*rules, (folder, GitIgnoreSpec.from_lines(lines))]
        with os.scandir(folder) as entries:
            for entry in entries:
                if stop():
                    raise Cancelled
                name = entry.name
                if name.startswith(".") or entry.is_symlink() or SECRET.search(name):
                    continue
                directory = entry.is_dir(follow_symlinks=False)
                path = Path(entry.path)
                if directory:
                    if (
                        name.lower() in SKIP
                        or (path / "pyvenv.cfg").exists()
                        or name.startswith("cmake-build-")
                    ):
                        continue
                elif path.suffix.lower() not in KINDS or not entry.is_file(
                    follow_symlinks=False
                ):
                    continue
                suffix = "/" if directory else ""
                if exclusions.match_file(path.relative_to(root).as_posix() + suffix):
                    continue
                decisions = (
                    spec.check_file(path.relative_to(base).as_posix() + suffix).include
                    for base, spec in reversed(rules)
                )
                if next((d for d in decisions if d is not None), False):
                    continue
                if directory:
                    yield from visit(path, rules, repo)
                else:
                    watch.add(str(path))
                    yield path, repo

    yield from visit(root, [], None)


def forget(con, root=None):
    with con:
        if root is None:
            con.execute("DELETE FROM files")
        else:
            con.execute("DELETE FROM files WHERE root=?", (str(root),))


def reconcile(con, roots, patterns=(), stop=lambda: False, progress=lambda s: None):
    watch = set()
    problems = []
    count = 0
    selected = set(map(Path, roots))
    for root in sorted(selected):
        if selected.intersection(root.parents):
            continue
        try:
            if not root.is_dir() or root.resolve() != root:
                raise OSError
            device = root.stat().st_dev
            old = {
                r[0]: r[1]
                for r in con.execute(
                    "SELECT path,fingerprint FROM files WHERE root=?", (str(root),)
                )
            }
            # An unmounted volume may leave an empty mount point.
            if old and all(v.split(":")[1] != str(device) for v in old.values()):
                raise OSError
            for path, repo in walk(root, patterns, watch, stop):
                name = str(path)
                stamp = fingerprint(path)
                if old.pop(name, None) == stamp:
                    continue
                if not current(path, stamp):
                    raise OSError
                warnings = []
                with con:
                    # Save vectors from the previous file transaction on disk
                    # so the deletion trigger cannot evict unchanged passages.
                    con.execute(
                        "CREATE TEMP TABLE IF NOT EXISTS reuse AS SELECT * FROM vectors LIMIT 0"
                    )
                    con.execute(
                        """INSERT INTO reuse SELECT v.* FROM vectors v
                        JOIN passages p ON p.digest=v.digest WHERE p.path=?""",
                        (name,),
                    )
                    con.execute("DELETE FROM files WHERE path=?", (name,))
                    con.execute(
                        "INSERT INTO files VALUES(?,?,?,?,?,?)",
                        (
                            name,
                            str(root),
                            stamp,
                            str(repo or ""),
                            str(path.relative_to(repo or root)),
                            "",
                        ),
                    )
                    try:
                        for part in extract(path, warnings):
                            if stop():
                                raise Cancelled
                            insert(con, name, part)
                    except (Cancelled, sqlite3.Error):
                        raise
                    except Exception as e:
                        # A decode failure after a valid prefix must not leave
                        # binary or malformed files partially searchable.
                        con.execute("DELETE FROM passages WHERE path=?", (name,))
                        warnings.append(
                            str(e)
                            if type(e) is ValueError
                            else "Unreadable or invalid file"
                        )
                    if not current(path, stamp):
                        raise OSError
                    con.execute("""INSERT OR IGNORE INTO vectors SELECT * FROM reuse r
                        WHERE EXISTS(SELECT 1 FROM passages p WHERE p.digest=r.digest)""")
                    con.execute("DELETE FROM reuse")
                    if warnings:
                        con.execute(
                            "UPDATE files SET issue=? WHERE path=?",
                            ("; ".join(warnings[:3]), name),
                        )
                count += 1
                if count == 1 or count % 20 == 0:
                    progress(f"Updated {count} files")
            if stop():
                raise Cancelled
            if root.stat().st_dev != device:
                raise OSError
            with con:
                con.executemany(
                    "DELETE FROM files WHERE path=? AND root=?",
                    ((k, str(root)) for k in old),
                )
        except OSError:
            problems.append(f"Offline or unreadable — {root}. Reconnect and refresh.")
    problems.extend(
        f"{Path(r[0]).name} — {r[1]}"
        for r in con.execute("SELECT path,issue FROM files WHERE issue!='' LIMIT 50")
    )
    return watch, problems


def prune(con, roots, patterns):
    """Apply saved policy to cached paths, even on disconnected volumes."""
    spec = GitIgnoreSpec.from_lines(patterns)
    remove = []
    for path, root in con.execute("SELECT path,root FROM files"):
        if root not in roots:
            remove.append((path,))
            continue
        relative = Path(path).relative_to(root)
        if spec.match_file(relative.as_posix()) or any(
            spec.match_file(p.as_posix() + "/") for p in relative.parents if p.parts
        ):
            remove.append((path,))
    with con:
        con.executemany("DELETE FROM files WHERE path=?", remove)
