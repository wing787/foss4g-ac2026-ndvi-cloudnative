import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from ndvi_logic import (
    emulate_raw_dn,
    exclude_clamped,
    ndvi,
    ndvi_2023,
    stats,
    stats_2023,
)


def test_ndvi_2023_fills_zero_for_nodata() -> None:
    red = np.array([0, 1000, 2000])
    nir = np.array([3000, 0, 6000])
    out = ndvi_2023(red, nir)
    assert out[0] == 0 and out[1] == 0
    assert out[2] == pytest.approx(0.5)


def test_ndvi_marks_nodata_as_nan_and_stays_in_range() -> None:
    rng = np.random.default_rng(0)
    red = rng.integers(0, 10000, 1000)
    nir = rng.integers(0, 10000, 1000)
    out = ndvi(red, nir)
    assert np.isnan(out[(red == 0) | (nir == 0)]).all()
    v = out[~np.isnan(out)]
    assert ((v >= -1) & (v <= 1)).all()


def test_offset_lowers_ndvi_when_not_removed() -> None:
    # 反射率 red=0.05, nir=0.30 の森林画素。オフセット付き DN のまま計算すると NDVI が下がる
    red, nir = np.array([500]), np.array([3000])
    true = ndvi(red, nir)[0]
    biased = ndvi_2023(emulate_raw_dn(red), emulate_raw_dn(nir))[0]
    assert true == pytest.approx(2500 / 3500)
    assert biased == pytest.approx(2500 / 5500)
    assert biased < true


def test_emulate_raw_dn_keeps_nodata() -> None:
    assert emulate_raw_dn(np.array([0, 1, 500])).tolist() == [0, 1001, 1500]


def test_stats_2023_min_includes_zero_fill() -> None:
    a = np.array([0.0, 0.2, 0.8, 0.0])
    s = stats_2023(a)
    assert s.min == 0.0 and s.max == 0.8
    assert s.mean == pytest.approx(0.5) and s.count == 2


def test_stats_ignores_nan() -> None:
    s = stats(np.array([np.nan, -0.1, 0.5]))
    assert (s.min, s.max, s.count) == (-0.1, 0.5, 2)
    assert s.mean == pytest.approx(0.2)
    with pytest.raises(ValueError):
        stats(np.array([np.nan]))


def test_exclude_clamped_drops_pixels_with_dn1_in_either_band() -> None:
    red, nir = np.array([1, 500, 500, 2]), np.array([3000, 1, 3000, 3000])
    out = exclude_clamped(ndvi(red, nir), red, nir)
    assert np.isnan(out[:2]).all()
    assert out[2:] == pytest.approx(ndvi(red, nir)[2:])
