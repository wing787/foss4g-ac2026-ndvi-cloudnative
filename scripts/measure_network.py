"""GDAL のコマンドを、通信統計を有効にして繰り返し実行し、--out の CSV に追記する。

使い方:
  pixi run python scripts/measure_network.py --label ndvi_20230726 --repeat 3 \
      --config GDAL_HTTP_MULTIRANGE=SERIAL -- gdal raster pipeline ...

既定で GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR を入れる（--no-default-config で外す）。
コミット済みの結果に混ざらないよう、--out の既定は Git 管理外の data/tmp/network.csv。
results/ の CSV は measure_all.sh / measure_settings.sh が全部の計測を終えてから置き換える。
プロセスを毎回起動し直すので、GDAL の VSI キャッシュは回をまたいで効かない。
"""

from __future__ import annotations

import argparse
import csv
import os
import statistics
import subprocess
import time
from datetime import UTC, datetime

from config import SETTINGS
from netstats import parse

DEFAULT_CONFIG = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
FIELDS = ["timestamp", "label", "config", "run", "head", "get", "bytes", "files", "elapsed_s"]


def run_once(cmd: list[str], config: dict[str, str]) -> tuple[dict[str, object], str]:
    env = {**os.environ, **config, "CPL_VSIL_SHOW_NETWORK_STATS": "YES"}
    t0 = time.perf_counter()
    p = subprocess.run(cmd, check=False, env=env, capture_output=True, text=True)
    elapsed = time.perf_counter() - t0
    if p.returncode != 0:
        raise SystemExit(f"コマンドが失敗 ({p.returncode}):\n{p.stderr[-2000:]}")
    # 統計の出力先は stdout/stderr のどちらにもなりうるので両方を見る
    s = parse(p.stdout + "\n" + p.stderr)
    return {"head": s.head, "get": s.get, "bytes": s.bytes, "files": s.files,
            "elapsed_s": round(elapsed, 3)}, p.stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--config", action="append", default=[], help="KEY=VALUE（環境変数で渡す）")
    ap.add_argument("--no-default-config", action="store_true")
    ap.add_argument("--out", default=str(SETTINGS.data_dir / "tmp" / "network.csv"))
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not cmd:
        ap.error("計測するコマンドを -- の後に書く")

    config = {} if a.no_default_config else dict(DEFAULT_CONFIG)
    config.update(dict(kv.split("=", 1) for kv in a.config))
    config_str = " ".join(f"{k}={v}" for k, v in sorted(config.items()))

    rows = []
    for i in range(1, a.repeat + 1):
        r, _ = run_once(cmd, config)
        rows.append(r)
        print(f"[{a.label}] run {i}: {r}")

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    new_file = not os.path.exists(a.out)
    with open(a.out, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            w.writeheader()
        ts = datetime.now(UTC).isoformat(timespec="seconds")
        for i, r in enumerate(rows, 1):
            w.writerow({"timestamp": ts, "label": a.label, "config": config_str, "run": i, **r})

    med = statistics.median(float(r["elapsed_s"]) for r in rows)  # type: ignore[arg-type]
    print(f"[{a.label}] median elapsed {med:.3f}s, GET {rows[0]['get']}, bytes {rows[0]['bytes']}")


if __name__ == "__main__":
    main()
