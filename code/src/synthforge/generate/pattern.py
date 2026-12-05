"""Generate a string that matches a regex, drawing only from the given ``random.Random``.

Supports what schema patterns use: literals, classes ``[A-Z0-9]``, ``.``, groups, ``|``,
and repeats ``* + ? {n} {m,n}``. Anything else (look-around, back-references) raises.
"""

from __future__ import annotations

import random
import re
import string
from re import _parser as sre  # stdlib regex parser (Python 3.11+)

_OPEN_REPEAT = 8  # '*' and '+' repeat at most this many times
_DOT = string.ascii_letters + string.digits
_CATEGORIES = {
    sre.CATEGORY_DIGIT: string.digits,
    sre.CATEGORY_WORD: string.ascii_letters + string.digits + "_",
    sre.CATEGORY_SPACE: " ",
}


def generate_from_pattern(pattern: str, rng: random.Random) -> str:
    """Return a random string that fully matches ``pattern`` (``^`` and ``$`` are ignored)."""
    out: list[str] = []
    _emit(sre.parse(pattern), rng, out)
    value = "".join(out)
    if not re.fullmatch(pattern, value):  # safety net for constructs we approximate
        raise ValueError(f"cannot generate a value for pattern {pattern!r}")
    return value


def _class_chars(items) -> list[str]:
    chars: list[str] = []
    for op, arg in items:
        if op is sre.LITERAL:
            chars.append(chr(arg))
        elif op is sre.RANGE:
            chars.extend(chr(c) for c in range(arg[0], arg[1] + 1))
        elif op is sre.CATEGORY:
            chars.extend(_CATEGORIES[arg])
        else:
            raise ValueError(f"unsupported character class part: {op}")
    return chars


def _emit(nodes, rng: random.Random, out: list[str]) -> None:
    for op, arg in nodes:
        if op is sre.LITERAL:
            out.append(chr(arg))
        elif op is sre.NOT_LITERAL:
            out.append(rng.choice([c for c in _DOT if ord(c) != arg]))
        elif op is sre.ANY:
            out.append(rng.choice(_DOT))
        elif op is sre.IN:
            if arg and arg[0][0] is sre.NEGATE:
                banned = set(_class_chars(arg[1:]))
                out.append(rng.choice([c for c in _DOT if c not in banned]))
            else:
                out.append(rng.choice(_class_chars(arg)))
        elif op is sre.CATEGORY:
            out.append(rng.choice(_CATEGORIES[arg]))
        elif op in (sre.MAX_REPEAT, sre.MIN_REPEAT):
            lo, hi, body = arg
            hi = min(hi, lo + _OPEN_REPEAT) if hi is sre.MAXREPEAT else hi
            for _ in range(rng.randint(lo, hi)):
                _emit(body, rng, out)
        elif op is sre.SUBPATTERN:
            _emit(arg[-1], rng, out)
        elif op is sre.BRANCH:
            _emit(rng.choice(arg[1]), rng, out)
        elif op is sre.AT:  # ^ $ \b: nothing to write
            continue
        else:
            raise ValueError(f"unsupported pattern element: {op}")
