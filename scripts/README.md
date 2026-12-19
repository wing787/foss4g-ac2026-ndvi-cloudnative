# scripts

検証用スクリプト。I/O（STAC 検索・HTTP 読み出し・書き出し）と、純粋な変換ロジック（NDVI 計算・集計・通信統計の解析）は分けて書く。
ロジックのテストは `tests/`（`pixi run test`）。

| ファイル | 記事の章 | 中身 | 出力 |
|---|---|---|---|
| `config.py` | - | 対象 9 日、STAC エンドポイント、検索 bbox | - |
| `search_stac.py` | 3, 5.2 | Earth Search で 2023 年の 54SUE を検索し、対象日ごとに 1 シーンを選ぶ。検索の HTTP 回数とバイト数も記録 | `results/scenes.csv`, `results/stac_search_stats.json` |
| `stac_select.py` | 3 | （ロジック）同じ日に複数 Item があれば nodata 率の低い方を選ぶ | - |
| `ndvi_pipeline.sh` | 3 | GDAL CLI のみ: 森林を 1 フィーチャに → NDVI の `.gdalg.json` → zonal-stats → GeoParquet | `results/gdalg/`, `results/ndvi_forest_new.parquet` |
| `one_pipeline.sh` | 3, 5.1 | 同じ処理を `gdal pipeline` 1 本で行う版。通信量を記録し、`ndvi_pipeline.sh` の結果と比べる | `results/network_one_pipeline.csv` |
| `old_method.py` | 4 | 2023 年版の処理（オフセット未補正・0 埋め）を再計算。`--source jp2` で 2023 年の SAFE.zip から直接も計算できる | `results/old_method_{cog,jp2}.csv` |
| `ndvi_logic.py` | 4 | （ロジック）2023 年版と今回の版の NDVI・統計、オフセットの戻し | - |
| `compare_results.py` | 4, 5.1 | 旧版（jp2）と新版（GeoParquet）の月別統計を並べる。COG での再現と Python 計算の検算列つき。2023 年の SAFE.zip のサイズも記録 | `results/compare_old_new.csv`, `results/old_download_sizes.csv` |
| `measure_all.sh` | 5.1 | 9 日分の zonal-stats を `measure_network.py` で各 3 回計測。出力は毎回作り直す | `results/network.csv` |
| `measure_settings.sh` | 5.4 | GDAL の設定を 1 つずつ変えて 7/26 の zonal-stats を計測（全設定を 1 周ずつ、3 周）。出力は毎回作り直す | `results/network_settings.csv`, `results/network_settings_pair.csv`（基準と NUM_THREADS だけを交互に 4 回） |
| `qgis_python.sh` | 4.3, 6 | QGIS.app 同梱の Python で PyQGIS を画面なしで動かす（macOS） | - |
| `qgis_network.py` | 6 | QGIS の STAC 機能が作る URI で B04/B08 を開き、全体 → 森林 → 5km 四方と描画したときの通信を数える。`.gdalg.json` も同様 | `results/qgis_network.csv` |
| `qgis_as_geopandas.py`, `cross_check.py` | 4.3 | GDAL / `read_parquet(URL)` / `as_geopandas()` の 3 経路で同じ値が読めるか | `results/cross_check.csv` |
| `parquet_matrix.sh`, `parquet_read_check.py` | 3 末 | GeoParquet の書き方 5 通り × リーダー 4 つ | `results/parquet_matrix.csv` |
| `build_report.py`, `report_template.html` | - | `results/` の計測値を読み、1 ファイルで完結する HTML レポートを作る | `results/report.html` |
| `range_server.py` | 4.3 | Range 対応のローカル HTTP サーバー（リクエストの観察用） | 標準出力 |
| `checks/cog_vs_jp2.py` | 4 | 検算: 森林の全画素で、COG の DN = jp2 の DN − 1000 か。反射率 0 以下の画素が COG でどの値になるかも数える | `results/cog_vs_jp2.csv` |
| `checks/window_blocks.py` | 5.1 | 検算: 森林の範囲にかかる COG のブロックの合計サイズ（転送量の下限の目安） | `results/window_blocks.csv` |
| `measure_network.py` | 5, 6 | 任意の GDAL コマンドを `CPL_VSIL_SHOW_NETWORK_STATS=YES` で繰り返し実行し、HEAD/GET 回数・バイト・時間を追記 | `--out`（既定は `data/tmp/network.csv`） |
| `netstats.py` | 5 | （ロジック）GDAL の通信統計 JSON の解析 | - |
| `cog_predictor.sh` | 5.3 | 多摩の範囲を切り出し、圧縮方式 × PREDICTOR の有無で COG の容量を比べる | `results/cog_predictor.csv` |

入力（Git 管理外）: 2023 年の SAFE.zip 9 個と森林ポリゴンを `data/2023/` に置く。jp2 を読むため pixi 環境に `libgdal-jp2openjpeg` を入れている。

森林ポリゴンは 2023 年版で使った `re_only_MainLand_a001130020160207.geojson`（国土数値情報 A13 東京都 平成27年版を加工）。座標は EPSG:32654 だが GeoJSON に crs が無いので、`ndvi_pipeline.sh` で CRS を付け直して `data/forest_zone.fgb` にする。`old_method.py` もこの fgb を使う。
