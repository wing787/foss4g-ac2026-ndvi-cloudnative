#!/usr/bin/env bash
# NDVI の計算 → 森林での集計 → GeoParquet の書き出しを `gdal pipeline` 1 本で行う（ndvi_pipeline.sh の別の書き方）。
# 日ごとの通信量を results/network_one_pipeline.csv に残し、最後に 9 日分を 1 つの GeoParquet にまとめる。
# 入力: results/scenes.csv と data/forest_zone.fgb（ndvi_pipeline.sh が作る）
# 使い方: pixi run bash scripts/one_pipeline.sh
set -euo pipefail
cd "$(dirname "$0")/.."

DIR=data/one_pipeline
CSV=results/network_one_pipeline.csv
TMP=data/tmp/one_pipeline.csv
mkdir -p "$DIR" data/tmp
export GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR GDAL_NUM_THREADS=ALL_CPUS

echo "date,head,get,bytes" > "$TMP"
while IFS=, read -r d _ _ _ _ _ red nir; do
  CPL_VSIL_SHOW_NETWORK_STATS=YES gdal pipeline \
    calc -i "N=/vsicurl/$nir" -i "R=/vsicurl/$red" \
         --dialect builtin --flatten --calc norm_diff \
         --ot Float32 --nodata nan --propagate-nodata \
    ! zonal-stats --zones data/forest_zone.fgb \
         --stat mean --stat min --stat max --stat count --include-geom \
    ! simplify --tolerance 10 \
    ! set-geom-type --geometry-type MULTIPOLYGON \
    ! write --overwrite --lco COMPRESSION=ZSTD "$DIR/$d.parquet" > "$DIR/$d.log" 2>&1 < /dev/null
  PYTHONPATH=scripts python - "$d" "$DIR/$d.log" >> "$TMP" <<'PY'
import sys
from pathlib import Path
from netstats import parse
s = parse(Path(sys.argv[2]).read_text())
print(sys.argv[1], s.head, s.get, s.bytes, sep=",")
PY
done < <(tail -n +2 results/scenes.csv)
mv "$TMP" "$CSV"

gdal vector concat -q --overwrite --mode single \
  --source-layer-field-name date --source-layer-field-content '{LAYER_NAME}' \
  --lco COMPRESSION=ZSTD "$DIR"/*.parquet data/ndvi_forest_one_pipeline.parquet

python - <<'PY'
import geopandas as gpd
c = ["mean", "min", "max", "count"]
a, b = (gpd.read_parquet(p).set_index("date")[c] for p in
        ("results/ndvi_forest_new.parquet", "data/ndvi_forest_one_pipeline.parquet"))
print("ndvi_pipeline.sh の結果との差（絶対値の最大）:", (a - b).abs().max().to_dict(), "日数:", len(b))
PY
