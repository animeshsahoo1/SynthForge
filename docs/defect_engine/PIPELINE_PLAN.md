# Pipeline mode plan (defect engine, phases 22 to 26)

Branch `arpit/pipeline`, from `main` at `1cc79c1`. One commit per phase; push at the end.
Needs from other modules: [req_for_pipeline.md](req_for_pipeline.md).

## Starting point
Main already runs sample P03 and the team's greenhouse stream with a PASS (batch, delivery, drift and row defects).
Probing other configs found crashes, undetectable anomalies, ignored boundary cases and thin profile handling.

## Phases

| Phase | Work |
|---|---|
| 22 Clear refusals | unknown ids, bad or missing batches, colliding batch defects: a reason, never a crash; delivery without `to_batch` gets one |
| 23 Detectable anomalies | a spike, gap, shift or outlier is placed only when its check can find it; the shift sized from the check; outliers kept off it |
| 24 Profile budget | place what fits with few batches; settle the `MALFORMED_DATE` "no compatible target" question; quality-mix precedence |
| 25 Boundary cases | on delivered, untouched events without moving them between batches; R01 edge `ingest_time == event_time` |
| 26 Script, tests, docs | `scripts/run_pipeline_pack.py`, end-to-end tests on a new mock stream with an independent checker, module note |

## Progress

| Phase | Status | Handover |
|---|---|---|
| 22 Clear refusals | done | handovers/PHASE_22.md |
| 23 Detectable anomalies | done (stream outliers wait on N1) | handovers/PHASE_23.md |
| 24 Profile budget | done | handovers/PHASE_24.md |
| 25 Boundary cases | done | handovers/PHASE_25.md |
| 26 Script, tests, docs | done | handovers/PHASE_26.md |
