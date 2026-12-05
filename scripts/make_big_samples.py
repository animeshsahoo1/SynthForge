"""Write config_big.json next to each mode's sample config: the same schemas and defect types at a large volume.

    python scripts/make_big_samples.py            # writes samples/<mode>/config_big.json
    python scripts/make_pack.py samples/etl/config_big.json     # then run one like any config

The files are generated, not edited by hand, so they stay in step with the small sample configs.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(mode, name="config.json"):
    return json.loads((ROOT / "samples" / mode / name).read_text(encoding="utf-8"))


def save(mode, cfg):
    (ROOT / "samples" / mode / "config_big.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def scale_counts(cfg, factor, keep=()):
    for rule in cfg["defects"]:
        if rule.get("count") and rule["id"] not in keep:
            rule["count"] = rule["count"] * factor


def tag(cfg, text, seed):
    cfg["config_id"] += "-big"
    cfg["seed"] = seed
    cfg["description"] = f"{text} Large-volume variant of the sample, for load and screen testing."
    return cfg


def etl():
    cfg = load("etl", "config_defects.json")
    cfg["volume"].update(publishers=100, books=5000, members=8000)
    scale_counts(cfg, 25)
    return tag(cfg, cfg.get("description", ""), 20261301)


def form():
    cfg = load("form")
    cfg["volume"] = {"signups": 20000}
    scale_counts(cfg, 100)
    return tag(cfg, cfg.get("description", ""), 20261302)


def pipeline():
    cfg = load("pipeline")
    cfg["pipeline"].update(batches=24, events_per_batch=500)
    scale_counts(cfg, 20)
    return tag(cfg, cfg.get("description", ""), 20261303)


def api():
    cfg = load("api")
    cfg["api"]["valid_cases"] = 2000
    cfg["api"]["batch"]["valid_items"] = 20
    scale_counts(cfg, 20, keep={"B01", "B02", "B03", "C01", "C02", "D20", "D21"})
    return tag(cfg, cfg.get("description", ""), 20261304)


if __name__ == "__main__":
    for mode, build in (("etl", etl), ("pipeline", pipeline), ("api", api), ("form", form)):
        save(mode, build())
        print("wrote", f"samples/{mode}/config_big.json")
