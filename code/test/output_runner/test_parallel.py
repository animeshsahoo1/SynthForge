"""Module 3 parallel generation: same bytes as one process, bounded memory, errors surface, clean fallback."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import pytest

from synthforge.runner import Stages, run, standins
from synthforge.runner.parallel import chunk_rows, chunks, parallel_rows, worker_count

SCHEMA = {"schema_id": "par", "entities": [
    {"name": "parents", "primary_key": ["id"], "fields": [{"name": "id", "type": "uuid", "required": True},
                                                          {"name": "amount", "type": "decimal", "scale": 2}]},
    {"name": "children", "primary_key": ["id"], "fields": [{"name": "id", "type": "uuid", "required": True},
                                                           {"name": "pid", "type": "uuid"},
                                                           {"name": "at", "type": "timestamp"},
                                                           {"name": "loc", "type": "object",
                                                            "fields": [{"name": "city", "type": "string"}]}]},
    {"name": "empty", "fields": [{"name": "x", "type": "integer"}]},
], "relationships": [{"parent": "parents", "parent_key": ["id"], "child": "children", "child_key": ["pid"]}]}


def config(workers, formats=("csv", "json", "sql"), **runner):
    return {"config_id": "P", "seed": 11, "volume": {"parents": 37, "children": 101, "empty": 0},
            "outputs": {"formats": list(formats)}, "runner": dict(runner, workers=workers)}


# ---------------------------------------------------------------- settings

@pytest.mark.parametrize("raw,want", [(None, 1), (1, 1), (0, 1), (-3, 1), ("4", 1), (True, 1), (2.5, 1), (2, 2)])
def test_worker_count(raw, want):
    cfg = {} if raw is None else {"runner": {"workers": raw}}
    assert worker_count(cfg) == want


def test_worker_count_auto_and_cap(monkeypatch):
    monkeypatch.setattr("os.cpu_count", lambda: 3)
    assert worker_count({"runner": {"workers": "auto"}}) == 3
    assert worker_count({"runner": {"workers": 64}}) == 3
    monkeypatch.setattr("os.cpu_count", lambda: None)
    assert worker_count({"runner": {"workers": 8}}) == 1


def test_chunk_settings_and_split():
    assert chunk_rows({}) == 10_000 and chunk_rows({"runner": {"chunk_rows": 7}}) == 7
    assert chunk_rows({"runner": {"chunk_rows": 0}}) == 10_000 and chunk_rows({"runner": {"chunk_rows": "9"}}) == 10_000
    assert chunks(0, 5) == [] and chunks(-1, 5) == []
    assert chunks(1, 5) == [(0, 1)] and chunks(10, 5) == [(0, 5), (5, 10)]
    assert chunks(11, 5) == [(0, 5), (5, 10), (10, 11)] and chunks(3, 1) == [(0, 1), (1, 2), (2, 3)]


# ---------------------------------------------------------------- ordered merge

@pytest.mark.parametrize("total,size,in_flight", [(0, 4, 2), (1, 4, 2), (10, 3, 1), (25, 5, 4), (25, 100, 3),
                                                  (17, 1, 8)])
def test_parallel_rows_match_sequential(total, size, in_flight):
    cfg = {"seed": 5, "volume": {"children": total}}
    want = list(standins.generate(SCHEMA, cfg, "children"))
    with ThreadPoolExecutor(4) as pool:
        got = list(parallel_rows(pool, standins.generate_chunk, SCHEMA, cfg, "children", total, size, in_flight))
    assert got == want and [r["_row_id"] for r in got] == list(range(total))


class CountingPool:
    """Runs work at once, and records how many chunks were submitted but not yet taken."""

    def __init__(self):
        self.submitted = self.taken = self.peak = 0

    def submit(self, fn, *args):
        self.submitted += 1
        self.peak = max(self.peak, self.submitted - self.taken)
        fut = Future()
        fut.set_result(fn(*args))
        pool = self

        class Tracked:
            def result(self_inner):
                pool.taken += 1
                return fut.result()

            def cancel(self_inner):
                return False
        return Tracked()


def test_memory_is_bounded_by_in_flight():
    pool = CountingPool()
    cfg = {"seed": 1}
    n = sum(1 for _ in parallel_rows(pool, standins.generate_chunk, SCHEMA, cfg, "children", 1000, 10, 3))
    assert n == 1000 and pool.submitted == 100 and pool.peak <= 3


def failing_chunk(schema, config, entity, start, stop):
    if start >= 20:
        raise RuntimeError(f"chunk {start} broke")
    return standins.generate_chunk(schema, config, entity, start, stop)


def test_worker_error_reaches_the_caller():
    with ThreadPoolExecutor(2) as pool:
        it = parallel_rows(pool, failing_chunk, SCHEMA, {"seed": 1}, "children", 100, 10, 2)
        got = []
        with pytest.raises(RuntimeError, match="chunk 20 broke"):
            for row in it:
                got.append(row)
        assert len(got) == 20                               # rows before the bad chunk were delivered in order


def test_stopping_early_cancels_pending_work():
    with ThreadPoolExecutor(1) as pool:
        it = parallel_rows(pool, standins.generate_chunk, SCHEMA, {"seed": 1}, "children", 10_000, 10, 4)
        first = [next(it) for _ in range(5)]
        it.close()                                          # consumer stops: finally-block cancels the rest
    assert [r["_row_id"] for r in first] == [0, 1, 2, 3, 4]


# ---------------------------------------------------------------- runner

def test_runner_parallel_gives_identical_pack(tmp_path):
    formats = ("csv", "json", "jsonl", "sql", "xml", "xlsx", "sqlite")
    one = run(SCHEMA, config(1, formats), tmp_path / "one")
    four = run(SCHEMA, config(4, formats, chunk_rows=7), tmp_path / "four")
    assert four.manifest["fingerprint"] == one.manifest["fingerprint"]
    assert four.manifest["record_counts"] == {"parents": 37, "children": 101, "empty": 0}
    for f in one.files:
        rel = Path(f["path"]).relative_to(one.pack_root)
        assert (four.pack_root / rel).read_bytes() == Path(f["path"]).read_bytes(), rel


def test_runner_parallel_without_cache_regenerates_identically(tmp_path):
    one = run(SCHEMA, config(1, cache_rows_up_to=0), tmp_path / "a")
    many = run(SCHEMA, config(3, cache_rows_up_to=0, chunk_rows=10), tmp_path / "b")
    assert many.manifest["fingerprint"] == one.manifest["fingerprint"]


def plain_generate(schema, config, entity):           # a generator with no chunk support
    return standins.generate(schema, config, entity)


def marked_chunk(schema, config, entity, start, stop):
    for row in standins.generate_chunk(schema, config, entity, start, stop):
        row["_chunk_marker"] = True                       # meta key: never written, but visible to inject
        yield row


def test_custom_generate_without_chunks_falls_back(tmp_path):
    stages = Stages(generate=plain_generate)
    assert stages.generate_chunk is None and stages.volume is None
    res = run(SCHEMA, config(4), tmp_path / "p", stages=stages)
    assert res.manifest["fingerprint"] == run(SCHEMA, config(1), tmp_path / "q").manifest["fingerprint"]


def test_custom_chunk_functions_are_used(tmp_path):
    seen = []

    def inject(schema, cfg, plan, entity, rows):
        def tap():
            for r in rows:
                seen.append(r.get("_chunk_marker", False))
                yield r
        return tap(), []

    stages = Stages(generate=plain_generate, generate_chunk=marked_chunk, volume=standins.volume, inject=inject)
    run(SCHEMA, config(2, ("csv",)), tmp_path / "p", stages=stages)
    assert seen and all(seen)


def broken_inject(schema, cfg, plan, entity, rows):
    raise ValueError("inject failed")


def test_errors_in_main_process_still_shut_the_pool(tmp_path):
    with pytest.raises(ValueError, match="inject failed"):
        run(SCHEMA, config(2), tmp_path / "p", stages=Stages(inject=broken_inject))
