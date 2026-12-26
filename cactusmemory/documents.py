"""Opt-in document readers. No extraction to disk, external resources or HTML rendering."""

from html.parser import HTMLParser
from zipfile import ZipFile

from defusedxml import ElementTree
from striprtf.striprtf import rtf_to_text

DOCUMENTS = {"Word", "OpenDocument", "RTF", "EPUB", "HTML"}
LIMIT = 16 * 1024**2


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "head"}:
            self.hidden += 1
        elif tag in {"p", "div", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "head"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def html_text(data):
    parser = PlainHTML()
    parser.feed(data.decode("utf-8-sig"))
    parser.close()
    return "".join(parser.parts)


def document_lines(path, kind):
    if path.stat().st_size > 64 * 1024**2:
        raise ValueError("Document exceeds 64 MiB")
    if kind in {"HTML", "RTF"}:
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("Document text exceeds 16 MiB")
        if kind == "RTF":
            text = rtf_to_text(data.decode("latin1"))
        else:
            text = html_text(data)
        yield from text.splitlines(True)
        return

    with ZipFile(path) as book:
        if kind == "EPUB":
            members = sorted(
                n
                for n in book.namelist()
                if n.lower().endswith((".html", ".htm", ".xhtml"))
            )
        else:
            members = ["word/document.xml" if kind == "Word" else "content.xml"]
        if not members or len(members) > 2000:
            raise ValueError("Missing text or too many document sections")
        remaining = LIMIT
        for member in members:
            with book.open(member) as stream:
                data = stream.read(remaining + 1)
            remaining -= len(data)
            if remaining < 0:
                raise ValueError("Expanded document text exceeds 16 MiB")
            if kind == "EPUB":
                yield f"[{member}]\n"
                yield from (html_text(data) + "\n").splitlines(True)
                continue
            root = ElementTree.fromstring(data, forbid_dtd=True)
            for node in root.iter():
                if node.tag.split("}")[-1] in {"p", "h"}:
                    yield " ".join("".join(node.itertext()).splitlines()) + "\n"
