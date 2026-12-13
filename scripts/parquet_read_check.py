"""3 章末: GeoParquet を、この Python 環境のリーダーで読めるか調べて CSV に追記する。

pixi の Python からも QGIS 同梱の Python からも同じスクリプトを動かす（リーダーだけが違う）。
「読めた」は、件数・CRS・総面積が元データと一致したことを指す。開けただけでは ok にしない。
使い方: python scripts/parquet_read_check.py --env pixi --out OUT.csv FILE...
"""

from __future__ import annotations

import argparse
import csv
import os
from collections.abc import Callable

EXPECT_COUNT = 207
EXPECT_EPSG = 32654
EXPECT_AREA_HA = 53326.589478

Result = tuple[int, str, float]  # 件数, CRS, 面積 (ha)


def via_gdal(path: str) -> Result:
    from osgeo import gdal, ogr  # noqa: F401

    gdal.UseExceptions()
    ds = gdal.OpenEx(path, gdal.OF_VECTOR)
    lyr = ds.GetLayer(0)
    srs = lyr.GetSpatialRef()
    area = sum(f.GetGeometryRef().GetArea() for f in lyr if f.GetGeometryRef())
    crs = f"{srs.GetAuthorityName(None)}:{srs.GetAuthorityCode(None)}" if srs else "None"
    return lyr.GetFeatureCount(), crs, area / 1e4


def via_geopandas(path: str) -> Result:
    import geopandas

    g = geopandas.read_parquet(path)
    crs = f"EPSG:{g.crs.to_epsg()}" if g.crs else "None"
    return len(g), crs, float(g.area.sum()) / 1e4


def via_qgis(path: str) -> Result:
    from qgis.core import QgsVectorLayer

    v = QgsVectorLayer(path, "t", "ogr")
    if not v.isValid():
        raise RuntimeError("QgsVectorLayer が invalid")
    return v.featureCount(), v.crs().authid() or "None", sum(f.geometry().area() for f in v.getFeatures()) / 1e4


def judge(r: Result) -> str:
    n, crs, area = r
    bad = []
    if n != EXPECT_COUNT:
        bad.append(f"件数 {n}")
    if crs != f"EPSG:{EXPECT_EPSG}":
        bad.append(f"CRS {crs}")
    if abs(area - EXPECT_AREA_HA) > 1e-3:
        bad.append(f"面積 {area:.3f}")
    return "ok" if not bad else "不一致: " + ", ".join(bad)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["pixi", "qgis"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()

    readers: dict[str, Callable[[str], Result]] = {}
    if a.env == "qgis":
        from qgis.core import Qgis, QgsApplication

        QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
        app = QgsApplication([], False)
        app.initQgis()
        readers[f"QGIS {Qgis.QGIS_VERSION.split('-')[0]}"] = via_qgis
    else:
        from osgeo import gdal

        readers[f"GDAL {gdal.__version__}"] = via_gdal
    import geopandas

    readers[f"GeoPandas {geopandas.__version__} ({a.env})"] = via_geopandas

    new = not os.path.exists(a.out)
    with open(a.out, "a", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(["file", "bytes", "reader", "result"])
        for path in a.files:
            for name, fn in readers.items():
                try:
                    res = judge(fn(path))
                except Exception as e:  # noqa: BLE001  読めないことも結果として記録する
                    res = f"error: {type(e).__name__}: {str(e).splitlines()[0][:160]}"
                w.writerow([os.path.basename(path), os.path.getsize(path), name, res])
                print(os.path.basename(path), "|", name, "|", res)


if __name__ == "__main__":
    main()
