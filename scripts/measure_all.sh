#!/usr/bin/env bash
# 5.1: 9 日分の zonal-stats（NDVI の .gdalg.json を入力）の通信量と時間を、各 3 回測る。
# NDVI の計算は .gdalg.json の中で遅延実行されるので、通信はすべてこのコマンドの中で起きる。
# 出力は毎回作り直す（古い計測と混ぜない）。途中で失敗したときは、既存の CSV を残す。
# 使い方: pixi run bash scripts/measure_all.sh [LABEL_SUFFIX] [--config K=V ...]
#   LABEL_SUFFIX を省くと results/network.csv、付けると results/network_<LABEL_SUFFIX>.csv に書く
set -euo pipefail
cd "$(dirname "$0")/.."
SUFFIX="${1:-default}"; shift || true
if [[ "$SUFFIX" == -* ]]; then
  echo "オプションの前に LABEL_SUFFIX を書く。例: measure_all.sh threads --config GDAL_NUM_THREADS=ALL_CPUS" >&2
  exit 2
fi
if [[ "$SUFFIX" == default ]]; then OUT=results/network.csv; else OUT="results/network_${SUFFIX}.csv"; fi
TMP=data/tmp/measure_all.csv
mkdir -p data/tmp
rm -f "$TMP"
for g in results/gdalg/ndvi_*.gdalg.json; do
  d=$(basename "$g" .gdalg.json); d=${d#ndvi_}
  python scripts/measure_network.py --label "zonal_${d}_${SUFFIX}" --repeat "${REPEAT:-3}" --out "$TMP" "$@" -- \
    gdal raster zonal-stats --overwrite -q -i "$g" --zones data/forest_zone.fgb --pixels default \
      --stat mean --stat min --stat max --stat count data/tmp/measure.parquet
done
mv "$TMP" "$OUT"
echo "-> $OUT"
