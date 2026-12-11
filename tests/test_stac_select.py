import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from stac_select import pick_per_date


def _item(id_: str, dt: str, nodata: float) -> dict:
    return {"id": id_, "properties": {"datetime": dt, "s2:nodata_pixel_percentage": nodata}}


def test_pick_lowest_nodata_per_date() -> None:
    items = [
        _item("a_0", "2023-10-24T01:37:00Z", 15.2),
        _item("a_1", "2023-10-24T01:37:00Z", 66.6),
        _item("b_0", "2023-11-03T01:37:00Z", 0.0),
        _item("x", "2023-11-04T01:37:00Z", 0.0),
    ]
    got = pick_per_date(items, ["2023-10-24", "2023-11-03"])
    assert [v["id"] for v in got.values()] == ["a_0", "b_0"]


def test_missing_date_raises() -> None:
    with pytest.raises(ValueError):
        pick_per_date([_item("a", "2023-01-01T00:00:00Z", 0)], ["2023-01-02"])
