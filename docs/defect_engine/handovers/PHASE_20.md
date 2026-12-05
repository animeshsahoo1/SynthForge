# Phase 20: API batch items and response cases

Branch `arpit/api`. Plan: [../API_PLAN.md](../API_PLAN.md).

## Built
- Checked and tested: body defects (unknown field, duplicate array items, any value or rule defect) on a batch item give
  that item its own `422` in the `207` answer, and the validator passes.
- `defects/providers/api.py`: `MALFORMED_JSON`, `WRONG_CONTENT_TYPE` and `MISSING_REQUIRED_HEADER` named in
  `invalid_items_from` or `invalid_from` are refused with a reason (they change the whole HTTP request, not one item or
  a response body). Before, they gave an item a 400/415 the batch call could not show, and the pack failed validation.
- `RESPONSE_CONTRACT_BREAK` is always a response case, as the UI already counts it, even if `invalid_from` omits it.
- Tests: `code/test/defects/test_api_batch_items.py` (runner and validator, team hotel sample).

## Decisions and deviations
The plan's whole-batch call with a header or JSON fault was not built: it needs a new request file and a new check in the
runner and the validator (not module 2). The engine refuses such rules clearly until they exist.

## For others (also in API_PLAN.md)
Runner and validator: a whole-batch call with a request-level fault (like `batch_request_oversize.json`, status 400/415).
