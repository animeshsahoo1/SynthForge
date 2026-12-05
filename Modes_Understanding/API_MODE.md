# API mode: what it is and how we build it

Requirement 12 of UC08. Reference pack: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/.../03_sample_packs/P04_appointments_api_negative/` (input config, output files, `expected_results.json`).

## What it is

API mode generates the traffic a web API would see: the requests sent to it and the responses it should give back, for both valid and invalid cases. A tester building or checking an API uses it to see whether the API accepts good requests and rejects bad ones for the right reason.

No running API is needed (FAQ Q27). We only produce the "question and expected answer" files.

## Simple example

An appointments API for a car garage. Its contract says `POST /v1/appointments` needs a `service_code` from a fixed list, `notes` of at most 300 characters, and `end_time` after `start_time`. Cases from sample pack P04:

| Case | What we send | Expected answer |
|---|---|---|
| API-002 | A normal booking | `201 Created`, with a new `appointment_id` |
| API-005 | `service_code: "TIRE_ROTATION"` (typo of allowed `TYRE_ROTATION`) | `422`, error `service_code:enum` |
| API-001 | `notes` with 301 characters | `422`, error `notes:length` |
| API-009 | `vehicle.make` set to `null` | `422`, error `vehicle.make:required` |

The tester sends the requests to their API and compares the real answers with ours. A mismatch is a bug in the API.

## Output files (from P04)

| File | Content |
|---|---|
| `requests.jsonl` | One line per request: `case_id`, `case_class` (valid or invalid), method, path, headers, body |
| `responses.jsonl` | Expected response for each request: `201` with the created record, or `422` with an `errors` list |
| `batch_request.json` / `batch_response.json` | One call (`POST /v1/appointments:batch`) with 8 items, and the `207` multi-status answer with a result per item |
| `response_contract_cases.jsonl` | Response bodies to test a client against the response schema: some conforming, some broken on purpose (for example a `201` without `appointment_id`) |
| `expected_validation_outcomes.csv` | The answer sheet: `case_id, endpoint, case_class, expected_status, expected_errors, config_rule_ids` |
| `anomaly_ledger.csv` | The usual ledger: original value, injected value and expected check for each invalid request |
| `manifest.json`, `quality_report.*` | As in the other modes |

Sample result: 20 single requests (8 valid, 12 invalid with one defect each), one batch of 8 (5 valid, 3 invalid), 4 response-contract cases (2 conforming, 2 not). All 17 expected validation errors were produced.

Error format used by the sample: `{"path": "notes", "check": "length", "message": "length 301 outside 0-300"}`, plus a `rule_id` for cross-field rules. We may choose our own layout (FAQ Q8) if it carries the same information.

## How it works inside our tool

1. **Read the request schema**, including nested objects (`vehicle.model_year`) and arrays (`add_ons`, at most 4 items).
2. **Generate valid request bodies** with the normal generator.
3. **Inject defects**, one per request, with the same injector as the other modes (too long, bad enum, null, wrong pattern, out of range, missing key, cross-field rule such as end before start).
4. **Compute the expected outcome** for each request: `201` for valid ones, `422` plus a list of `path:check` for invalid ones.
5. **Wrap** the requests into single calls, a batch call with per-item results, and response-contract cases.
6. **Write** the files and the answer sheet.
7. **Validate** by re-reading the written requests and checking that each invalid one fails the schema on exactly the check we named, and each valid one passes.

## What is different from normal mode

- **The output is a conversation.** Each case has a request and an expected response, not just a row.
- **Every invalid case carries its expected error**, as a field path plus a check name.
- **Two kinds of "missing".** `MISSING_FIELD` (key removed) and `NULL_VALUE` (key present, value null) are different defects, and both produce the `required` error (FAQ Q22).
- **Batch calls return a per-item result.** One request can mix good and bad items, and the `207` response must reflect each one.
- **Responses can be wrong on purpose**, to test a client that reads the API's replies.
- **Nested paths.** Defects and errors use dotted paths such as `vehicle.plate`.

## Design ideas for us

- **Reuse the injector.** API mode is the normal generator and injector with a different wrapper. A request is a record, and the `check` name in the ledger becomes the expected error.
- **One constraint to violation table** shared by the injector, boundary data and API mode (see `RESEARCH_PAPERS.md`, Schemathesis section). Each constraint has a `violate` function that breaks only that constraint.
- **`expected_status` and error list come from the same check that decides validity**, never typed by hand, so the answer sheet cannot disagree with the data.
- **Root cause only** (FAQ Q23). A malformed date reports `format` and skips range rules for that field.
- **Boundary cases that must pass**: a value exactly at the limit gets `201`, and is in the ledger as boundary, not bad.
- **Determinism**: ids such as `appointment_id` in expected responses come from the seeded generator, and every file is hashed in the manifest.
- **UI:** a request/response viewer, with valid and invalid cases side by side, doubles as the demo for requirement 12.

## Research support

- **Schemathesis** is the closest match. Invalid requests come from negating a constraint, and "a non-conforming request must get a 4xx, a conforming one a 2xx" is the property our `expected_status` encodes.
- **BART and DOMINO** back the rule that each invalid case breaks exactly one thing.
- **GouDa** adds the original and injected value in the ledger.

## Open questions

- Error format: keep the sample's `{path, check, message, rule_id}`, or our own.
- Number of cases per run for the demo (the sample has about 20 singles plus one batch).
- Whether to cover methods other than create calls (GET, PUT, DELETE).
- Whether to generate response-contract cases by default or only on request.
- Whether the batch endpoint is always generated, or only when the schema defines one.
