"""4 章: 2023 年版（jp2 で再計算）と今回の版（GDAL CLI の GeoParquet）の月別統計を並べる。

出力: results/compare_old_new.csv
- old_*: 2023 年版の手順を 2023 年の jp2 に当てた値（old_method.py --source jp2）
- new_*: ndvi_pipeline.sh の zonal-stats（GeoParquet）
- cogemu_mean_diff: COG に +1000 を戻して再現した旧版 mean と jp2 の旧版 mean の差（再現方法の検算）
- py_vs_gdal_mean_diff: 同じ画素を Python で計算した新版 mean と GDAL zonal-stats の差
- new_mean_excl_dn1: B04 か B08 の DN が 1 の画素を除いた新版 mean（反射率 0 以下が 1 に丸められた影響を見る）
- dn1_pixels: 除いた画素数
また、2023 年にダウンロードした SAFE.zip のサイズを results/old_download_sizes.csv に書く。
"""

from __future__ import annotations

import pandas as pd
from config import SETTINGS


def build(new: pd.DataFrame, old_jp2: pd.DataFrame, old_cog: pd.DataFrame) -> pd.DataFrame:
    """純粋な結合と差分。列名は上のとおり。"""
    n = new.rename(columns={k: f"new_{k}" for k in ("mean", "min", "max", "count")})
    o = old_jp2[["date", "old_mean", "old_max", "old_min", "old_count"]]
    c = old_cog[["date", "old_mean", "new_mean", "new_mean_excl_dn1", "dn1_pixels"]].rename(
        columns={"old_mean": "cogemu_old_mean", "new_mean": "py_new_mean"})
    m = n.merge(o, on="date").merge(c, on="date").sort_values("date")
    m["mean_diff_new_minus_old"] = m["new_mean"] - m["old_mean"]
    # 同じ値の日は同順位（上の順位）にそろえる
    m["rank_old"] = m["old_mean"].rank(ascending=False, method="min").astype(int)
    m["rank_new"] = m["new_mean"].rank(ascending=False, method="min").astype(int)
    m["cogemu_mean_diff"] = m["cogemu_old_mean"] - m["old_mean"]
    m["py_vs_gdal_mean_diff"] = m["py_new_mean"] - m["new_mean"]
    cols = ["date", "old_mean", "new_mean", "mean_diff_new_minus_old", "rank_old", "rank_new",
            "old_min", "new_min", "old_max", "new_max", "old_count", "new_count",
            "cogemu_mean_diff", "py_vs_gdal_mean_diff", "new_mean_excl_dn1", "dn1_pixels"]
    return m[cols].reset_index(drop=True)


def main() -> None:
    r = SETTINGS.results_dir
    out = build(pd.read_parquet(r / "ndvi_forest_new.parquet"),
                pd.read_csv(r / "old_method_jp2.csv"), pd.read_csv(r / "old_method_cog.csv"))
    out["new_count"] = out["new_count"].astype(int)
    out.to_csv(r / "compare_old_new.csv", index=False, float_format="%.6g")
    pd.set_option("display.width", 250)
    print(out.to_string())

    sizes = sorted((p.name, p.stat().st_size) for p in (SETTINGS.data_dir / "2023").glob("*.SAFE.zip"))
    df = pd.DataFrame(sizes, columns=["file", "bytes"])
    df.to_csv(r / "old_download_sizes.csv", index=False)
    print(f"SAFE.zip {len(df)} 個, 合計 {df.bytes.sum():,} bytes, 平均 {df.bytes.mean():,.0f}")


if __name__ == "__main__":
    main()
