"""検証全体で共有する設定（対象日・STAC エンドポイント・パス）。"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseModel):
    stac_api: str = "https://earth-search.aws.element84.com/v1"
    collection: str = "sentinel-2-l2a"
    # 2023 年記事（Qiita wing787, FOSS4G AC 2023）で使った 9 日。記事本文の記載どおり。
    target_dates: list[str] = [
        "2023-01-02",
        "2023-02-06",
        "2023-03-08",
        "2023-04-27",
        "2023-05-17",
        "2023-07-26",
        "2023-10-24",
        "2023-11-03",
        "2023-12-08",
    ]
    # 東京都多摩地域を囲む概略 bbox（lon_min, lat_min, lon_max, lat_max）。検索用で、集計範囲ではない。
    search_bbox: tuple[float, float, float, float] = (138.94, 35.50, 139.45, 35.90)
    data_dir: Path = ROOT / "data"
    results_dir: Path = ROOT / "results"


SETTINGS = Settings()
