# STAND-IN: replaced at merge by person 1 (generator bodies)
"""Rebuilds P04's clean request and response bodies from its files, undoing the ledger's changes."""
import json
from pathlib import Path

from ..fields import get_path
from ..ledger import read_ledger
from . import native
from .rows import parse_value


def read_api_pack(pack_dir, schema) -> dict:
    data = Path(pack_dir) / "output" / "data"
    lines = lambda name: [json.loads(x) for x in (data / name).read_text(encoding="utf-8").splitlines() if x]
    singles = lines("requests.jsonl")
    batch = json.loads((data / "batch_request.json").read_text(encoding="utf-8"))
    items = batch.get("body", batch)
    items = next(v for v in items.values() if isinstance(v, list)) if isinstance(items, dict) else items
    responses = lines("response_contract_cases.jsonl")
    bodies = {c["case_id"]: c["request"]["body"] for c in singles}
    bodies.update({f"BATCH-01#{i}": item for i, item in enumerate(items)})
    bodies.update({c["case_id"]: c["response"]["body"] for c in responses})
    for entry in read_ledger(Path(pack_dir) / "output" / "anomaly_ledger.csv"):
        f = schema.entity(entry.entity).field(entry.field)
        node, key = get_path(bodies[entry.record_ref], entry.field)
        text = entry.original_value
        if text == "<absent>":
            node.pop(key, None)
        elif f.type in ("array", "object"):
            node[key] = json.loads(text)
        else:
            node[key] = parse_value(text, f)
    out = {
        "appointment_request": [bodies[c["case_id"]] for c in singles]
                               + [bodies[f"BATCH-01#{i}"] for i in range(len(items))],
        "appointment_created": [bodies[c["case_id"]] for c in responses],
    }
    if native.NATIVE:  # the generator's typing and tags
        out = {name: [native.native_row(b, schema.entity(name), f"{name}:{i}", i) for i, b in enumerate(bodies_, 1)]
               for name, bodies_ in out.items()}
    return out
