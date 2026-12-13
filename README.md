# foss4g-ac2026-ndvi-cloudnative

[FOSS4G Advent Calendar 2026](https://qiita.com/advent-calendar/2026/foss4g) 12/23 の記事
「2023年の GDAL NDVI 解析を、STAC/COG と QGIS 4・GeoPandas の新機能で作り直して測った」の検証用リポジトリです。

## 目的

2023 年に GDAL で行った NDVI 解析（Sentinel-2 の zip を 1 日 1GB 強ダウンロードして処理）を、
STAC で選び COG を必要な部分だけ読む形に作り直し、次の 2 点を実測で確かめます。

1. **結果は一致するか**: 月別 NDVI の mean/max/min が 2023 年版と一致するか。GDAL・QGIS・GeoPandas の 3 者で同じ値になるか
2. **通信で何が起きているか**: 転送量・リクエスト数・時間がどれだけ変わるか。QGIS で表示したときはどうか

## 構成

```
.
├── pixi.toml     # GDAL CLI と Python の実行環境
├── scripts/      # 検証スクリプト（予定は scripts/README.md）
├── results/      # 集計結果（GeoParquet・CSV）と計測ログ。小さいものだけコミット
├── data/         # 入力データ・キャッシュ（Git 管理外）
└── LICENSE
```

## 環境

| ツール | 想定バージョン | 入れ方 |
|---|---|---|
| GDAL | 3.13.3 | pixi（conda-forge） |
| GeoPandas | 1.2.1 | pixi（conda-forge） |
| libarrow / pyarrow | 26.0.1（21 以上が必要） | pixi（conda-forge） |
| QGIS | 4.4.0（同梱 GDAL 3.13.3） | 公式インストーラ（macOS、pixi の環境とは別） |

上の表は検証に使っている版です（`pixi run versions` の出力と、QGIS の「QGIS について」で確認、2026-12-11）。OS は macOS（Apple Silicon）。

**なぜ pixi か**: GDAL 3.13 の CLI（`gdal pipeline` など）と Parquet ドライバは PyPI の wheel では揃わないため、conda-forge から入れる必要があります。
pixi は conda-forge のパッケージをプロジェクト単位で入れ、`pixi.lock` で版を固定できるので、uv と同じ感覚で再現環境を共有できます。

**QGIS を別にする理由**: QGIS は自分の GDAL を同梱しています。記事では「QGIS が同梱する GDAL」で動くかを見たいので、
pixi の環境には入れません。QGIS 4.4.0 が同梱する GDAL は 3.13.3 で、COG 書き出しオプションの前提（3.13 以上）を満たしています。版は pixi 側と同じですが、ビルドは違います。QGIS 4.4.0 の macOS 公式版の GDAL には muparser が入っておらず（pixi 側にはある）、`gdal raster calc` の既定の式（muparser）で作った `.gdalg.json` は QGIS で開けません。このリポジトリでは組み込み関数の `norm_diff` を使って避けています。

## 結果

計測結果をまとめたレポートは [`results/report.html`](results/report.html) です（1 ファイルで完結。ダウンロードしてブラウザで開いてください）。

## 再現手順

```bash
pixi install
pixi run versions
pixi run python scripts/search_stac.py          # 対象 9 日のシーンを選ぶ → results/scenes.csv
pixi run bash scripts/ndvi_pipeline.sh          # NDVI → 森林で集計 → results/ndvi_forest_new.parquet
pixi run bash scripts/measure_all.sh            # 9 日 × 3 回の通信量（約 2.8GB を転送）
```

`ndvi_pipeline.sh` には森林ポリゴンが必要です。国土数値情報の森林地域データ（東京都、平成 27 年）から島しょ部を除き、EPSG:32654 に変換した GeoJSON を使いました。リポジトリには含めていません。
別のポリゴンを使うときは、パスを第 1 引数に、CRS を環境変数 `FOREST_CRS` に渡します。

2023 年版との比較（`old_method.py --source jp2` など）には、2023 年にダウンロードした SAFE.zip も必要です。ほかのスクリプトは [`scripts/README.md`](scripts/README.md) にまとめています。

## 記事の原稿

記事の原稿はこのリポジトリには置きません（別の場所で管理しています）。ここには検証用のコードと結果だけを置きます。

## データの出典

Sentinel-2 L2A（Copernicus Sentinel data, 加工あり）。[Earth Search](https://element84.com/earth-search/) の STAC API と AWS 公開バケットから取得しています。

## ライセンス

コードは [MIT License](LICENSE)。Qiita に公開する記事本文は Qiita の規約に従います。
