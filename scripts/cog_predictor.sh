#!/usr/bin/env bash
# 5.3: 実データ（Earth Search の B04/B08、UInt16）で、圧縮方式と PREDICTOR の有無による COG の容量差を測る。
# 多摩地域の bbox を 1 回だけ切り出して手元に置き、そこから各設定で COG を書き出す。
# 使い方: pixi run bash scripts/cog_predictor.sh [YYYY-MM-DD]
set -euo pipefail
cd "$(dirname "$0")/.."

DATE="${1:-2023-07-26}"
BBOX="138.94,35.50,139.45,35.90"   # config.py の search_bbox と同じ
OUT=data/cog_predictor
RES=results/cog_predictor.csv
mkdir -p "$OUT"
export GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR

row=$(grep "^$DATE," results/scenes.csv)
echo "date,band,compress,predictor,level,bytes" > "$RES.tmp"
for band in red nir; do
  if [ "$band" = red ]; then url=$(echo "$row" | cut -d, -f7); else url=$(echo "$row" | cut -d, -f8); fi
  src="$OUT/${DATE}_${band}_src.tif"
  [ -f "$src" ] || gdal raster clip --bbox "$BBOX" --bbox-crs EPSG:4326 \
      --co COMPRESS=NONE --co TILED=YES "/vsicurl/$url" "$src"
  for comp in LZW DEFLATE ZSTD; do
    for pred in NO YES; do
      dst="$OUT/${DATE}_${band}_${comp}_pred${pred}.tif"
      gdal raster convert --overwrite -f COG --co COMPRESS=$comp --co PREDICTOR=$pred \
          --co BLOCKSIZE=1024 --co OVERVIEWS=AUTO "$src" "$dst" >/dev/null
      echo "$DATE,$band,$comp,$pred,default,$(stat -f%z "$dst" 2>/dev/null || stat -c%s "$dst")" >> "$RES.tmp"
    done
  done
  echo "$DATE,$band,NONE,NO,-,$(stat -f%z "$src" 2>/dev/null || stat -c%s "$src")" >> "$RES.tmp"
done
mv "$RES.tmp" "$RES"
gdal raster info "$OUT/${DATE}_red_src.tif" | grep -E "Size is"
column -s, -t "$RES"
