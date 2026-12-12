#!/usr/bin/env bash
# 3 章: GDAL CLI だけで「STAC で選んだ COG → NDVI → 森林で zonal-stats → GeoParquet」を作る。
#
# 1. 森林ポリゴンを 1 つのマルチポリゴンにまとめる（2023 年版と同じく森林全体で 1 つの統計を出すため）
# 2. 日ごとに B04/B08 を /vsicurl/ で読む NDVI を .gdalg.json として保存する（中身はコマンド 1 行。画素は持たない）
# 3. .gdalg.json を入力に zonal-stats を回し、日ごとの Parquet にする
# 4. 9 日分を 1 つの GeoParquet にまとめる（date 列つき）
#
# 使い方: pixi run bash scripts/ndvi_pipeline.sh [FOREST_GEOJSON] [YYYY-MM-DD ...]
set -euo pipefail
cd "$(dirname "$0")/.."

FOREST="${1:-data/2023/re_only_MainLand_a001130020160207.geojson}"
shift || true
DATES=("$@")
[ ${#DATES[@]} -gt 0 ] || DATES=($(tail -n +2 results/scenes.csv | cut -d, -f1))

ZONE=data/forest_zone.fgb
GDALG_DIR=results/gdalg
ZONAL_DIR=data/zonal
OUT=results/ndvi_forest_new.parquet
mkdir -p "$GDALG_DIR" "$ZONAL_DIR"
export GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR

# 1. 森林を 1 フィーチャに（重なりがあっても、ラスタ化すれば各画素は 1 回だけ数える）
#    2023 年版の GeoJSON は座標が EPSG:32654 なのに crs メンバーが無い（= WGS84 と解釈される）ので、
#    再投影せずに CRS だけ付け直す
FOREST_CRS="${FOREST_CRS:-EPSG:32654}"
if [ ! -f "$ZONE" ] || [ "$FOREST" -nt "$ZONE" ]; then
  gdal vector pipeline read "$FOREST" ! edit --crs "$FOREST_CRS" ! combine \
    ! write --overwrite --output-layer forest "$ZONE"
fi

for d in "${DATES[@]}"; do
  row=$(grep "^$d," results/scenes.csv)
  red=$(echo "$row" | cut -d, -f7)
  nir=$(echo "$row" | cut -d, -f8)
  g="$GDALG_DIR/ndvi_${d}.gdalg.json"

  # 2. NDVI。入力の nodata（0）は --propagate-nodata で出力の NaN にする。
  #    Earth Search の DN はオフセット適用済み（earthsearch:boa_offset_applied=true）なので、そのまま使える。
  #    式は muparser の "(N - R) / (N + R)" ではなく、GDAL 組み込みの norm_diff（(1つ目-2つ目)/(1つ目+2つ目)）で書く。
  #    QGIS 4.4.0 の macOS 公式版が同梱する GDAL は muparser なしのビルドで、muparser の式の .gdalg.json を開けないため
  gdal raster calc --overwrite -f GDALG \
    -i "N=/vsicurl/$nir" -i "R=/vsicurl/$red" \
    --dialect builtin --flatten --calc norm_diff \
    --ot Float32 --nodata nan --propagate-nodata "$g"

  # 3. zonal-stats。--pixels default は画素中心（2023 年版の rasterio.mask と同じ）
  gdal raster zonal-stats --overwrite -q \
    -i "$g" --zones "$ZONE" --pixels default \
    --stat mean --stat min --stat max --stat count --include-geom \
    "$ZONAL_DIR/${d}.parquet"
  echo "done $d"
done

# 4. まとめる。集計は元のポリゴンで済んでいるので、添えるジオメトリは 1 画素（10m）で簡略化して小さくする。
#    combine の結果は GeometryCollection なので、QGIS で扱いやすい MultiPolygon にする
gdal vector pipeline -q concat --mode single \
    --source-layer-field-name date --source-layer-field-content '{LAYER_NAME}' \
    $(printf "$ZONAL_DIR/%s.parquet " "${DATES[@]}") \
  ! simplify --tolerance 10 \
  ! set-geom-type --geometry-type MULTIPOLYGON \
  ! write --overwrite --lco COMPRESSION=ZSTD "$OUT"
gdal vector info --summary "$OUT"
