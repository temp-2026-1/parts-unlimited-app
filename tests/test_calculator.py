import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from calculator import order_total


def test_total_without_discount():
    assert order_total([100, 200]) == 300


def test_total_with_discount():
    assert order_total([100, 200], 10) == 270.0


def test_invalid_discount():
    import pytest
    with pytest.raises(ValueError):
        order_total([100], 150)
