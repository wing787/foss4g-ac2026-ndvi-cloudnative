"""検算: 森林の外接矩形にかかる COG のブロックの合計サイズ（これより少ない転送では全画素を読めない）。

TIFF のヘッダだけを読み、各ブロックの圧縮後バイト数を足す。network.csv の転送量と比べるための値。
出力: results/window_blocks.csv
使い方: pixi run python scripts/checks/window_blocks.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import SETTINGS

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")


def block_range(offset: int, size: int, block: int) -> range:
    """画素の範囲 [offset, offset+size) にかかるブロック番号（純粋ロジック）。"""
    return range(offset // block, (offset + size - 1) // block + 1)


def main() -> None:
    with (SETTINGS.results_dir / "old_method_jp2.csv").open() as f:
        windows = {r["date"]: [int(v) for v in r["window"].split()] for r in csv.DictReader(f)}
    rows = []
    with (SETTINGS.results_dir / "scenes.csv").open() as f:
        for s in csv.DictReader(f):
            x, y, w, h = windows[s["date"]]
            for band, url in (("B04", s["red"]), ("B08", s["nir"])):
                ds = gdal.Open("/vsicurl/" + url)
                b = ds.GetRasterBand(1)
                bw, bh = b.GetBlockSize()
                sizes = [int(b.GetMetadataItem(f"BLOCK_SIZE_{i}_{j}", "TIFF") or 0)
                         for j in block_range(y, h, bh) for i in block_range(x, w, bw)]
                rows.append({"date": s["date"], "band": band, "blocks": len(sizes), "bytes": sum(sizes)})
                print(rows[-1], flush=True)
    with (SETTINGS.results_dir / "window_blocks.csv").open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    main()
