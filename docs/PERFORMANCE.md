# Performance

Target from the problem setter: **100,000+ rows in under 30 seconds**.

## How to measure

```bash
PYTHONPATH=code/src python scripts/bench.py 100000 csv
PYTHONPATH=code/src python scripts/bench.py 100000 csv json jsonl sql
```

The script runs the whole runner (generate → inject → write → manifest) on one 10-field table
(UUID, integer, decimal, category, timestamp, date, boolean, email, string, nested object), single process.

## Results (measured)

Machine: Apple silicon laptop (arm64), Python 3.12.13, single process. Stage functions: the runner's
stand-ins for generation and injection (the real generator will replace them, so re-measure after integration).

| Rows | Formats | Seconds | Output size |
|---|---|---|---|
| 100,000 | CSV | 6.7 | 13.7 MB |
| 100,000 | JSON | 7.3 | 34.8 MB |
| 100,000 | JSON Lines | 7.3 | 28.9 MB |
| 100,000 | SQL INSERT | 6.8 | 32.0 MB |
| 100,000 | CSV + JSON + JSONL + SQL | 10.2 | 109.3 MB |
| 100,000 | SQLite database + PostgreSQL script | 7.5 | 46.1 MB |
| 100,000 | XLSX + XML | 10.4 | 52.3 MB |

Where the time goes (100,000 rows): writing CSV takes 0.8 s, JSON 1.4 s, JSON Lines 1.3 s. The rest is generation,
so faster generation gives the largest gain.

## Design choices

- **Streaming writers.** Rows go to disk one at a time; a file's SHA-256 is computed while it is written.
- **Generate once, write every format.** An entity of up to 200,000 rows (`config.runner.cache_rows_up_to`) is
  generated once and reused for all formats. Larger entities are never held in memory: generation is seeded, so each
  extra format regenerates them and produces identical rows.
- **Same output however it is produced.** A test checks that the cached path and the regenerate path give the same
  pack fingerprint.

## Next steps (not built)

- Parallel generation in chunks (process pool), with per-chunk seeds so output is unchanged.
- Re-measure with the real generator, injector and validator after integration.
