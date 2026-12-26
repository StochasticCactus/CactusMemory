"""Parse only known search operators. Leave symbols, LaTeX and paths intact."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .extract import CODE, KINDS, fold

TOKEN = re.compile(r'(?:[^\s"]|"[^"]*")+')
OPERATORS = {
    "type",
    "lang",
    "ext",
    "path",
    "before",
    "after",
    "date",
    "code",
    "exclude",
}
TRUE = {"yes", "true", "1"}
FALSE = {"no", "false", "0"}


class FilterError(ValueError):
    pass


@dataclass
class Query:
    text: str
    rules: list = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)

    def matches(self, path, stamp):
        ext = Path(path).suffix.lower()
        kind = KINDS.get(ext, "")
        for key, value, negative in self.rules:
            if key == "path":
                found = value in fold(path)
            elif key == "ext":
                found = ext == "." + value.lstrip(".")
            elif key == "code":
                found = (kind in CODE) == value
            elif key in {"type", "lang"}:
                found = (
                    kind in CODE
                    if value == "code"
                    else value == fold(kind) or value == ext.lstrip(".")
                )
            else:
                # The index already records mtime in ns. Never stat offline roots.
                try:
                    day = datetime.fromtimestamp(
                        int(stamp.split(":")[4]) // 10**9
                    ).date()
                except (ValueError, IndexError, OSError, OverflowError):
                    return False
                found = (
                    day >= value
                    if key == "after"
                    else day < value
                    if key == "before"
                    else day == value
                )
            if found == negative:
                return False
        return True


def parse(raw):
    raw = raw.strip()[:512]
    query = Query(raw)
    words = []
    for token in TOKEN.findall(raw):
        negative = (
            token.startswith("-") and len(token) > 1 and not token.startswith("--")
        )
        part = token[1:] if negative else token
        key, sep, arg = part.partition(":")
        key = key.lower()
        if not sep or key not in OPERATORS:
            if negative and (part[0].isalpha() or part[0] == '"'):
                value = fold(part.strip('"'))
                if value:
                    query.excluded.append(value)
            else:
                words.append(token)
            continue
        value = fold(arg.strip('"'))
        if not value:
            raise FilterError(f"Enter a value for {key}")
        if key == "exclude":
            key, negative = "path", True
        elif key in {"date", "before", "after"}:
            try:
                value = date.fromisoformat(value)
            except ValueError:
                raise FilterError("Use YYYY-MM-DD for dates") from None
        elif key == "code":
            if value not in TRUE | FALSE:
                words.append(arg)
            value = value not in FALSE
        query.rules.append((key, value, negative))
    if query.rules or query.excluded:
        query.text = " ".join(words)
    return query
