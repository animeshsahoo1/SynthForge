# STAND-IN: replaced at merge by person 1 (synthforge.rng.stream)
import hashlib
import json
import random


def stream(seed, *parts) -> random.Random:
    """Independent generator for (seed, parts). Stable across processes and runs."""
    key = json.dumps([str(seed), *map(str, parts)], ensure_ascii=False)
    return random.Random(int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest(), "big"))
