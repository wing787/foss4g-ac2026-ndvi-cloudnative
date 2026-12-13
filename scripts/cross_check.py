"""4.3: 同じ集計結果を 3 経路で読み、値が GDAL で読んだものと一致するか確かめる。

経路: GDAL（基準）/ geopandas.read_parquet(URL) / QGIS の as_geopandas()（qgis_as_geopandas.py の CSV）
使い方: python scripts/cross_check.py PARQUET URL QGIS_CSV OUT.csv
"""

from __future__ import annotations

import sys

import geopandas
import pandas as pd
from osgeo import gdal

gdal.UseExceptions()
KEYS = ["mean", "min", "max", "count", "area_m2"]


def via_gdal(path: str) -> pd.DataFrame:
    ds = gdal.OpenEx(path, gdal.OF_VECTOR)
    return pd.DataFrame([{"date": f["date"], **{k: f[k] for k in KEYS[:4]},
                          "area_m2": f.GetGeometryRef().GetArea()} for f in ds.GetLayer(0)])


def main() -> None:
    parquet, url, qgis_csv, out = sys.argv[1:5]
    base = via_gdal(parquet)
    g = geopandas.read_parquet(url)
    routes = {f"GeoPandas {geopandas.__version__} read_parquet(URL)": pd.DataFrame(g.assign(area_m2=g.area)),
              "QGIS as_geopandas()": pd.read_csv(qgis_csv)}
    rows = []
    for name, df in routes.items():
        m = base.merge(df, on="date", suffixes=("", "_r"))
        rows.append({"route": name, "rows": len(df), "matched": len(m),
                     **{f"maxdiff_{k}": (m[k] - m[f"{k}_r"]).abs().max() for k in KEYS}})
    res = pd.DataFrame(rows)
    res.to_csv(out, index=False)
    print(res.to_string())


if __name__ == "__main__":
    main()
