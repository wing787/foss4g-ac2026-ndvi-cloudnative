"""GDAL の CPL_VSIL_SHOW_NETWORK_STATS の出力を読む（純粋ロジック）。

GDAL はプロセス終了時に、標準エラーへ "Network statistics:" に続けて JSON を書く。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

MARKER = "Network statistics:"


@dataclass(frozen=True)
class NetStats:
    head: int
    get: int
    bytes: int
    files: int


def parse(stderr: str) -> NetStats:
    """stderr から通信統計を取り出す。見つからなければ ValueError。"""
    i = stderr.rfind(MARKER)
    if i < 0:
        raise ValueError("Network statistics が出力されていない")
    doc: dict[str, Any] = json.JSONDecoder().raw_decode(stderr[stderr.index("{", i):])[0]
    methods = doc.get("methods", {})
    files: set[str] = set()
    for handler in doc.get("handlers", {}).values():
        files.update(handler.get("files", {}).keys())
    return NetStats(
        head=int(methods.get("HEAD", {}).get("count", 0)),
        get=int(methods.get("GET", {}).get("count", 0)),
        bytes=int(methods.get("GET", {}).get("downloaded_bytes", 0)),
        files=len(files),
    )
