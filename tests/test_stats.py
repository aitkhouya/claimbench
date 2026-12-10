import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from claimbench.stats import median, wilson


@pytest.mark.parametrize(
    ("k", "n", "lo", "hi"),
    [
        (0, 12, 0.0, 0.243),
        (0, 24, 0.0, 0.138),
        (0, 35, 0.0, 0.099),
        (3, 12, 0.089, 0.532),
        (6, 12, 0.254, 0.746),
        (12, 12, 0.757, 1.0),
        (9, 12, 0.468, 0.911),
    ],
)
def test_wilson_matches_spec_table(k, n, lo, hi):
    a, b = wilson(k, n)
    assert a == pytest.approx(lo, abs=6e-4)
    assert b == pytest.approx(hi, abs=6e-4)


def test_wilson_edge_cases():
    assert wilson(0, 0) is None
    with pytest.raises(ValueError):
        wilson(3, 2)
    with pytest.raises(ValueError):
        wilson(-1, 2)


@settings(max_examples=300)
@given(st.integers(min_value=1, max_value=500).flatmap(lambda n: st.tuples(st.integers(0, n), st.just(n))))
def test_wilson_contains_point_estimate(kn):
    k, n = kn
    lo, hi = wilson(k, n)
    assert 0.0 <= lo <= k / n + 1e-12 <= hi + 2e-12 <= 1.0 + 2e-12
    assert not math.isnan(lo) and not math.isnan(hi)


def test_median():
    assert median([]) is None
    assert median([3.0]) == 3.0
    assert median([1.0, 9.0, 2.0]) == 2.0
    assert median([1.0, 2.0, 3.0, 4.0]) == 2.5
