"""検算: Earth Search の COG の DN が、2023 年の jp2 の DN から 1000 を引いた値になっているか。

old_method.py --source cog が「COG の DN に +1000 を戻せば 2023 年の入力になる」と仮定しているので、それを確かめる。
使い方: pixi run python scripts/checks/cog_vs_jp2.py 2023-12-08
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import SETTINGS
from old_method import jp2_paths

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")


def read(path: str, win: tuple[int, int, int, int]) -> np.ndarray:
    ds = gdal.Open(path)
    return ds.GetRasterBand(1).ReadAsArray(*win).astype(np.int64)


def main(date: str, win: tuple[int, int, int, int] = (3000, 3000, 1000, 1000)) -> None:
    with (SETTINGS.results_dir / "scenes.csv").open() as f:
        row = next(r for r in csv.DictReader(f) if r["date"] == date)
    ymd = date.replace("-", "")
    red_j, nir_j = jp2_paths(next((SETTINGS.data_dir / "2023").glob(f"*_MSIL2A_{ymd}T*.SAFE.zip")))
    for band, jp2, cog in (("B04", red_j, row["red"]), ("B08", nir_j, row["nir"])):
        a, b = read(jp2, win), read("/vsicurl/" + cog, win)
        m = a > 1000
        print(f"{date} {band}: pixels={a.size}, jp2>1000={int(m.sum())}, "
              f"cog==jp2-1000 there: {bool((b[m] == a[m] - 1000).all())}")
        if (~m).any():
            print(f"  jp2<=1000 の画素の COG 値: {np.unique(b[~m])[:10]}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2023-12-08")
