import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from netstats import parse

SAMPLE = """0...10...100 - done.
Network statistics:
{
  "methods":{"HEAD":{"count":2},"GET":{"count":4,"downloaded_bytes":5831231}},
  "handlers":{"vsicurl":{"methods":{},"files":{"/vsicurl/a.tif":{},"/vsicurl/b.tif":{}}}}
}
"""


def test_parse_counts() -> None:
    s = parse(SAMPLE)
    assert (s.head, s.get, s.bytes, s.files) == (2, 4, 5831231, 2)


def test_parse_missing() -> None:
    with pytest.raises(ValueError):
        parse("no stats here")
