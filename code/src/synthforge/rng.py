"""Seeded randomness. The only source of randomness in the repo.

Never use ``hash()``, ``uuid4()``, bare ``random``, the wall clock or set order:
none of them is stable across runs. Ask for a stream instead::

    rng = stream(20261125, "orders", 17)
"""

from __future__ import annotations

import hashlib
import random

_SEP = "\x1f"  # unit separator: cannot be typed into a name by accident


def stream(seed: int | str, *parts: object) -> random.Random:
    """Return a ``random.Random`` that depends only on ``seed`` and ``parts``.

    ``20261125`` and ``"20261125"`` give the same stream. Each part is length-prefixed,
    so ``("a", "bc")`` and ``("ab", "c")`` never collide.
    """
    pieces = [str(seed), *(str(p) for p in parts)]
    key = _SEP.join(f"{len(p)}:{p}" for p in pieces)
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest, "big"))
