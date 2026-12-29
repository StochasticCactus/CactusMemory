"""Offline known-paper and cited-page evaluation. Only --fetch uses the network."""

import argparse
import hashlib
import json
import logging
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import closing
from http.client import IncompleteRead
from pathlib import Path

from cactusmemory import store
from cactusmemory.meaning import REV, Model
from cactusmemory.search import search

DATA = Path(__file__).with_name("science.json")
LIMIT = 5


def load_suite(path=DATA):
    papers = json.loads(path.read_text(encoding="utf-8"))
    ids, questions = set(), set()
    for paper in papers:
        key = paper["id"]
        if not re.fullmatch(r"(?:\d{4}\.\d{4,5}|cond-mat/\d{7})", key) or key in ids:
            raise ValueError(f"Invalid or duplicate paper {key}")
        ids.add(key)
        if (
            not re.fullmatch("[0-9a-f]{64}", paper["sha256"])
            or type(paper["version"]) is not int
            or paper["version"] < 1
        ):
            raise ValueError(f"Invalid source pin for {key}")
        if paper["split"] not in {"dev", "test"} or not paper["cases"]:
            raise ValueError(f"Missing split or cases for {key}")
        for case in paper["cases"]:
            if not case["pages"] or not all(
                type(n) is int and n > 0 for n in case["pages"]
            ):
                raise ValueError(f"Invalid PDF pages for {key}")
            for lang in ("pt", "en"):
                question = case[lang].strip().casefold()
                if not question or question in questions:
                    raise ValueError(f"Empty or duplicate question for {key}")
                questions.add(question)
    if {p["split"] for p in papers} != {"dev", "test"}:
        raise ValueError("Both dev and test papers are required")
    return papers


def filename(paper):
    return paper["id"].replace("/", "-") + ".pdf"


def verified(data, paper):
    if hashlib.sha256(data).hexdigest() != paper["sha256"]:
        raise ValueError(
            f"Wrong PDF for {paper['id']}v{paper['version']}. Check the arXiv version before changing labels."
        )
    return data


def fetch(papers, cache):
    cache.mkdir(parents=True, exist_ok=True)
    for paper in papers:
        path = cache / filename(paper)
        if path.exists():
            verified(path.read_bytes(), paper)
            continue
        url = "https://arxiv.org/pdf/" + paper["id"]
        pinned = f"{url}v{paper['version']}"
        print("Fetching", pinned, flush=True)
        # Retry a partial transfer or unavailable version once. Even a mirror
        # serving the latest PDF must match the exact version's bytes.
        for source in (pinned, url):
            try:
                with urllib.request.urlopen(source, timeout=120) as response:
                    data = verified(response.read(32 * 1024 * 1024), paper)
                break
            except (
                urllib.error.URLError,
                TimeoutError,
                IncompleteRead,
                ValueError,
            ) as exc:
                if source == url or (
                    isinstance(exc, urllib.error.HTTPError)
                    and exc.code not in {404, 502, 503, 504}
                ):
                    raise
                time.sleep(3)
        with path.open("xb") as out:
            out.write(data)
        time.sleep(3)


def index(con, papers, cache, work):
    # Separate roots keep passage insertion order stable across filesystems.
    roots = []
    for paper in papers:
        name = filename(paper)
        root = work / name.removesuffix(".pdf")
        root.mkdir()
        (root / name).write_bytes(verified((cache / name).read_bytes(), paper))
        roots.append(root)
    _, problems = store.reconcile(con, roots)
    if problems:
        raise ValueError(problems)
    passages = {}
    for key, path, page in con.execute("SELECT id,path,page FROM passages"):
        passages[key] = (Path(path).name, page)
    available = set(passages.values())
    for paper in papers:
        for case in paper["cases"]:
            for page in case["pages"]:
                if (filename(paper), page) not in available:
                    raise ValueError(
                        f"Missing evidence in {paper['id']} on page {page}"
                    )
    return passages


def score(ordered, target, pages):
    # Group by source once. A hidden secondary page is not the displayed citation.
    top = {}
    for name, page in ordered:
        top.setdefault(name, page)
        if len(top) == LIMIT:
            break
    rank = list(top).index(target) + 1 if target in top else None
    return {
        "rank": rank,
        "page_hit": top.get(target) in pages,
        "top": list(top.items()),
    }


def metrics(rows):
    n = len(rows)
    return {
        "queries": n,
        "paper@1": sum(r["rank"] == 1 for r in rows),
        "paper@5": sum(r["rank"] is not None for r in rows),
        "page@5": sum(r["page_hit"] for r in rows),
        "MRR@5": round(sum(1 / r["rank"] for r in rows if r["rank"]) / n, 4),
    }


def evaluate(con, papers, passages, model):
    for paper in papers:
        for number, case in enumerate(paper["cases"], 1):
            for lang in ("pt", "en"):
                query = case[lang]
                for mode in ["keyword", "semantic", "hybrid"] if model else ["keyword"]:
                    if mode == "semantic":
                        ids = model.nearest(con, query, lambda: False)
                        ordered = (passages[i] for i in ids)
                    else:
                        hits = search(con, query, model if mode == "hybrid" else None)
                        ordered = ((h.path.name, h.passage.page) for h in hits)
                    yield {
                        "id": paper["id"],
                        "case": number,
                        "lang": lang,
                        "mode": mode,
                        "split": paper["split"],
                        "expected_pages": case["pages"],
                        **score(ordered, filename(paper), case["pages"]),
                    }


def run(papers, cache, work, model, split):
    db = work / "index.db"
    store.init(db)
    with closing(store.connect(db)) as con:
        passages = index(con, papers, cache, work)
        print(len(papers), "papers,", len(passages), "passages", flush=True)
        if model:
            model.fill(con, lambda: False, lambda s: None)
        selected = [p for p in papers if split in ("all", p["split"])]
        rows = list(evaluate(con, selected, passages, model))
    groups = {}
    for row in rows:
        key = row["mode"] + " " + row["lang"]
        groups.setdefault(key, []).append(row)
    return {
        "model_revision": REV if model else None,
        "suite_sha256": hashlib.sha256(
            json.dumps(papers, sort_keys=True).encode()
        ).hexdigest(),
        "split": split,
        "papers": len(papers),
        "passages": len(passages),
        "summary": {k: metrics(v) for k, v in groups.items()},
        "results": rows,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=Path("build/science"))
    cli.add_argument(
        "--fetch", action="store_true", help="Download and verify PDFs, then exit"
    )
    cli.add_argument("--keyword-only", action="store_true")
    cli.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    cli.add_argument(
        "--output", type=Path, help="Write detailed ranks and citations to JSON"
    )
    args = cli.parse_args()
    papers = load_suite()
    if args.fetch:
        fetch(papers, args.cache)
        return
    model = None
    if not args.keyword_only:
        if not (folder := os.getenv("CACTUS_TEST_MODEL")):
            cli.error(
                "Set CACTUS_TEST_MODEL to the installed E5 directory or use --keyword-only"
            )
        model = Model(Path(folder))

    # pypdf can print hundreds of full font dictionaries for the same warning.
    class FontWarning(logging.Filter):
        seen = False

        def filter(self, record):
            if not str(record.msg).startswith("fontTools is required"):
                return True
            if self.seen:
                return False
            self.seen = True
            record.msg = "Some PDF fonts may decode incompletely without fontTools."
            record.args = ()
            return True

    logging.getLogger("pypdf._cmap").addFilter(FontWarning())
    with tempfile.TemporaryDirectory() as tmp:
        report = run(papers, args.cache, Path(tmp).resolve(), model, args.split)
    for key, value in report["summary"].items():
        print(key, value)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
