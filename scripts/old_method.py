"""2023 年版の NDVI 集計を、同じ 9 シーンに対して再計算する（4 章の「旧版」の値）。

2023 年版は Copernicus の jp2（オフセット未適用の DN）を使った。今回の入力は 2 通り:
- ``--source cog``: Earth Search の COG（オフセット適用済み）を読み、DN に +1000 を戻して再現する
- ``--source jp2``: 2023 年に使った SAFE.zip（data/2023/）の jp2 をそのまま読む

どちらも 2023 年版と同じ処理をする: 森林ポリゴンで画素中心マスク（rasterio.mask の既定と同じ）、
外側と欠損は 0、``stats_2023``（max/min は 0 を含む、mean は 0 以外）。
比較のため、同じ画素で今回の版（オフセット適用済み DN、欠損は NaN）の統計も並べて出す。
"""

from __future__ import annotations

import argparse
import csv
import zipfile
from pathlib import Path

import numpy as np
from config import SETTINGS
from ndvi_logic import (
    emulate_raw_dn,
    exclude_clamped,
    ndvi,
    ndvi_2023,
    stats,
    stats_2023,
)
from osgeo import gdal

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")


def forest_mask(forest_path: Path, ref: gdal.Dataset) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """森林ポリゴンを ref のグリッドで画素中心ラスタ化し、(mask, 窓) を返す。窓は森林の外接矩形。"""
    vec = gdal.OpenEx(str(forest_path), gdal.OF_VECTOR)
    layer = vec.GetLayer()
    minx, maxx, miny, maxy = layer.GetExtent()
    gt = ref.GetGeoTransform()
    x0 = max(int((minx - gt[0]) / gt[1]), 0)
    y0 = max(int((maxy - gt[3]) / gt[5]), 0)
    x1 = min(int(np.ceil((maxx - gt[0]) / gt[1])), ref.RasterXSize)
    y1 = min(int(np.ceil((miny - gt[3]) / gt[5])), ref.RasterYSize)
    w, h = x1 - x0, y1 - y0
    mem = gdal.GetDriverByName("MEM").Create("", w, h, 1, gdal.GDT_Byte)
    mem.SetGeoTransform((gt[0] + x0 * gt[1], gt[1], 0, gt[3] + y0 * gt[5], 0, gt[5]))
    mem.SetProjection(ref.GetProjection())
    gdal.RasterizeLayer(mem, [1], layer, burn_values=[1])  # 既定は画素中心（ALL_TOUCHED=FALSE）
    return mem.ReadAsArray().astype(bool), (x0, y0, w, h)


def read_window(path: str, win: tuple[int, int, int, int]) -> np.ndarray:
    ds = gdal.Open(path)
    return ds.GetRasterBand(1).ReadAsArray(*win)


def jp2_paths(safe_zip: Path) -> tuple[str, str]:
    with zipfile.ZipFile(safe_zip) as z:
        names = z.namelist()
    pick = lambda b: next(n for n in names if n.endswith(f"_{b}_10m.jp2"))
    return f"/vsizip/{safe_zip}/{pick('B04')}", f"/vsizip/{safe_zip}/{pick('B08')}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forest", type=Path,
                    default=SETTINGS.data_dir / "forest_zone.fgb",
                    help="ndvi_pipeline.sh が作る森林ゾーン（CRS 付き）")
    ap.add_argument("--source", choices=["cog", "jp2"], default="cog")
    ap.add_argument("--safe-dir", type=Path, default=SETTINGS.data_dir / "2023")
    ap.add_argument("--date", help="1 日だけ計算する（YYYY-MM-DD）")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()

    with (SETTINGS.results_dir / "scenes.csv").open() as f:
        scenes = [r for r in csv.DictReader(f) if not a.date or r["date"] == a.date]
    out = a.out or SETTINGS.results_dir / f"old_method_{a.source}.csv"

    rows = []
    for s in scenes:
        if a.source == "cog":
            red_p, nir_p = f"/vsicurl/{s['red']}", f"/vsicurl/{s['nir']}"
        else:
            ymd = s["date"].replace("-", "")
            red_p, nir_p = jp2_paths(next(a.safe_dir.glob(f"*_MSIL2A_{ymd}T*.SAFE.zip")))
        mask, win = forest_mask(a.forest, gdal.Open(red_p))
        red = read_window(red_p, win)
        nir = read_window(nir_p, win)

        if a.source == "cog":
            red_raw, nir_raw = emulate_raw_dn(red), emulate_raw_dn(nir)
        else:
            red_raw, nir_raw = red, nir
        old = stats_2023(np.where(mask, ndvi_2023(red_raw, nir_raw), 0.0))

        row = {"date": s["date"], "source": a.source, "window": " ".join(map(str, win)),
               "mask_pixels": int(mask.sum()),
               "old_mean": old.mean, "old_max": old.max, "old_min": old.min, "old_count": old.count}
        if a.source == "cog":
            values = np.where(mask, ndvi(red, nir), np.nan)
            new = stats(values)
            excl = stats(exclude_clamped(values, red, nir))
            row.update({"new_mean": new.mean, "new_max": new.max, "new_min": new.min,
                        "new_count": new.count,
                        "new_mean_excl_dn1": excl.mean, "dn1_pixels": new.count - excl.count})
        rows.append(row)
        print(row)

    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"-> {out}")


if __name__ == "__main__":
    main()
