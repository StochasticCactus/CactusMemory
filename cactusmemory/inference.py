"""Keep native tokenizer and model initialization outside the Qt interpreter."""

import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import get_context

from .meaning import Model

CACHE_LIMIT = 80 * 1024**2

_worker = None


def _start(folder):
    global _worker
    _worker = Model(folder)


def _encode(texts, query):
    return _worker.encode(texts, query)


class DesktopModel(Model):
    """One lazy CPU model for both indexing and retrieval. No socket or service."""

    def __init__(self, folder):
        super().__init__(folder)
        self.cache = None

    def reset_cache(self, enabled=False):
        # A running search holds its original dict. Replacing it means a late
        # result can never repopulate the cache after a write or exclusion.
        self.cache = {} if enabled else None

    def batches(self, con, stop, filtered):
        cache = self.cache
        if filtered or cache is None:
            yield from super().batches(con, stop, filtered)
            return
        db = con.execute("PRAGMA database_list").fetchone()[2]
        if db in cache:
            yield from cache[db]
            return
        # IDs plus 384 float16 coordinates per passage. Stream larger libraries.
        if (
            not db
            or con.execute("SELECT count(*) FROM passages").fetchone()[0] * 776
            > CACHE_LIMIT
        ):
            yield from super().batches(con, stop, filtered)
            return
        chunks = []
        for chunk in super().batches(con, stop, filtered):
            if self.cache is cache:
                chunks.append(chunk)
            else:
                chunks.clear()
            yield chunk
        if self.cache is cache and not stop():
            cache.clear()
            cache[db] = chunks

    def encode(self, texts, query=False):
        with self.lock:
            if self.session is None:
                self.session = ProcessPoolExecutor(
                    max_workers=1,
                    mp_context=get_context("spawn"),
                    initializer=_start,
                    initargs=(self.folder,),
                )
            self.last = time.monotonic()
            pool = self.session
            try:
                future = pool.submit(_encode, texts, query)
            except BrokenProcessPool:
                self.session = None
                pool.shutdown(wait=False, cancel_futures=True)
                raise
        try:
            return future.result()
        except BrokenProcessPool:
            with self.lock:
                if self.session is pool:
                    self.session = None
                    pool.shutdown(wait=False, cancel_futures=True)
            raise

    def release(self, idle=0):
        with self.lock:
            if time.monotonic() - self.last < idle:
                return
            self.reset_cache(self.cache is not None)
            pool, self.session = self.session, None
        if pool is not None:
            pool.shutdown(cancel_futures=True)
