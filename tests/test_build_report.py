import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_report import span


def test_span_shows_range_only_when_values_differ() -> None:
    assert span(pd.Series([32, 32, 32])) == "32"
    assert span(pd.Series([31, 33, 32])) == "31〜33"
    assert span(pd.Series([102.46, 102.47]), ".1f") == "102.5"
