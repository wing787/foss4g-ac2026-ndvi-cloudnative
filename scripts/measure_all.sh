#!/usr/bin/env bash
# 5.1: 9 日分の zonal-stats（NDVI の .gdalg.json を入力）の通信量と時間を、各 3 回測る。
# NDVI の計算は .gdalg.json の中で遅延実行されるので、通信はすべてこのコマンドの中で起きる。
# 使い方: pixi run bash scripts/measure_all.sh [LABEL_SUFFIX] [--config K=V ...]
set -euo pipefail
cd "$(dirname "$0")/.."
SUFFIX="${1:-default}"; shift || true
mkdir -p data/tmp
for g in results/gdalg/ndvi_*.gdalg.json; do
  d=$(basename "$g" .gdalg.json); d=${d#ndvi_}
  python scripts/measure_network.py --label "zonal_${d}_${SUFFIX}" --repeat "${REPEAT:-3}" "$@" -- \
    gdal raster zonal-stats --overwrite -q -i "$g" --zones data/forest_zone.fgb --pixels default \
      --stat mean --stat min --stat max --stat count data/tmp/measure.parquet
done
