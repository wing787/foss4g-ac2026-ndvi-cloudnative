"""6 章: QGIS で COG と .gdalg.json を表示したとき、GDAL が出す通信を段階ごとに数える。

QGIS 同梱の Python で動かす（画面なしの PyQGIS）。QGIS の描画と同じプロセスで動く
osgeo.gdal の NetworkStatsReset / NetworkStatsGetAsSerializedJSON で、/vsicurl/ の通信を読む。
地図キャンバスの操作（全体表示 → 森林 → 5km 四方）は QgsMapRendererParallelJob で置き換えている。
1 回の起動で 1 種類だけ測る（/vsicurl/ のキャッシュを種類の間で持ち越さないため）。

使い方: bash scripts/qgis_python.sh scripts/qgis_network.py {stac_b04,stac_b08,gdalg} [OUT.csv]
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from pathlib import Path

from osgeo import gdal
from qgis.core import (
    Qgis,
    QgsApplication,
    QgsMapRendererParallelJob,
    QgsMapSettings,
    QgsRasterLayer,
    QgsRectangle,
    QgsStacController,
)
from qgis.PyQt.QtCore import QSize, QUrl

ROOT = Path(__file__).resolve().parents[1]
DATE = "2023-07-26"
SEARCH_URL = ("https://earth-search.aws.element84.com/v1/search"
              "?collections=sentinel-2-l2a&ids=S2A_54SUE_20230726_0_L2A")
SIZE = QSize(1200, 800)
FOREST = QgsRectangle(314261, 3936706, 368954, 3974490)  # 森林ポリゴンの外接矩形 (EPSG:32654)


def stats() -> dict[str, int]:
    raw = gdal.NetworkStatsGetAsSerializedJSON()
    m = (json.loads(raw) if raw else {}).get("methods", {})
    return {"head": m.get("HEAD", {}).get("count", 0), "get": m.get("GET", {}).get("count", 0),
            "bytes": m.get("GET", {}).get("downloaded_bytes", 0)}


def render(layer: QgsRasterLayer, extent: QgsRectangle, png: Path) -> float:
    ms = QgsMapSettings()
    ms.setLayers([layer])
    ms.setDestinationCrs(layer.crs())
    ms.setOutputSize(SIZE)
    ms.setExtent(extent)
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    job.renderedImage().save(str(png))
    if job.errors():
        raise RuntimeError([e.message for e in job.errors()])
    return ms.mapUnitsPerPixel()


def stac_uri(asset_key: str) -> str:
    """QGIS の STAC 機能で Item を検索し、アセットを開くときの URI を QGIS 自身に作らせる。"""
    coll = QgsStacController().fetchItemCollection(QUrl(SEARCH_URL))
    result = coll[0] if isinstance(coll, tuple) else coll
    if result is None or not result.items():
        raise RuntimeError(f"STAC Item を読めない: {coll}")
    uri = result.items()[0].assets()[asset_key].uri()
    print(f"QGIS が作った URI: provider={uri.providerKey} uri={uri.uri}")
    return str(uri.uri)


def main() -> None:
    kind = sys.argv[1]
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "results/qgis_network.csv"
    png_dir = ROOT / "data/qgis"
    png_dir.mkdir(parents=True, exist_ok=True)
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False)
    app.initQgis()
    gdal.SetConfigOption("CPL_VSIL_NETWORK_STATS_ENABLED", "YES")

    source = {"stac_b04": lambda: stac_uri("red"), "stac_b08": lambda: stac_uri("nir"),
              "gdalg": lambda: str(ROOT / f"results/gdalg/ndvi_{DATE}.gdalg.json")}[kind]()

    rows = []

    def step(name: str, fn) -> object:  # type: ignore[no-untyped-def]
        gdal.NetworkStatsReset()
        t0 = time.perf_counter()
        r = fn()
        row = {"qgis": Qgis.QGIS_VERSION, "kind": kind, "step": name,
               "m_per_px": round(r, 1) if isinstance(r, float) else "", **stats(),
               "elapsed_s": round(time.perf_counter() - t0, 2)}
        rows.append(row)
        print(row, flush=True)
        return r

    layer = step("open", lambda: QgsRasterLayer(source, kind, "gdal"))
    assert isinstance(layer, QgsRasterLayer)
    if not layer.isValid():
        raise SystemExit(f"レイヤーが無効: {source}")
    c = FOREST.center()
    step("full", lambda: render(layer, layer.extent(), png_dir / f"{kind}_full.png"))
    step("forest", lambda: render(layer, FOREST, png_dir / f"{kind}_forest.png"))
    step("zoom5km", lambda: render(layer, QgsRectangle(c.x() - 2500, c.y() - 2500, c.x() + 2500, c.y() + 2500),
                                   png_dir / f"{kind}_zoom5km.png"))
    step("zoom5km_again", lambda: render(
        layer, QgsRectangle(c.x() - 2500, c.y() - 2500, c.x() + 2500, c.y() + 2500),
        png_dir / f"{kind}_zoom5km.png"))

    new = not out.exists()
    with out.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        if new:
            w.writeheader()
        w.writerows(rows)
    sys.stdout.flush()
    os._exit(0)  # 画面なし実行では QGIS の終了処理で落ちることがあるため、書き出し後に直接抜ける


if __name__ == "__main__":
    main()
