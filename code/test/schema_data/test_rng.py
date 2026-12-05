import subprocess
import sys
from pathlib import Path

from synthforge.rng import stream


def draw(rng, n=5):
    return [rng.randint(0, 10**6) for _ in range(n)]


def test_same_input_same_output():
    assert draw(stream(20261125, "orders", 17)) == draw(stream(20261125, "orders", 17))


def test_different_parts_differ():
    assert draw(stream(1, "orders", 1)) != draw(stream(1, "orders", 2))
    assert draw(stream(1, "orders", 1)) != draw(stream(2, "orders", 1))


def test_text_and_number_seed_match():
    assert draw(stream(20261125, "x")) == draw(stream("20261125", "x"))


def test_part_boundaries_do_not_collide():
    assert draw(stream(1, "a", "bc")) != draw(stream(1, "ab", "c"))


def test_stable_across_processes():
    code = "from synthforge.rng import stream; print(stream(20261125,'orders',17).randint(0,10**6))"
    src = Path(__file__).resolve().parents[2] / "src"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env={"PYTHONPATH": str(src), "PYTHONHASHSEED": "random"}, check=True)
    assert int(out.stdout) == stream(20261125, "orders", 17).randint(0, 10**6)
