"""Earth Search で対象 9 日の Sentinel-2 L2A を検索し、結果と「選ぶ」段の通信量を保存する。

出力:
- data/stac/search_items.json   検索で返った全 Item（FeatureCollection）
- results/scenes.csv            採用した 9 シーン（日付・ID・雲量・B04/B08 の URL）
- results/stac_search_stats.json 検索の HTTP リクエスト数と受信バイト数
"""

from __future__ import annotations

import csv
import json
import time

import requests
from config import SETTINGS
from pystac_client import Client
from pystac_client.stac_api_io import StacApiIO
from stac_select import pick_per_date


def main() -> None:
    log: list[dict[str, object]] = []

    def hook(resp: requests.Response, *args: object, **kwargs: object) -> None:
        # body_bytes は展開後の本文、content_length は転送時のサイズ（gzip なら圧縮後）。合計には前者を使う
        raw = resp.headers.get("Content-Length")
        log.append(
            {
                "method": resp.request.method,
                "url": resp.url,
                "status": resp.status_code,
                "body_bytes": len(resp.content),
                "content_length": int(raw) if raw else None,
                "content_encoding": resp.headers.get("Content-Encoding"),
            }
        )

    io = StacApiIO()
    io.session.hooks["response"].append(hook)

    t0 = time.perf_counter()
    client = Client.open(SETTINGS.stac_api, stac_io=io)
    search = client.search(
        collections=[SETTINGS.collection],
        bbox=SETTINGS.search_bbox,
        datetime="2023-01-01/2023-12-31",
        limit=100,
    )
    fc = search.item_collection_as_dict()
    elapsed = time.perf_counter() - t0

    chosen = pick_per_date(fc["features"], SETTINGS.target_dates)

    stac_dir = SETTINGS.data_dir / "stac"
    stac_dir.mkdir(parents=True, exist_ok=True)
    (stac_dir / "search_items.json").write_text(json.dumps(fc))
    (stac_dir / "chosen_items.json").write_text(
        json.dumps({"type": "FeatureCollection", "features": list(chosen.values())})
    )

    SETTINGS.results_dir.mkdir(exist_ok=True)
    with (SETTINGS.results_dir / "scenes.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "id", "cloud_cover", "nodata_pct", "processing_baseline",
                    "boa_offset_applied", "red", "nir"])
        for d, it in chosen.items():
            p = it["properties"]
            w.writerow([d, it["id"], p.get("eo:cloud_cover"), p.get("s2:nodata_pixel_percentage"),
                        p.get("s2:processing_baseline"), p.get("earthsearch:boa_offset_applied"),
                        it["assets"]["red"]["href"], it["assets"]["nir"]["href"]])

    stats = {
        "endpoint": SETTINGS.stac_api,
        "items_returned": len(fc["features"]),
        "items_chosen": len(chosen),
        "requests": len(log),
        "body_bytes_total": sum(int(r["body_bytes"]) for r in log),  # type: ignore[call-overload]
        "elapsed_s": round(elapsed, 3),
        "log": log,
    }
    (SETTINGS.results_dir / "stac_search_stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False)
    )
    print(json.dumps({k: v for k, v in stats.items() if k != "log"}, indent=2))
    for r in log:
        print(r["method"], r["status"], r["body_bytes"], r["content_encoding"], str(r["url"])[:100])


if __name__ == "__main__":
    main()
