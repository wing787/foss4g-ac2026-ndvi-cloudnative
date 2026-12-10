# scripts

検証用スクリプトを置く。I/O（STAC 検索・ダウンロード・書き出し）と、純粋な変換ロジック（NDVI 計算・集計値の比較）は分けて書く。

予定:

| ファイル | 記事の章 | 中身 |
|---|---|---|
| `search_stac.py` | 3 | Earth Search で対象シーンを検索し、B04/B08 の URL を書き出す |
| `pipeline.sh` | 3 | `gdal pipeline` で calc・clip → `.gdalg.json`、`gdal raster zonal-stats` → GeoParquet |
| `compare_results.py` | 4 | 2023 年版と新パイプラインの月別 mean/max/min を比較 |
| `measure_network.sh` | 5, 6 | `CPL_VSIL_SHOW_NETWORK_STATS` などで転送量・リクエスト数を記録 |
