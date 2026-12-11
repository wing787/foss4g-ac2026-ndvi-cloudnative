# scripts

検証用スクリプト。I/O（STAC 検索・HTTP 読み出し・書き出し）と、純粋な変換ロジック（NDVI 計算・集計・通信統計の解析）は分けて書く。
ロジックのテストは `tests/`（`pixi run test`）。

| ファイル | 記事の章 | 中身 | 出力 |
|---|---|---|---|
| `config.py` | - | 対象 9 日、STAC エンドポイント、検索 bbox | - |
| `search_stac.py` | 3, 5.2 | Earth Search で 2023 年の 54SUE を検索し、対象日ごとに 1 シーンを選ぶ。検索の HTTP 回数とバイト数も記録 | `results/scenes.csv`, `results/stac_search_stats.json` |
| `stac_select.py` | 3 | （ロジック）同じ日に複数 Item があれば nodata 率の低い方を選ぶ | - |
| `ndvi_pipeline.sh` | 3 | GDAL CLI のみ: 森林を 1 フィーチャに → NDVI の `.gdalg.json` → zonal-stats → GeoParquet | `results/gdalg/`, `results/ndvi_forest_new.parquet` |
| `old_method.py` | 4 | 2023 年版の処理（オフセット未補正・0 埋め）を再計算。`--source jp2` で 2023 年の SAFE.zip から直接も計算できる | `results/old_method_{cog,jp2}.csv` |
| `ndvi_logic.py` | 4 | （ロジック）2023 年版と今回の版の NDVI・統計、オフセットの戻し | - |
| `compare_results.py` | 4, 5.1 | 旧版（jp2）と新版（GeoParquet）の月別統計を並べる。COG での再現と Python 計算の検算列つき。2023 年の SAFE.zip のサイズも記録 | `results/compare_old_new.csv`, `results/old_download_sizes.csv` |
| `measure_all.sh` | 5.1 | 9 日分の zonal-stats を `measure_network.py` で各 3 回計測 | `results/network.csv` |
| `checks/cog_vs_jp2.py` | 4 | 検算: COG の DN が jp2 の DN − 1000 になっているか | 標準出力 |
| `measure_network.py` | 5, 6 | 任意の GDAL コマンドを `CPL_VSIL_SHOW_NETWORK_STATS=YES` で繰り返し実行し、HEAD/GET 回数・バイト・時間を記録 | `results/network.csv` |
| `netstats.py` | 5 | （ロジック）GDAL の通信統計 JSON の解析 | - |
| `cog_predictor.sh` | 5.3 | 多摩の範囲を切り出し、圧縮方式 × PREDICTOR の有無で COG の容量を比べる | `results/cog_predictor.csv` |

入力（Git 管理外）: 2023 年の SAFE.zip 9 個と森林ポリゴンを `data/2023/` に置く。jp2 を読むため pixi 環境に `libgdal-jp2openjpeg` を入れている。

森林ポリゴンは 2023 年版で使った `re_only_MainLand_a001130020160207.geojson`（国土数値情報 A13 東京都 平成27年版を加工）。座標は EPSG:32654 だが GeoJSON に crs が無いので、`ndvi_pipeline.sh` で CRS を付け直して `data/forest_zone.fgb` にする。`old_method.py` もこの fgb を使う。
