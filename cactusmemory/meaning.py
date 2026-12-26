"""The installer is the only network client. Inference consumes verified bytes only."""

import errno
import hashlib
import heapq
import os
import shutil
import ssl
import tempfile
import threading
import time
import urllib.request
from dataclasses import dataclass
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError

import certifi

from .store import Cancelled, symbol_context

REV = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
# E5 cosine scores cluster high even for unrelated topics. Require a strong
# lead before admitting weaker neighbors. See docs/verification.md.
MIN_BEST = 0.818
MIN_NEIGHBOR = 0.800
FILES = {
    "onnx/model.onnx": (
        470268510,
        "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665",
    ),
    "tokenizer.json": (
        17082730,
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
}


@dataclass(frozen=True)
class InstallProgress:
    message: str
    received: int = 0
    total: int = 0

    @property
    def percentage(self):
        return min(99, 100 * self.received // self.total) if self.total else 0

    @property
    def summary(self):
        if not self.total:
            return self.message
        return f"{self.message} · {self.percentage}% · {self.received / 1e6:.1f} of {self.total / 1e6:.1f} MB"


def install_error(exc, local=False):
    """Show a useful action without echoing local paths or signed redirect URLs."""
    if isinstance(exc, HTTPError):
        return f"Hugging Face returned HTTP {exc.code}. Retry later or install from a folder."
    cause = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(cause, ssl.SSLError):
        reason = (
            getattr(cause, "verify_message", None)
            or getattr(cause, "reason", None)
            or "TLS error"
        )
        return f"Secure connection failed ({reason}). Check the system clock and trusted certificates."
    if isinstance(cause, TimeoutError):
        return "Download timed out. Check your connection and retry."
    if isinstance(cause, (ConnectionError, IncompleteRead)) or isinstance(
        exc, URLError
    ):
        return "Could not download from Hugging Face. Check your connection or install from a folder."
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return "Not enough disk space. Free at least 488 MB and retry."
    if isinstance(exc, FileNotFoundError) and not local:
        return "A download component is missing. Reinstall CactusMemory or install the model from a folder."
    if isinstance(exc, FileNotFoundError):
        return "Choose a folder containing tokenizer.json and onnx/model.onnx."
    if isinstance(exc, ValueError):
        return "Model files were incomplete or failed verification. Retry or choose a verified copy."
    return (
        "Model installation failed. Check file permissions and disk space, then retry."
    )


def tls_context():
    # A bundled OpenSSL may use a different default CA path from the host.
    context = ssl.create_default_context()
    if not (os.getenv("SSL_CERT_FILE") or os.getenv("SSL_CERT_DIR")):
        for path in (
            "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
            "/etc/pki/tls/certs/ca-bundle.crt",
            "/etc/ssl/certs/ca-certificates.crt",
        ):
            if Path(path).is_file():
                context.load_verify_locations(cafile=path)
                break
        # A frozen runtime may point to an empty trust store. Retain system
        # and explicitly configured roots, and never disable TLS validation.
        if context.cert_store_stats()["x509_ca"] == 0:
            context.load_verify_locations(cafile=certifi.where())
    return context


def _download(name):
    return urllib.request.urlopen(
        f"https://huggingface.co/intfloat/multilingual-e5-small/resolve/{REV}/{name}",
        timeout=20,
        context=tls_context(),
    )


def install(target, source, stop, progress):
    total = sum(size for size, _ in FILES.values())
    completed = 0
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        for name, (size, digest) in FILES.items():
            if stop():
                raise Cancelled
            filename = Path(name).name
            stage = (
                f"Opening {filename}…"
                if source
                else f"Connecting to Hugging Face for {filename}…"
            )
            progress(InstallProgress(stage, completed, total))
            out = Path(tmp) / name
            out.parent.mkdir(exist_ok=True)
            src = (source / name).open("rb") if source else _download(name)
            label = ("Copying " if source else "Downloading ") + filename
            last = None
            h = hashlib.sha256()
            with src, out.open("wb") as f:
                # read1 returns available bytes without waiting for a whole block.
                while True:
                    if stop():
                        raise Cancelled
                    block = src.read1(256 * 1024)
                    if not block:
                        break
                    f.write(block)
                    h.update(block)
                    if f.tell() > size:
                        raise ValueError("Unexpected model size")
                    now = time.monotonic()
                    if last is None or now - last >= 0.12 or f.tell() == size:
                        progress(InstallProgress(label, completed + f.tell(), total))
                        last = now
            if stop():
                raise Cancelled
            progress(
                InstallProgress(
                    f"Verifying {filename}…", completed + out.stat().st_size, total
                )
            )
            if out.stat().st_size != size or h.hexdigest() != digest:
                raise ValueError("Model verification failed")
            completed += size
        if stop():
            raise Cancelled
        if target.exists():
            shutil.rmtree(target)
        os.replace(tmp, target)


class Model:
    def __init__(self, folder):
        self.folder = folder
        self.session = None
        self.lock = threading.Lock()
        self.last = 0
        self.warmup = 0

    def release(self, idle=0):
        with self.lock:
            if time.monotonic() - self.last >= idle:
                self.tokenizer = self.session = None

    def load(self):
        with self.lock:
            if self.session is None:
                start = time.monotonic()
                import onnxruntime as ort
                from tokenizers import Tokenizer

                for name, (_, expected) in FILES.items():
                    with (self.folder / name).open("rb") as f:
                        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                            raise ValueError("Invalid model")
                tokenizer = Tokenizer.from_file(str(self.folder / "tokenizer.json"))
                tokenizer.enable_truncation(max_length=512)
                tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
                options = ort.SessionOptions()
                options.intra_op_num_threads = 2
                options.inter_op_num_threads = 1
                options.add_session_config_entry("session.intra_op.allow_spinning", "0")
                self.tokenizer = tokenizer
                self.session = ort.InferenceSession(
                    str(self.folder / "onnx/model.onnx"),
                    options,
                    providers=["CPUExecutionProvider"],
                )
                self.warmup = time.monotonic() - start
            self.last = time.monotonic()
            return self.tokenizer, self.session

    def encode(self, texts, query=False):
        import numpy as np

        tok, sess = self.load()
        enc = tok.encode_batch(
            [("query: " if query else "passage: ") + s for s in texts]
        )
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        inputs = {
            "input_ids": np.array([e.ids for e in enc], dtype=np.int64),
            "attention_mask": mask,
            "token_type_ids": np.zeros_like(mask),
        }
        hidden = sess.run(None, {i.name: inputs[i.name] for i in sess.get_inputs()})[0]
        vectors = (hidden * mask[:, :, None].astype("float32")).sum(1) / mask.sum(
            1, keepdims=True
        )
        return (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).astype(
            "float32"
        )

    def fill(self, con, stop, progress):
        cursor = 0
        total = 0
        remaining = con.execute(
            """SELECT count(DISTINCT p.digest) FROM passages p
            WHERE NOT EXISTS(SELECT 1 FROM vectors v WHERE v.digest=p.digest AND revision=?)""",
            (REV,),
        ).fetchone()[0]
        while True:
            if stop():
                raise Cancelled
            batch = con.execute(
                """SELECT id,digest,title,context,body,path FROM passages p WHERE id>?
                AND NOT EXISTS(SELECT 1 FROM vectors v WHERE v.digest=p.digest AND revision=?)
                ORDER BY id LIMIT 12""",
                (cursor, REV),
            ).fetchall()
            if not batch:
                return
            cursor = batch[-1][0]
            texts = {r[1]: f"{r[2]} {r[3]}\n{r[4]}" for r in batch}
            vectors = self.encode(list(texts.values()))
            # Average a natural-language symbol/module representation with the
            # complete source for code. Long expressions can obscure the name.
            symbols = {r[1]: symbol_context(r[5], r[2]) for r in batch}
            indices = [i for i, digest in enumerate(texts) if symbols[digest]]
            if indices:
                import numpy as np

                labels = [symbols[d] for d in texts if symbols[d]]
                mixed = vectors[indices] + self.encode(labels)
                vectors[indices] = mixed / np.linalg.norm(mixed, axis=1, keepdims=True)
            if stop():
                raise Cancelled
            with con:
                con.executemany(
                    "INSERT OR IGNORE INTO vectors VALUES(?,?,?)",
                    (
                        (d, REV, v.astype("<f2").tobytes())
                        for d, v in zip(texts, vectors)
                    ),
                )
            total += len(texts)
            progress(
                f"Search by meaning · {100 * total // max(1, remaining)}% · {total} passages"
            )

    def batches(self, con, stop, filtered):
        import numpy as np

        rows = con.execute(
            """SELECT p.id,v.vector FROM vectors v JOIN passages p
            ON p.digest=v.digest WHERE revision=?"""
            + (" AND in_scope(p.path)" if filtered else ""),
            (REV,),
        )
        while batch := rows.fetchmany(2048):
            if stop():
                raise Cancelled
            ids = np.fromiter(
                (row[0] for row in batch), dtype=np.int64, count=len(batch)
            )
            matrix = np.frombuffer(b"".join(r[1] for r in batch), dtype="<f2").reshape(
                len(batch), -1
            )
            yield ids, matrix

    def nearest(self, con, query, stop, filtered=False):
        import numpy as np

        vec = None
        best = []
        for ids, matrix in self.batches(con, stop, filtered):
            if stop():
                raise Cancelled
            if vec is None:
                vec = self.encode([query], query=True)[0]
                if stop():
                    raise Cancelled
            scores = np.einsum("ij,j->i", matrix, vec, dtype=np.float32)
            n = min(len(ids), 100)
            best = heapq.nlargest(
                100,
                best
                + [
                    (float(scores[i]), -int(ids[i]))
                    for i in np.argpartition(scores, -n)[-n:]
                ],
            )
        if not best or best[0][0] < MIN_BEST:
            return []
        cutoff = max(MIN_NEIGHBOR, best[0][0] - 0.06)
        return [-key for score, key in best if score >= cutoff]
