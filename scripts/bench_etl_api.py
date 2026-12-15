"""End-to-end ETL benchmark through the running SynthForge backend.

Measures what a user of the web app waits for: preview latency, run throughput (generate, plant defects,
write every format, validate, reconcile) and the validator's recall and precision against the anomaly ledger.

Start the backend first (PYTHONPATH=code/src python -m synthforge.api), then:

    python scripts/bench_etl_api.py                 # ETL, small and big samples
    python scripts/bench_etl_api.py --sizes big     # big sample only
    python scripts/bench_etl_api.py --mode form     # another mode
    python scripts/bench_etl_api.py --json out.json # also save raw numbers

Needs httpx (already a backend dependency). Nothing here writes to the repo; runs land in the backend's run folder.
"""
from __future__ import annotations

import argparse
import json
import time

import httpx


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def timed(call, n: int) -> dict:
    """p50/p95 milliseconds of n calls."""
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        call().raise_for_status()
        ts.append((time.perf_counter() - t) * 1000)
    return {"p50_ms": round(pct(ts, 50), 1), "p95_ms": round(pct(ts, 95), 1), "calls": n}


def request_body(c: httpx.Client, mode: str, size: str) -> dict:
    schema = c.get(f"/api/samples/{mode}/schema").json()
    scenario = c.get(f"/api/samples/{mode}/scenario", params={"size": size}).json()
    return {"mode": mode, "schema": schema, "scenario": scenario}


def run(c: httpx.Client, body: dict) -> dict:
    """Start a run, poll until it ends, then read its report summary."""
    t0 = time.perf_counter()
    run_id = c.post("/api/runs", json=body).json()["runId"]
    while True:
        s = c.get(f"/api/runs/{run_id}/status").json()
        if s["state"] != "running":
            break
        time.sleep(0.05)
    wall = time.perf_counter() - t0
    out = {"run_id": run_id, "state": s["state"], "rows": s["rowsTotal"], "seconds": round(s["elapsedMs"] / 1000, 2),
           "wall_seconds": round(wall, 2), "rows_per_second": round(s["rowsTotal"] / max(s["elapsedMs"] / 1000, 1e-6))}
    if s["state"] != "succeeded":
        out["message"] = s.get("message")
        return out
    summary = c.get(f"/api/runs/{run_id}/report").json()["summary"]
    planted = summary["deliberate_failures_expected"]
    missed = summary["missed_defects"]
    unexplained = summary["unexplained_findings"]
    caught = planted - missed
    out.update({
        "status": summary["status"],
        "planted_defects": planted,
        "missed_defects": missed,
        "unexplained_findings": unexplained,
        "recall": round(caught / planted, 4) if planted else None,
        "precision": round(caught / (caught + unexplained), 4) if caught + unexplained else None,
    })
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--mode", default="etl", choices=["etl", "pipeline", "api", "form"])
    ap.add_argument("--sizes", nargs="+", default=["small", "big"], choices=["small", "big"])
    ap.add_argument("--preview-calls", type=int, default=15)
    ap.add_argument("--json", help="write the raw results to this file")
    args = ap.parse_args()

    c = httpx.Client(base_url=args.base, timeout=900)
    c.get("/health").raise_for_status()
    results: dict = {"mode": args.mode, "health": timed(lambda: c.get("/health"), 200)}

    small = request_body(c, args.mode, "small")
    c.post("/api/preview/defects", json=small).raise_for_status()  # warm-up
    results["preview_defects"] = timed(lambda: c.post("/api/preview/defects", json=small), args.preview_calls)
    results["preview_clean"] = timed(lambda: c.post("/api/preview/clean", json=small), args.preview_calls)

    for size in args.sizes:
        body = small if size == "small" else request_body(c, args.mode, size)
        results[f"run_{size}"] = run(c, body)

    print(f"\nSynthForge benchmark, mode {args.mode}")
    print(f"  health check          p50 {results['health']['p50_ms']} ms")
    for k in ("preview_defects", "preview_clean"):
        r = results[k]
        print(f"  {k.replace('_', ' '):<21} p50 {r['p50_ms']} ms, p95 {r['p95_ms']} ms ({r['calls']} calls)")
    for size in args.sizes:
        r = results[f"run_{size}"]
        if r["state"] != "succeeded":
            print(f"  run {size:<5} {r['state']}: {r.get('message')}")
            continue
        print(f"  run {size:<5} {r['rows']:>7,} rows in {r['seconds']} s = {r['rows_per_second']:,} rows/s; "
              f"{r['planted_defects']:,} planted, {r['missed_defects']} missed, {r['unexplained_findings']} unexplained; "
              f"recall {r['recall']:.2%}, precision {r['precision']:.2%}; report {r['status']}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
