"""NDVI の計算と集計（純粋ロジック）。2023 年版の再現と、今回の版を並べて持つ。

2023 年版（Qiita wing787, 2023-12-25）のコードの要点:
- 入力は Copernicus の L2A の jp2 の DN をそのまま使う（BOA_ADD_OFFSET=-1000 を適用しない）
- ``np.where((red != 0) & (nir != 0), (nir - red) / (nir + red), 0)``。欠損は 0 で埋める
- rasterio.mask.mask(crop=True) の外側も 0 で埋まる
- 集計は max / min が全画素（0 を含む）、mean が 0 以外の画素
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float64]

# 処理ベースライン 04.00 以降の L2A で、DN = 反射率 * 10000 + 1000
BOA_ADD_OFFSET = 1000


def emulate_raw_dn(dn_offset_applied: npt.NDArray[np.integer], offset: int = BOA_ADD_OFFSET) -> npt.NDArray[np.int64]:
    """オフセット適用済みの DN（Earth Search）を、オフセット未適用の DN（元の jp2）に戻す。

    0（nodata）は 0 のまま。Earth Search は反射率 0 以下の画素（元の DN 1〜1000）を 1 に
    丸めている（checks/cog_vs_jp2.py で確認）ので、その画素の元の DN は復元できず 1001 になる。
    """
    dn = dn_offset_applied.astype(np.int64)
    return np.where(dn > 0, dn + offset, 0)


def ndvi_2023(red: npt.ArrayLike, nir: npt.ArrayLike) -> FloatArray:
    """2023 年版の式をそのまま再現する（欠損は 0）。"""
    r = np.asarray(red).astype(float)
    n = np.asarray(nir).astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where((r != 0) & (n != 0), (n - r) / (n + r), 0.0)


def ndvi(red: npt.ArrayLike, nir: npt.ArrayLike, nodata: float = 0) -> FloatArray:
    """今回の版: 欠損を NaN にする。分母 0 も NaN。"""
    r = np.asarray(red).astype(float)
    n = np.asarray(nir).astype(float)
    valid = (r != nodata) & (n != nodata) & ((n + r) != 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(valid, (n - r) / (n + r), np.nan)


def exclude_clamped(values: npt.ArrayLike, red: npt.ArrayLike, nir: npt.ArrayLike, clamped: int = 1) -> FloatArray:
    """どちらかのバンドの DN が clamped の画素を NaN にする。

    Earth Search は反射率 0 以下の画素を 1 に丸める。元から 1 の画素（反射率 0.0001）とは区別できないので一緒に除く。
    """
    hit = (np.asarray(red) == clamped) | (np.asarray(nir) == clamped)
    return np.where(hit, np.nan, np.asarray(values, dtype=float))


@dataclass(frozen=True)
class Stats:
    mean: float
    max: float
    min: float
    count: int


def stats_2023(ndvi_filled: npt.ArrayLike) -> Stats:
    """2023 年版の集計。max/min は 0 埋めを含む全画素、mean は 0 以外の画素。"""
    a = np.asarray(ndvi_filled, dtype=float)
    nz = a[np.nonzero(a)]
    return Stats(mean=float(nz.mean()), max=float(a.max()), min=float(a.min()), count=int(nz.size))


def stats(values: npt.ArrayLike) -> Stats:
    """今回の版の集計。NaN を除いた画素で mean/max/min/count。"""
    a = np.asarray(values, dtype=float)
    v = a[~np.isnan(a)]
    if v.size == 0:
        raise ValueError("有効画素がない")
    return Stats(mean=float(v.mean()), max=float(v.max()), min=float(v.min()), count=int(v.size))
