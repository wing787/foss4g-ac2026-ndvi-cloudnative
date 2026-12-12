#!/usr/bin/env bash
# 3 章末: GeoParquet の書き方 5 通り × 読む側 4 つ（GDAL / GeoPandas / QGIS / QGIS 同梱 GeoPandas）。
# 入力は森林ポリゴン 207 件。使い方: pixi run bash scripts/parquet_matrix.sh
set -euo pipefail
cd "$(dirname "$0")/.."
D=data/parquet_matrix; OUT=results/parquet_matrix.csv
rm -rf "$D" "$OUT"; mkdir -p "$D"
SRC=data/2023/re_only_MainLand_a001130020160207.geojson
for t in NO YES ONLY; do
  gdal vector pipeline -q read "$SRC" ! edit --crs EPSG:32654 \
    ! write --lco USE_PARQUET_GEO_TYPES=$t "$D/gdal_geotypes_$t.parquet"
done
python - "$D" <<'PY'
import sys, geopandas
d = sys.argv[1]
g = geopandas.read_parquet(f"{d}/gdal_geotypes_NO.parquet")
for v in ("1.1.0", "2.0.0"):
    g.to_parquet(f"{d}/geopandas_{v}.parquet", schema_version=v)
PY
python - "$D" <<'PY'
import glob, json, sys, pyarrow.parquet as pq
for f in sorted(glob.glob(sys.argv[1] + "/*.parquet")):
    p = pq.ParquetFile(f); geo = (p.schema_arrow.metadata or {}).get(b"geo") or (p.metadata.metadata or {}).get(b"geo")
    logical = [str(p.schema.column(i).logical_type)[:60] for i in range(len(p.schema)) if p.schema.column(i).name in ("geometry", "geom", "wkb_geometry")]
    print(f.split("/")[-1], "geo version:", json.loads(geo)["version"] if geo else None, "| logical type:", logical)
PY
python scripts/parquet_read_check.py --env pixi --out "$OUT" "$D"/*.parquet
bash scripts/qgis_python.sh scripts/parquet_read_check.py --env qgis --out "$OUT" "$D"/*.parquet
