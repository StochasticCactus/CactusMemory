"""Report possible private material by revision and path, never print matched values."""

import re
import subprocess
import sys

SENSITIVE = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    rb"(?:gh[pousr]_|hf_|sk-|github_pat_)[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|"
    rb"(?:password|api[_-]?key|secret|access[_-]?token)\s*[:=]\s*['\"][^'\"]{8,}|"
    rb"https?://[^/\s:@]+:[^/\s@]+@|/(?:home|Users)/[^/\s]+/|"
    rb"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}",
    re.I,
)
PRIVATE_PATH = re.compile(
    rb"(?:^|/)(?:\.env(?:\..*)?|id_rsa|id_ed25519|settings\.json|build-model)(?:/|$)|"
    rb"\.(?:db|sqlite3?|pem|key|p12|onnx|xtc|trr|tpr|ipynb|pdf|zip|gz)$",
    re.I,
)


def git(*args):
    return subprocess.check_output(["git", *args])


def audit():
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise RuntimeError("Fetch full history before auditing")
    commits = git("rev-list", "--all").splitlines()
    seen = set()
    flagged = 0
    for revision in commits:
        ref = revision.decode()
        if SENSITIVE.search(git("show", "-s", "--format=%B", ref)):
            print(ref[:12], "Review commit message")
            flagged += 1
        for entry in git("ls-tree", "-rz", ref).split(b"\0"):
            if not entry:
                continue
            meta, path = entry.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if (path, oid) in seen:
                continue
            seen.add((path, oid))
            if kind != b"blob" or mode == b"120000" or PRIVATE_PATH.search(path):
                reason = "Review file"
            elif int(git("cat-file", "-s", oid)) > 2_000_000:
                reason = "Review large file"
            else:
                data = git("cat-file", "blob", oid)
                if b"\0" in data:
                    if path.startswith(b"docs/screens/") and path.endswith(b".png"):
                        print(ref[:12], "Inspect screenshot manually", repr(path))
                        continue
                    reason = "Review binary"
                elif SENSITIVE.search(data):
                    reason = "Review possible private content"
                else:
                    continue
            print(ref[:12], reason, repr(path))
            flagged += 1
    print(
        f"Checked {len(commits)} commits and {len(seen)} file versions. Flags {flagged}"
    )
    return int(flagged > 0)


if __name__ == "__main__":
    sys.exit(audit())
