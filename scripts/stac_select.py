"""STAC 検索結果から、対象日ごとに使う 1 シーンを選ぶ（純粋ロジック）。"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

Item = Mapping[str, Any]


def acquisition_date(item: Item) -> str:
    """Item の取得日（UTC, YYYY-MM-DD）。"""
    return str(item["properties"]["datetime"])[:10]


def pick_per_date(items: Iterable[Item], dates: Iterable[str]) -> dict[str, Item]:
    """対象日ごとに、nodata 率が最も低い Item を 1 つ選ぶ。

    Earth Search では同じ日・同じタイルに複数の Item（例: ``_0_`` と ``_1_``）が
    あることがある。データストリップの分割で片方は欠けが多いので、欠けの少ない方を使う。
    """
    wanted = set(dates)
    best: dict[str, Item] = {}
    for item in items:
        d = acquisition_date(item)
        if d not in wanted:
            continue
        nodata = float(item["properties"].get("s2:nodata_pixel_percentage", 100.0))
        current = best.get(d)
        if current is None or nodata < float(
            current["properties"].get("s2:nodata_pixel_percentage", 100.0)
        ):
            best[d] = item
    missing = wanted - best.keys()
    if missing:
        raise ValueError(f"対象日に Item が見つからない: {sorted(missing)}")
    return dict(sorted(best.items()))
