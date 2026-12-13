"""検算: 森林の全画素で、Earth Search の COG の DN と 2023 年の jp2 の DN の関係を調べる。

期待する関係: jp2 > 1000 なら COG = jp2 - 1000。jp2 = 0（nodata）なら COG = 0。
1〜1000（反射率が 0 以下）の画素が COG でどの値になるかも数える。
出力: results/cog_vs_jp2.csv
使い方: pixi run python scripts/checks/cog_vs_jp2.py [YYYY-MM-DD ...]（省略時は 9 日すべて）
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import SETTINGS
from old_method import forest_mask, jp2_paths, read_window

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
gdal.SetConfigOption("GDAL_NUM_THREADS", "ALL_CPUS")


def relation(jp2: np.ndarray, cog: np.ndarray) -> dict[str, object]:
    """2 つの DN 配列の関係を数える（純粋ロジック）。"""
    j, c = jp2.astype(np.int64), cog.astype(np.int64)
    bright, dark, nodata = j > 1000, (j >= 1) & (j <= 1000), j == 0
    return {
        "pixels": j.size,
        "bright": int(bright.sum()),
        "bright_mismatch": int((c[bright] != j[bright] - 1000).sum()),
        "dark": int(dark.sum()),
        "dark_cog_values": " ".join(map(str, np.unique(c[dark]))),
        "nodata": int(nodata.sum()),
        "nodata_cog_values": " ".join(map(str, np.unique(c[nodata]))),
    }


def main(dates: list[str]) -> None:
    with (SETTINGS.results_dir / "scenes.csv").open() as f:
        scenes = [r for r in csv.DictReader(f) if not dates or r["date"] in dates]
    rows = []
    for s in scenes:
        ymd = s["date"].replace("-", "")
        red_j, nir_j = jp2_paths(next((SETTINGS.data_dir / "2023").glob(f"*_MSIL2A_{ymd}T*.SAFE.zip")))
        ref = gdal.Open(red_j)
        mask, win = forest_mask(SETTINGS.data_dir / "forest_zone.fgb", ref)
        for band, jp2, cog in (("B04", red_j, s["red"]), ("B08", nir_j, s["nir"])):
            r = relation(read_window(jp2, win)[mask], read_window("/vsicurl/" + cog, win)[mask])
            rows.append({"date": s["date"], "band": band, **r})
            print(rows[-1], flush=True)
    with (SETTINGS.results_dir / "cog_vs_jp2.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1:])
