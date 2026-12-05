"""Generate a pack with our generator + defect engine + Neha's writers, then check it with Riju's validator."""
import json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))
from synthforge.planner import default_stages  # noqa: E402
from synthforge.runner import run  # noqa: E402
from synthforge.validate import validate  # noqa: E402

name = sys.argv[1] if len(sys.argv) > 1 else "config_defects.json"
formats = sys.argv[2].split(",") if len(sys.argv) > 2 else ["csv", "json", "jsonl", "xml", "sql_insert", "xlsx"]
config = json.loads((ROOT / "samples" / "etl" / name).read_text(encoding="utf-8"))
schema = json.loads((ROOT / config["schema"]["path"]).read_text(encoding="utf-8"))
config["output"] = {**config.get("output", {}), "formats": formats}
out = Path(tempfile.mkdtemp()) / "pack"
result = run(schema, config, out, default_stages(validate=lambda root: validate(root, schema, config)), make_zip=False)
report = json.loads((out / "output" / "quality_report.json").read_text(encoding="utf-8")) if (out / "output" / "quality_report.json").exists() else None
print("ledger rows:", result.ledger_rows, "| results in manifest:", json.dumps(result.manifest.get("results"))[:600])
if report:
    print("summary:", json.dumps(report["summary"]))
    for k in ("missed_defects", "unexplained_findings", "problems"):
        v = report.get(k) or []
        print(f"{k}: {len(v)}")
        for item in v[:8]:
            print("   ", json.dumps(item)[:300])
