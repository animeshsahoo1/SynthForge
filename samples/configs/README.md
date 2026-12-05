# Four reusable sample configurations

All definitions are Team T38's own and fictional. Run one with `python scripts/make_pack.py samples/configs/<file>.json`, check it first with `python -m synthforge.planner.preflight samples/configs/<file>.json`, or save it with `python -m synthforge.store save samples/configs/<file>.json`.

| File | Use case | Mode | Schema | Shows |
|---|---|---|---|---|
| `etl_library_loans.json` | Relational ETL | dataset | `samples/etl/library_loans.canonical.json` (also SQL DDL) | 6 tables, 1:1, 1:N, optional parent, derived product and sum, compare and conditional rules, quality mix at dataset and entity level, an outlier anomaly |
| `pipeline_greenhouse_readings.json` | Streaming / pipeline events | pipeline | `samples/pipeline/greenhouse_readings.v1.canonical.json` -> `v2` | 12 hourly batches, checkpoint ids, missing batch, volume spike, timestamp gap, distribution shift, duplicates, late events, schema drift (percent to ratio, new field), a status-dependent rule |
| `api_hotel_bookings.json` | API payloads | api | `samples/api/hotel_bookings.canonical.json` (also OpenAPI) | valid and invalid requests (one defect each), a mixed batch, response bodies, response-contract cases, expected validation outcomes |
| `form_workshop_signup.json` | Web application form | dataset | `samples/form/workshop_signup.canonical.json` | boundary values that must pass, conditional and status-dependent fields, minimum age, our own defect types, a clean twin of the data |

`etl_library_loans.json` and `api_hotel_bookings.json` are copies of `samples/etl/config_defects.json` and `samples/api/api_hotel_bookings_negative.json` (a test keeps them equal).

## Large-volume variants

`samples/<mode>/config_big.json` (etl, pipeline, api, form) keep each use case's schema and defect types at a large volume, for load and screen testing. They are written by `python scripts/make_big_samples.py` and checked by `code/test/gaps/test_demos.py`.

| Mode | Volume | Pack time (this laptop) | Validator |
|---|---|---|---|
| etl | 100 publishers, 5,000 books, 8,000 members, about 38,000 child rows | about 1 min | PASS, ledger 8,512 |
| pipeline | 24 hourly batches x 500 events | 4 s | PASS, ledger 7,484 |
| api | 2,000 valid requests plus every defect type x 20 | 2 s | PASS, ledger 387 |
| form | 20,000 sign-ups | about 1 min | PASS, ledger 1,407 |

Run one with `python scripts/make_pack.py samples/etl/config_big.json`.
