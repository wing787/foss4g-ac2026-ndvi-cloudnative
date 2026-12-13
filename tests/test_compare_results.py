import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from compare_results import build


def test_build_diffs_and_ranks() -> None:
    new = pd.DataFrame({"date": ["a", "b"], "mean": [0.8, 0.7], "min": [-1, -1], "max": [1, 1],
                        "count": [10.0, 10.0]})
    jp2 = pd.DataFrame({"date": ["a", "b"], "old_mean": [0.4, 0.5], "old_max": [0.9, 0.9],
                        "old_min": [0, 0], "old_count": [9, 9]})
    cog = pd.DataFrame({"date": ["a", "b"], "old_mean": [0.4, 0.5001], "new_mean": [0.8, 0.7],
                        "new_mean_excl_dn1": [0.79, 0.7], "dn1_pixels": [1, 0]})
    out = build(new, jp2, cog)
    assert out["mean_diff_new_minus_old"].tolist() == pytest.approx([0.4, 0.2])
    # 旧版では b が上、新版では a が上（順位が入れ替わる）
    assert out["rank_old"].tolist() == [2, 1]
    assert out["rank_new"].tolist() == [1, 2]
    assert out["cogemu_mean_diff"].tolist() == pytest.approx([0.0, 0.0001])


def test_build_ties_share_the_upper_rank() -> None:
    d = ["a", "b", "c"]
    new = pd.DataFrame({"date": d, "mean": [0.8, 0.7, 0.7], "min": -1, "max": 1, "count": 10.0})
    jp2 = pd.DataFrame({"date": d, "old_mean": [0.5, 0.4, 0.3], "old_max": 1, "old_min": 0, "old_count": 9})
    cog = pd.DataFrame({"date": d, "old_mean": 0.4, "new_mean": 0.7, "new_mean_excl_dn1": 0.7, "dn1_pixels": 0})
    assert build(new, jp2, cog)["rank_new"].tolist() == [1, 2, 2]
