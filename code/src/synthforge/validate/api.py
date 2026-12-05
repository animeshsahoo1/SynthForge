"""API mode: check request and response payloads and their expected outcomes.

Findings come from the request bodies, batch items and response-contract cases.
The responses and the outcome sheet are then compared with those findings; any
disagreement is a problem, which fails the run.
"""

import csv
import json
from pathlib import Path

from .checks import Finding, validate_records
from .readers import read_json, read_jsonl

BATCH_ID = "BATCH-01"
ECHOED = ("customer_ref", "service_code", "start_time", "end_time")
JSON_TYPE = "application/json"
DEFAULT_MAX_BATCH = 20
# What the server should answer for a request whose only problem is this check (anything else: 422).
STATUS_OF = {"malformed_json": 400, "content_type": 415, "missing_header": 400, "idempotency_replay": 409,
             "batch_size": 413}


def expected_status(names):
    """The status for a case's errors ({"path:check"}): 201 when there are none."""
    for name in sorted(names):
        check = name.rsplit(":", 1)[-1]
        if check in STATUS_OF:
            return STATUS_OF[check]
    return 422 if names else 201


def required_headers(config):
    """Headers every request must carry: ``api.required_headers``, else Idempotency-Key when a defect needs it."""
    config = config or {}
    declared = (config.get("api") or {}).get("required_headers")
    if declared is not None:
        return [str(h) for h in declared]
    needs = any(d.get("defect_id") in ("IDEMPOTENCY_REPLAY", "MISSING_REQUIRED_HEADER") for d in config.get("defects", []))
    return ["Idempotency-Key"] if needs else []


def _header(headers, name):
    lowered = name.lower()
    return next((v for k, v in headers.items() if k.lower() == lowered), None)


def _entity_names(schema):
    """(request entity, success response entity) from the schema's endpoints."""
    for endpoint in schema.get("api", {}).get("endpoints", []):
        response = endpoint.get("responses", {}).get("201")
        if response:
            return endpoint["request"], response
    names = [e["name"] for e in schema["entities"]]
    return names[0], names[-1]


def _read(path, reader, files, problems, empty):
    try:
        content = reader(path)
    except (OSError, ValueError) as error:
        files.append({"file": path.name, "format": path.suffix[1:], "records": 0,
                      "parsed_ok": False, "error": str(error)})
        problems.append(f"cannot read data/{path.name}: {type(error).__name__}")
        return empty
    files.append({"file": path.name, "format": path.suffix[1:],
                  "records": len(content) if isinstance(content, list) else 1,
                  "parsed_ok": True})
    return content


def _read_object(path):
    import json

    content = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(content, dict):
        raise ValueError("expected an object")
    return content


def _read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _dict(value):
    return value if isinstance(value, dict) else {}


def _error_names(errors):
    """{"path:check"} from a response's error list."""
    names = set()
    for error in errors if isinstance(errors, list) else []:
        error = _dict(error)
        check = error.get("check")
        if check == "rule":
            check = f"rule:{error.get('rule_id')}"
        names.add(f"{error.get('path')}:{check}")
    return names


def validate_api(data_dir, schema, config=None):
    """Return (data, findings, files, problems) for an API output folder."""
    files, problems = [], []
    request_entity, response_entity = _entity_names(schema)

    def read(name, reader, empty):
        return _read(data_dir / name, reader, files, problems, empty)

    requests = read("requests.jsonl", read_jsonl, [])
    responses = read("responses.jsonl", read_jsonl, [])
    batch = _dict(read("batch_request.json", _read_object, {}))
    batch_response = _dict(read("batch_response.json", _read_object, {}))
    contracts = read("response_contract_cases.jsonl", read_jsonl, [])
    outcomes = read("expected_validation_outcomes.csv", _read_rows, [])

    def body(container, case):
        value = _dict(container).get("body")
        if not isinstance(value, dict):
            problems.append(f"{case}: body is not an object")
            return {}
        return value

    bodies, refs, classes = [], [], {}
    envelope, checked_out, seen = [], set(), {}  # findings from the request itself; cases kept out of the body check
    required = required_headers(config)
    for line in requests:
        case = str(line.get("case_id"))
        refs.append(case)
        request = _dict(line.get("request"))
        raw, headers = request.get("body"), request.get("headers")
        if isinstance(raw, str):  # a body sent as text: is it JSON at all?
            try:
                raw = json.loads(raw)
            except ValueError:
                envelope.append((case, len(refs), "malformed_json", "body", None))
                checked_out.add(case)
        bodies.append(body({"body": raw}, case) if case not in checked_out else {})
        classes[case] = line.get("case_class")
        if isinstance(headers, dict):
            sent = _header(headers, "Content-Type")
            if sent is None or sent.split(";")[0].strip().lower() != JSON_TYPE:
                envelope.append((case, len(refs), "content_type", "headers.Content-Type", sent))
            for name in required:
                if _header(headers, name) is None:
                    envelope.append((case, len(refs), "missing_header", f"headers.{name}", None))
            key = _header(headers, "Idempotency-Key")
            if key is not None and case not in checked_out:
                if key in seen and seen[key][1] == bodies[-1]:
                    envelope.append((case, len(refs), "idempotency_replay", "headers.Idempotency-Key", key))
                    checked_out.add(case)  # the same body again is the point, not a duplicate record
                else:
                    seen.setdefault(key, (case, bodies[-1]))
    items = _dict(batch.get("body")).get("items")
    for index, item in enumerate(items if isinstance(items, list) else []):
        case = f"{BATCH_ID}#{index}"
        refs.append(case)
        if not isinstance(item, dict):
            problems.append(f"{case}: item is not an object")
        bodies.append(_dict(item))

    # batches over the size limit: batch_request_oversize.json, batch_request_oversize2.json ...
    limit = int(((config or {}).get("api") or {}).get("batch", {}).get("max_items", DEFAULT_MAX_BATCH))
    oversize = {}
    for path in sorted(Path(data_dir).glob("batch_request_oversize*.json")):
        suffix = path.stem[len("batch_request_oversize"):]
        case = f"BATCH-{int(suffix or 1) + 1:02d}"
        content = _read(path, _read_object, files, problems, {})
        count = len(_dict(content.get("body")).get("items") or [])
        answer = _read(path.with_name(path.name.replace("request", "response")), _read_object, files, problems, {})
        oversize[case] = (count, answer)

    contract_refs, contract_bodies = [], []
    for line in contracts:
        case = str(line.get("case_id"))
        contract_refs.append(case)
        contract_bodies.append(body(line.get("response"), case))
        classes[case] = line.get("case_class")

    data = {request_entity: bodies, response_entity: contract_bodies}
    kept = [i for i, case in enumerate(refs) if case not in checked_out]
    check_refs = {request_entity: [refs[i] for i in kept], response_entity: contract_refs}
    findings = validate_records(schema, {request_entity: [bodies[i] for i in kept], response_entity: contract_bodies},
                                True, refs=check_refs)
    findings = [Finding(request_entity, case, position, check, field, None if value is None else str(value), False)
                for case, position, check, field, value in envelope] + findings
    for case, (count, _) in oversize.items():
        if count > limit:
            findings.append(Finding(request_entity, case, count, "batch_size", "items", str(count), False))

    errors = {case: set() for case in refs + contract_refs + list(oversize)}
    for finding in findings:
        errors[finding.record_ref].add(f"{finding.field}:{finding.check}")
    if len(errors) != len(refs) + len(contract_refs) + len(oversize):
        problems.append("case ids are not unique")
    for case, (count, answer) in oversize.items():
        if answer and answer.get("status") != expected_status(errors[case]):
            problems.append(f"{case}: response status {answer.get('status')}, expected {expected_status(errors[case])}")

    for case, kind in classes.items():
        if kind != ("invalid" if errors[case] else "valid"):
            problems.append(f"{case}: marked {kind} but validation disagrees")

    _check_responses(schema, request_entity, response_entity, bodies, refs, errors,
                     responses, batch_response, problems)
    _check_outcomes(outcomes, errors, set(contract_refs), problems)
    return data, findings, files, problems


def _check_responses(schema, request_entity, response_entity, bodies, refs, errors,
                     responses, batch_response, problems):
    by_case = {str(r.get("case_id")): _dict(r.get("response")) for r in responses}
    request_by_case = dict(zip(refs, bodies))
    success_bodies = {}

    def compare(case, response):
        status = expected_status(errors[case])
        if response.get("status") != status:
            problems.append(f"{case}: response status {response.get('status')}, "
                            f"expected {status}")
        elif status == 422:
            listed = _error_names(_dict(response.get("body", response)).get("errors"))
            if _by_rule(listed) != _by_rule(errors[case]):
                problems.append(f"{case}: response errors {sorted(listed)}, "
                                f"found {sorted(errors[case])}")

    for case in refs:
        if case.startswith(f"{BATCH_ID}#"):
            continue
        if case not in by_case:
            problems.append(f"{case}: no response")
            continue
        compare(case, by_case[case])
        if by_case[case].get("status") == 201:
            success_bodies[case] = _dict(by_case[case].get("body"))
    problems.extend(f"{case}: response without a request"
                    for case in by_case if case not in request_by_case)

    batch_cases = [c for c in refs if c.startswith(f"{BATCH_ID}#")]
    results = _dict(batch_response.get("body")).get("results")
    results = {_dict(r).get("index"): _dict(r)
               for r in (results if isinstance(results, list) else [])}
    if batch_cases:
        if batch_response.get("status") != 207:
            problems.append(f"batch status {batch_response.get('status')}, expected 207")
        if sorted(results, key=str) != sorted(range(len(batch_cases)), key=str):
            problems.append("batch results do not match the batch items one to one")
        for index, case in enumerate(batch_cases):
            result = results.get(index)
            if result is None:
                continue
            compare(case, result)

    # Success bodies must follow the response contract and echo the request.
    cases = list(success_bodies)
    contract_findings = validate_records(
        schema, {response_entity: [success_bodies[c] for c in cases]}, True,
        refs={response_entity: cases})
    problems.extend(f"{f.record_ref}: 201 body fails {f.field}:{f.check}"
                    for f in contract_findings)
    for case in cases:
        for name in ECHOED:
            sent = request_by_case[case].get(name)
            if sent is not None and success_bodies[case].get(name) != sent:
                problems.append(f"{case}: 201 body does not echo {name}")


def _by_rule(errors):
    """A broken rule involves several fields (check_in, check_out), so only the rule is compared, as in reconcile."""
    return {e[e.index("rule:"):] if "rule:" in e else e for e in errors}


def _check_outcomes(outcomes, errors, contract_cases, problems):
    listed = set()
    for row in outcomes:
        case = row.get("case_id")
        listed.add(case)
        if case not in errors:
            problems.append(f"{case}: in the outcome sheet but not in the data")
            continue
        failed = bool(errors[case])
        if case in contract_cases:
            status = "violates" if failed else "conforms"
        else:
            status = str(expected_status(errors[case]))
        expected = set(filter(None, (row.get("expected_errors") or "").split(";")))
        if (row.get("expected_status") != status or _by_rule(expected) != _by_rule(errors[case])
                or row.get("case_class") != ("invalid" if failed else "valid")):
            problems.append(f"{case}: outcome sheet disagrees with validation")
    problems.extend(f"{case}: missing from the outcome sheet"
                    for case in errors if case not in listed)
