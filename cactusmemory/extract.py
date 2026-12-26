"""Read data only. Coordinates always count physical lines, cells and pages from one."""

import json
import re
import unicodedata
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

from .documents import DOCUMENTS, document_lines

VERSION = 1
FORMATS = {
    "PDF": "pdf",
    "Markdown": "md markdown",
    "Text": "txt",
    "LaTeX": "tex",
    "Python": "py pyi",
    "C": "c h",
    "C++": "cpp hpp cc cxx hh hxx",
    "Fortran": "f for f90 f95 f03 f08",
    "Rust": "rs",
    "Shell": "sh bash zsh",
    "Jupyter": "ipynb",
}
DEFAULT_FORMATS = list(FORMATS)
FORMATS.update(
    {
        "GROMACS": "mdp top itp xvg",
        "SLURM": "slurm sbatch",
        "BibTeX": "bib",
        "RIS": "ris",
        "Julia": "jl",
        "R": "r",
        "MATLAB": "m",
        "Java": "java",
        "Go": "go",
        "JavaScript": "js mjs cjs",
        "YAML": "yml yaml",
        "TOML": "toml",
        "JSON": "json",
        "INI": "ini",
        "CSV": "csv",
        "TSV": "tsv",
        "HTML": "html htm",
        "EPUB": "epub",
        "Word": "docx",
        "OpenDocument": "odt",
        "RTF": "rtf",
    }
)
CODE = {
    "Julia",
    "R",
    "MATLAB",
    "Java",
    "Go",
    "JavaScript",
    "SLURM",
    "Python",
    "C",
    "C++",
    "Fortran",
    "Rust",
    "Shell",
}
KINDS = {"." + ext: kind for kind, exts in FORMATS.items() for ext in exts.split()}


def fold(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.casefold())
        if unicodedata.category(c) != "Mn"
    )


@dataclass(frozen=True)
class Passage:
    title: str
    body: str
    start: int
    end: int
    page: int = 0
    cell: int = 0
    cell_id: str = ""
    context: str = ""

    @property
    def location(self):
        if self.page:
            return f"Page {self.page}"
        prefix = f"Cell {self.cell} · " if self.cell else ""
        return prefix + (
            f"Line {self.start}"
            if self.start == self.end
            else f"Lines {self.start}–{self.end}"
        )

    @property
    def embedding_text(self):
        return f"{self.title} {self.context}\n{self.body}"


def notebook(path):
    # Read the source subset of nbformat 4 without conversion, trust or validation hooks.
    if path.stat().st_size > 64 * 1024**2:
        raise ValueError("Notebook exceeds 64 MiB")
    with path.open(encoding="utf-8-sig") as f:
        book = json.load(f)
    for i, c in enumerate(book["cells"], 1):
        if c.get("cell_type") in ("markdown", "code"):
            source = "".join(c["source"])
            ident = c.get("id", "")
            if not isinstance(ident, str):
                raise ValueError("Invalid cell ID")
            yield i, ident, c["cell_type"], source


HEADINGS = {
    "Markdown": r"^#{1,6}\s+(.+)",
    "LaTeX": r"^\s*\\(?:title|chapter|(?:sub)*section|paragraph)\*?\{([^}]+)",
    "Python": r"^\s*(?:async\s+)?(?:def|class)\s+(\w+)",
    "Rust": r"^\s*(?:pub\s+)?(?:async\s+)?(?:fn|struct|enum|trait)\s+(\w+)",
    "Shell": r"^\s*(?:function\s+)?([\w-]+)\s*\(\s*\)",
    "Fortran": r"(?i)^\s*(?!end\b)(?:\w+\s+)*(?:function|program|subroutine|module)\s+(\w+)",
    "C": r"^\s*(?:[\w:*&<>]+\s+)+([~\w:]+)\s*\(",
}
HEADINGS["C++"] = HEADINGS["C"]


def sections(lines, kind, default, **coords):
    numbered = enumerate(lines, 1)
    metadata = ""
    if kind == "Markdown":
        from itertools import chain

        first = list(islice(numbered, 1))
        if first and first[0][1].strip() == "---":
            for item in islice(numbered, 100):
                if item[1].strip() == "---":
                    info = {}
                    for _, line in first[1:]:
                        k, _, v = line.partition(":")
                        if k in ("title", "created", "updated", "folder"):
                            info[k] = v.strip().strip("\"'")
                    default = info.get("title") or default
                    metadata = " ".join(info.values())
                    first = []
                    break
                first.append(item)
        numbered = chain(first, numbered)
    heading = default
    pattern = re.compile(HEADINGS.get(kind, r"(?!)"))
    chunk = ""
    start = 1
    for number, line in numbered:
        if "\0" in line:
            raise ValueError("Binary content")
        header = pattern.match(line[:500])
        if chunk and (header or len(chunk) + len(line) > 1250 or number - start >= 32):
            if chunk.strip():
                yield Passage(
                    heading,
                    chunk.rstrip("\n"),
                    start,
                    number - 1,
                    context=metadata,
                    **coords,
                )
            chunk = ""
        if header:
            heading = header.group(1).strip()[:200]
        if not chunk:
            start = number
        while len(line) > 1250:
            yield Passage(
                heading, line[:1250], number, number, context=metadata, **coords
            )
            line = line[1250:]
        chunk += line
    if chunk.strip():
        yield Passage(
            heading, chunk.rstrip("\n"), start, number, context=metadata, **coords
        )


def extract(path: Path, warnings):
    kind = KINDS[path.suffix.lower()]
    if kind in DOCUMENTS:
        yield from sections(document_lines(path, kind), kind, path.stem)
    elif kind == "PDF":
        from pypdf import PdfReader

        with path.open("rb") as f:
            pdf = PdfReader(f)
            if pdf.is_encrypted:
                raise ValueError("Password-protected PDF")
            title = (pdf.metadata.title if pdf.metadata else None) or path.stem
            for n, page in enumerate(pdf.pages, 1):
                try:
                    body = page.extract_text()
                    if not body.strip():
                        warnings.append(f"Page {n} has no selectable text")
                    yield from sections(
                        body.splitlines(True), kind, str(title)[:200], page=n
                    )
                except Exception:
                    warnings.append(f"Cannot read page {n}")
    elif kind == "Jupyter":
        for i, ident, typ, body in notebook(path):
            yield from sections(
                body.splitlines(True),
                "Markdown" if typ == "markdown" else "Python",
                path.stem,
                cell=i,
                cell_id=ident,
            )
    else:
        with path.open(encoding="utf-8-sig") as f:
            yield from sections(f, kind, path.stem)
