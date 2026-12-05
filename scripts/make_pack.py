"""Write full packs (data files, ledger, manifest, quality report, ZIP) with the real pipeline.

    python scripts/make_pack.py                       the organisers' five sample configs (P01 to P05) -> out/<pack>/
    python scripts/make_pack.py samples/etl/config_defects.json [more configs] [--out out]
    python scripts/make_pack.py --formats csv,jsonl   override the output formats

Chain: generator -> defect engine -> writers -> manifest -> validator (fills quality_report.* and manifest results).
A schema path in a config is looked up from the repo root, then from the organisers' sample folder.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))

from synthforge.planner import default_stages  # noqa: E402
from synthforge.runner import run  # noqa: E402
from synthforge.validate import validate  # noqa: E402

SAMPLE_ZIP = ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data.zip"


def sample_root() -> Path:
    given = os.environ.get("SYNTHFORGE_SAMPLES") or os.environ.get("SYNTHFORGE_SAMPLE_DIR")
    if given and (Path(given) / "03_sample_packs").is_dir():
        return Path(given)
    target = Path(tempfile.mkdtemp(prefix="synthforge_samples_"))
    with zipfile.ZipFile(SAMPLE_ZIP) as archive:
        archive.extractall(target)
    return target / "SynthForge_Sample_Data"


def load_schema(config: dict, samples: Path) -> dict:
    name = config["schema"]["path"]
    for base in (ROOT, samples):
        if (base / name).is_file():
            return json.loads((base / name).read_text(encoding="utf-8"))
    raise SystemExit(f"schema file not found: {name}")


def make(config_path: Path, out_root: Path, samples: Path, formats: list | None) -> None:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    schema = load_schema(config, samples)
    if formats:
        config["outputs"] = {"formats": formats}
    pack = out_root / str(config.get("pack_id") or config["config_id"])
    if pack.exists():
        shutil.rmtree(pack)
    zip_file = pack.with_suffix(".zip")
    if zip_file.exists():
        zip_file.unlink()
    result = run(schema, config, pack, default_stages(validate=lambda root: validate(root, schema, config)),
                 make_zip=True)
    summary = result.manifest["results"]["summary"]
    print(f"{pack.name}: {len(result.files)} files, ledger {result.ledger_rows}, validator {summary['status']} "
          f"(missed {summary['missed_defects']}, unexplained {summary['unexplained_findings']})"
          + (f", skipped formats {result.skipped_formats}" if result.skipped_formats else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("configs", nargs="*", help="generation config files (default: the organisers' P01 to P05)")
    parser.add_argument("--out", default=str(ROOT / "out"))
    parser.add_argument("--formats", help="comma separated, replaces the formats in the config")
    args = parser.parse_args()
    samples = sample_root()
    os.environ["SYNTHFORGE_SAMPLES"] = str(samples)  # where a pipeline config's drift schema is looked up
    configs = [Path(c) for c in args.configs] or sorted((samples / "03_sample_packs").glob("P0*/input/generation_config.json"))
    formats = args.formats.split(",") if args.formats else None
    for config in configs:
        make(config, Path(args.out), samples, formats)
    print(f"packs are in {args.out}")


if __name__ == "__main__":
    main()
