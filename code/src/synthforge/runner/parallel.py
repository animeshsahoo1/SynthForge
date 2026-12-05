"""Parallel generation: an entity's rows are made in chunks by a pool of processes and handed on in order.

Only generation runs in parallel (it is most of the time). Injection, writing and the manifest stay in
the main process and see exactly the same rows in the same order, so the output is byte for byte the
same as a single-process run.

It is used when the generator offers two optional functions (module 1 can add them later):
  volume(schema, config, entity) -> int                          rows the entity will have
  generate_chunk(schema, config, entity, start, stop) -> rows   rows number start..stop-1, seeded per row
and `config.runner.workers` > 1. Otherwise the runner falls back to the normal single-process path.
At most `2 x workers` chunks are in flight, so memory stays bounded however many rows there are.
"""

from __future__ import annotations

import os
from collections import deque
from concurrent.futures import Executor, ProcessPoolExecutor
from typing import Any, Callable, Iterator, Mapping

DEFAULT_CHUNK_ROWS = 10_000


def worker_count(config: Mapping[str, Any]) -> int:
    """config.runner.workers: an int >= 1 (default 1); 'auto' = CPU count; capped at the CPU count."""
    raw = (config.get("runner") or {}).get("workers", 1)
    cpus = os.cpu_count() or 1
    if raw == "auto":
        return cpus
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
        return 1
    return min(raw, cpus)


def chunk_rows(config: Mapping[str, Any]) -> int:
    raw = (config.get("runner") or {}).get("chunk_rows", DEFAULT_CHUNK_ROWS)
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 1 else DEFAULT_CHUNK_ROWS


def chunks(total: int, size: int) -> list[tuple[int, int]]:
    return [(start, min(start + size, total)) for start in range(0, max(total, 0), size)]


def _make_chunk(generate_chunk: Callable, schema: Mapping, config: Mapping, entity: str,
                start: int, stop: int) -> list[dict]:
    return list(generate_chunk(schema, config, entity, start, stop))


def parallel_rows(pool: Executor, generate_chunk: Callable, schema: Mapping[str, Any],
                  config: Mapping[str, Any], entity: str, total: int, size: int,
                  in_flight: int) -> Iterator[dict]:
    """Rows 0..total-1 in order, generated `size` at a time on the pool, at most `in_flight` chunks ahead."""
    pending: deque = deque()
    todo = iter(chunks(total, size))
    try:
        for start, stop in todo:
            pending.append(pool.submit(_make_chunk, generate_chunk, schema, config, entity, start, stop))
            if len(pending) >= in_flight:
                break
        while pending:
            rows = pending.popleft().result()       # in order; re-raises a worker's error here
            nxt = next(todo, None)
            if nxt is not None:
                pending.append(pool.submit(_make_chunk, generate_chunk, schema, config, entity, *nxt))
            yield from rows
    finally:
        for fut in pending:                         # consumer stopped early or an error: drop the rest
            fut.cancel()


def make_pool(workers: int) -> ProcessPoolExecutor:
    return ProcessPoolExecutor(max_workers=workers)
