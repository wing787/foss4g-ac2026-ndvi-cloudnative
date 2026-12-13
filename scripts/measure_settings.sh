#!/usr/bin/env bash
# 5.4: GDAL の設定を基準から 1 つずつ変えて、1 日分の zonal-stats の通信量と時間を比べる。
# 回線の時間変動が特定の設定に偏らないよう、「全設定を 1 周」を ROUNDS 回くり返す。
# 出力は毎回作り直す（古い計測と混ぜない）。途中で失敗したときは、既存の CSV を残す。
# 使い方: pixi run bash scripts/measure_settings.sh [YYYY-MM-DD]
#   一部の設定だけ: ONLY="baseline num_threads_all" ROUNDS=4 OUT=results/network_settings_pair.csv を前に付ける
set -euo pipefail
cd "$(dirname "$0")/.."
DATE="${1:-2023-07-26}"
ROUNDS="${ROUNDS:-3}"
if [[ -n "${ONLY:-}" && -z "${OUT:-}" ]]; then
  echo "ONLY で絞るときは OUT も指定する（全設定の結果を一部だけの結果で置き換えないため）" >&2
  exit 2
fi
OUT="${OUT:-results/network_settings.csv}"
TMP=data/tmp/measure_settings.csv
mkdir -p data/tmp
rm -f "$TMP"
CMD=(gdal raster zonal-stats --overwrite -q -i "results/gdalg/ndvi_${DATE}.gdalg.json"
     --zones data/forest_zone.fgb --pixels default
     --stat mean --stat min --stat max --stat count "data/tmp/measure_settings.parquet")

m() {  # m ラベル [measure_network.py の引数...]
  local label="$1"; shift
  [[ -z "${ONLY:-}" || " $ONLY " == *" $label "* ]] || return 0   # ONLY="baseline num_threads_all" で絞り込む
  python scripts/measure_network.py --label "$label" --repeat 1 --out "$TMP" "$@" -- "${CMD[@]}"
}

for i in $(seq "$ROUNDS"); do
  echo "== round $i"
  m baseline                                  # GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR のみ
  m readdir_default   --no-default-config     # 何も設定しない
  m multirange_serial --config GDAL_HTTP_MULTIRANGE=SERIAL
  m merge_ranges_no   --config GDAL_HTTP_MERGE_CONSECUTIVE_RANGES=NO
  m vsi_cache         --config VSI_CACHE=TRUE
  m num_threads_all   --config GDAL_NUM_THREADS=ALL_CPUS
  m http2             --config GDAL_HTTP_VERSION=2
  m ingested_32k      --config GDAL_INGESTED_BYTES_AT_OPEN=32768
done
mv "$TMP" "$OUT"
echo "-> $OUT"
