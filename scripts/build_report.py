"""results/ の計測値から、1 ファイルで完結する HTML レポート（results/report.html）を作る。

数値は CSV / JSON / Parquet から読んで埋め込む。本文の文章だけが手書き。
使い方: pixi run python scripts/build_report.py
"""

from __future__ import annotations

import base64
import html
import json
from collections.abc import Sequence
from datetime import date

import pandas as pd
from config import SETTINGS

R = SETTINGS.results_dir
MB = 1e6
GB = 1e9


def table(headers: Sequence[str], rows: Sequence[Sequence[object]], num_from: int = 1) -> str:
    """num_from 列目以降を数値として右寄せする表。セルは文字列なら HTML エスケープする。"""
    def cls(i: int) -> str:
        return ' class="n"' if i >= num_from else ""

    head = "".join(f"<th{cls(i)}>{html.escape(h)}</th>" for i, h in enumerate(headers))
    body = "".join(
        "<tr>" + "".join(f"<td{cls(i)}>{html.escape(str(c))}</td>" for i, c in enumerate(r)) + "</tr>"
        for r in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def ndvi_chart(df: pd.DataFrame) -> str:
    """2023 年版と今回の版の平均 NDVI の折れ線（横軸は実際の日付間隔）。"""
    w, h, left, right, top, bottom = 760, 330, 44, 92, 16, 34
    doy = [date.fromisoformat(d).timetuple().tm_yday for d in df["date"]]

    def x(day: float) -> float:
        return left + (day - 1) / 364 * (w - left - right)

    def y(v: float) -> float:
        return top + (1 - v) * (h - top - bottom)

    out = [(f'<svg viewBox="0 0 {w} {h}" id="ndvi" role="img" '
           'aria-label="森林の平均NDVI。今回の版は9日とも2023年版より高い。値は下の表にある">')]
    for t in (0, 0.25, 0.5, 0.75, 1):
        out.append(f'<line class="grid" x1="{left}" x2="{w - right}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                   f'<text class="tick" x="{left - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{t:.2f}</text>')
    for m in range(1, 13, 2):
        d = date(2023, m, 1).timetuple().tm_yday
        out.append(f'<text class="tick" x="{x(d):.1f}" y="{h - 10}">{m}月</text>')
    out.append(f'<line id="cross" class="cross" y1="{top}" y2="{h - bottom}" x1="0" x2="0" visibility="hidden"/>')
    for col, css, name in (("new_mean", "s1", "今回の版"), ("old_mean", "s2", "2023年版")):
        pts = [(x(d), y(v)) for d, v in zip(doy, df[col], strict=True)]
        out.append(f'<polyline class="line {css}" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}"/>')
        out += [f'<circle class="dot {css}" cx="{a:.1f}" cy="{b:.1f}" r="4.5"/>' for a, b in pts]
        out.append(f'<text class="name" x="{pts[-1][0] + 12:.1f}" y="{pts[-1][1] + 4:.1f}">{name}</text>')
    pts_js = [{"x": round(x(d), 1), "date": s, "n": f"{n:.3f}", "o": f"{o:.3f}"}
              for d, s, n, o in zip(doy, df["date"], df["new_mean"], df["old_mean"], strict=True)]
    out.append("</svg>")
    return f'<div class="chart">{"".join(out)}<div id="tip" hidden></div></div>' \
           f'<script>const PTS={json.dumps(pts_js)};</script>'


def span(s: pd.Series, spec: str = ".0f") -> str:
    """くり返し計測した値。表示の桁で全部同じなら 1 つ、違えば「最小〜最大」。"""
    lo, hi = format(s.min(), spec), format(s.max(), spec)
    return lo if lo == hi else f"{lo}〜{hi}"


def bars(rows: Sequence[tuple[str, float, str, str]]) -> str:
    """横棒。(ラベル, 値, 表示, css クラス)。最大値の棒を幅の 80% にする（残りは数値の表示用）。"""
    top = max(r[1] for r in rows)
    return '<div class="bars">' + "".join(
        f'<div class="bl">{html.escape(n)}</div><div class="bt"><span class="bar {c}" '
        f'style="width:{v / top * 80:.2f}%" title="{html.escape(n)}: {html.escape(t)}"></span>'
        f'<span class="bv">{html.escape(t)}</span></div>' for n, v, t, c in rows) + "</div>"


def build() -> str:
    cmp_ = pd.read_csv(R / "compare_old_new.csv")
    net = pd.read_csv(R / "network.csv")
    sizes = pd.read_csv(R / "old_download_sizes.csv")
    pred = pd.read_csv(R / "cog_predictor.csv")
    sett = pd.read_csv(R / "network_settings.csv")
    pair = pd.read_csv(R / "network_settings_pair.csv")
    qgis = pd.read_csv(R / "qgis_network.csv")
    pq = pd.read_csv(R / "parquet_matrix.csv")
    cross = pd.read_csv(R / "cross_check.csv")
    dn = pd.read_csv(R / "cog_vs_jp2.csv")
    stac = json.loads((R / "stac_search_stats.json").read_text())

    day = net.groupby("label").agg(get=("get", "median"), head=("head", "median"),
                                   bytes=("bytes", "median"), t=("elapsed_s", "median"))
    old_total, new_total = sizes["bytes"].sum(), day["bytes"].sum()
    diff = cmp_["mean_diff_new_minus_old"]
    img = base64.b64encode((R / "img/qgis_ndvi_forest.jpg").read_bytes()).decode()

    t_ndvi = table(
        ["日付", "2023年版", "今回の版", "差", "順位（2023年版）", "順位（今回）"],
        [[r.date, f"{r.old_mean:.3f}", f"{r.new_mean:.3f}", f"{r.mean_diff_new_minus_old:+.3f}",
          r.rank_old, r.rank_new] for r in cmp_.itertuples()])
    t_minmax = table(
        ["日付", "最小（2023年版）", "最小（今回）", "最大（2023年版）", "最大（今回）", "有効画素（2023年版）", "有効画素（今回）"],
        [[r.date, f"{r.old_min:.3f}", f"{r.new_min:.3f}", f"{r.old_max:.3f}", f"{r.new_max:.3f}",
          f"{r.old_count:,}", f"{r.new_count:,}"] for r in cmp_.itertuples()])
    t_dn1 = table(
        ["日付", "平均NDVI（全画素）", "平均NDVI（DN=1を除く）", "差", "除いた画素", "森林に占める割合"],
        [[r.date, f"{r.new_mean:.4f}", f"{r.new_mean_excl_dn1:.4f}", f"{r.new_mean_excl_dn1 - r.new_mean:+z.4f}",
          f"{r.dn1_pixels:,}", f"{r.dn1_pixels / r.new_count * 100:.2f}%"] for r in cmp_.itertuples()])
    t_dn = table(
        ["日付", "バンド", "DN 1001以上", "うち「jp2−1000」と不一致", "DN 1〜1000", "COGでの値", "DN 0（nodata）"],
        [[r.date, r.band, f"{r.bright:,}", r.bright_mismatch, f"{r.dark:,}",
          "—" if pd.isna(r.dark_cog_values) else str(r.dark_cog_values).removesuffix(".0"), r.nodata]
         for r in dn.itertuples()], 2)

    zip_by_day = {f"{n[11:15]}-{n[15:17]}-{n[17:19]}": b
                  for n, b in zip(sizes["file"], sizes["bytes"], strict=True)}
    t_net = table(
        ["日付", "2023年のzip（MB）", "今回（MB）", "GET", "HEAD", "時間の中央値（秒）"],
        [[d, f"{zip_by_day[d] / MB:,.0f}", f"{r.bytes / MB:.1f}", f"{r.get:g}", f"{r.head:g}", f"{r.t:.1f}"]
         for d, r in ((str(i)[6:16], r) for i, r in zip(day.index, day.itertuples(), strict=True))])

    names = {
        "baseline": "基準（GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR だけ）",
        "readdir_default": "設定なし（GDAL の既定値）",
        "multirange_serial": "GDAL_HTTP_MULTIRANGE=SERIAL",
        "merge_ranges_no": "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES=NO",
        "vsi_cache": "VSI_CACHE=TRUE",
        "num_threads_all": "GDAL_NUM_THREADS=ALL_CPUS",
        "http2": "GDAL_HTTP_VERSION=2",
        "ingested_32k": "GDAL_INGESTED_BYTES_AT_OPEN=32768",
    }

    def setting_rows(df: pd.DataFrame) -> list[list[object]]:
        rows: list[list[object]] = []
        for label, g in df.groupby("label", sort=False):
            e = g["elapsed_s"]
            rows.append([names[str(label)], span(g["head"]), span(g["get"]), span(g["bytes"] / MB, ".1f"),
                         f"{e.median():.0f}（{e.min():.0f}〜{e.max():.0f}）"])
        return rows

    sh = ["設定", "HEAD", "GET", "転送量（MB）", "時間 中央値（範囲、秒）"]

    piv = pred[pred["compress"] != "NONE"].pivot_table(index=["band", "compress"], columns="predictor", values="bytes")
    band = {"red": "B04", "nir": "B08"}
    pr = [[band[b], c, f"{piv.loc[(b, c), 'NO'] / MB:.1f}", f"{piv.loc[(b, c), 'YES'] / MB:.1f}",
           f"−{(1 - piv.loc[(b, c), 'YES'] / piv.loc[(b, c), 'NO']) * 100:.1f}%"]
          for b in ("red", "nir") for c in ("LZW", "DEFLATE", "ZSTD")]
    cut = 1 - piv["YES"] / piv["NO"]

    step = {"open": "レイヤーを開く", "full": "全体表示（137 m/px）", "forest": "森林の範囲（47 m/px）",
            "zoom5km": "5 km四方（6 m/px）", "zoom5km_again": "同じ範囲をもう一度"}
    qp = {k: g.set_index("step") for k, g in qgis.groupby("kind")}
    qr: list[list[object]] = [[jp, *[f"{qp[k].loc[s, 'bytes'] / MB:.2f}（{qp[k].loc[s, 'get']}）"
                                      for k in ("stac_b04", "stac_b08", "gdalg")]] for s, jp in step.items()]
    qsum = {k: g["bytes"].sum() / MB for k, g in qp.items()}
    qr.append(["合計", *[f"{qsum[k]:.2f}（{qp[k]['get'].sum()}）" for k in ("stac_b04", "stac_b08", "gdalg")]])

    readers = list(dict.fromkeys(pq["reader"]))
    files = {"gdal_geotypes_NO.parquet": "GDAL（既定、USE_PARQUET_GEO_TYPES=NO）",
             "gdal_geotypes_YES.parquet": "GDAL（=YES）", "gdal_geotypes_ONLY.parquet": "GDAL（=ONLY）",
             "geopandas_1.1.0.parquet": "GeoPandas（schema_version 1.1.0）",
             "geopandas_2.0.0.parquet": "GeoPandas（schema_version 2.0.0）"}
    res = pq.set_index(["file", "reader"])["result"]
    t_pq = table(["書き方", *readers],
                 [[jp] + ["✓ 読めた" if res[(f, r)] == "ok" else "✗ 読めない" for r in readers]
                  for f, jp in files.items()], 99)

    stat_cols = ["maxdiff_mean", "maxdiff_min", "maxdiff_max", "maxdiff_count"]
    t_cross = table(["GDALと比べた経路", "件数", "mean・min・max・画素数の差の最大", "面積の差の最大（m²）"],
                    [[r["route"], r["matched"], f"{r[stat_cols].max():g}", f"{r['maxdiff_area_m2']:.1e}"]
                     for _, r in cross.iterrows()])

    worst = dn.loc[dn["dark"].idxmax()]
    v = {
        "chart": ndvi_chart(cmp_), "t_ndvi": t_ndvi, "t_minmax": t_minmax, "t_dn": t_dn, "t_dn1": t_dn1,
        "dn1_max": f"{(cmp_['new_mean_excl_dn1'] - cmp_['new_mean']).abs().max():.4f}", "t_net": t_net,
        "dmin": f"{diff.min():.2f}", "dmax": f"{diff.max():.2f}",
        "old_gb": f"{old_total / GB:.2f}", "new_gb": f"{new_total / GB:.2f}", "ratio": f"{old_total / new_total:.1f}",
        "new_mb": f"{day['bytes'].mean() / MB:.0f}",
        "bars": bars([("2023年: SAFE.zip 9個", old_total, f"{old_total / GB:.2f} GB", "s2"),
                      ("今回: COGの必要な部分", new_total, f"{new_total / GB:.2f} GB", "s1")]),
        "cogemu": f"{cmp_['cogemu_mean_diff'].abs().max():.0e}", "pydiff": f"{cmp_['py_vs_gdal_mean_diff'].abs().max():.0e}",
        "dn_n": f"{dn['bright'].sum():,}", "dn_bad": f"{dn['bright_mismatch'].sum():,}",
        "dark_date": worst["date"], "dark_band": worst["band"], "dark_n": f"{worst['dark']:,}",
        "dark_pct": f"{worst['dark'] / worst['pixels'] * 100:.2f}",
        "stac_items": stac["items_returned"], "stac_req": stac["requests"], "stac_mb": f"{stac['body_bytes_total'] / MB:.2f}",
        "t_sett": table(sh, setting_rows(sett)), "t_pair": table(sh, setting_rows(pair)),
        "t_pred": table(["バンド", "圧縮", "PREDICTORなし（MB）", "PREDICTORあり（MB）", "減った割合"], pr, 2),
        "cut_min": f"{cut.min() * 100:.0f}", "cut_max": f"{cut.max() * 100:.0f}",
        "t_qgis": table(["操作", "B04", "B08", "NDVI（.gdalg.json）"], qr), "q_b04": f"{qsum['stac_b04']:.1f}",
        "q_gdalg": f"{qsum['gdalg']:.0f}", "q_open": f"{qp['gdalg'].loc['open', 'bytes'] / MB:.0f}",
        "img": img, "t_pq": t_pq, "t_cross": t_cross,
    }
    page = (SETTINGS.results_dir.parent / "scripts/report_template.html").read_text()
    for k, val in v.items():
        assert f"{{{{{k}}}}}" in page, f"テンプレートに {k} がない"
        page = page.replace(f"{{{{{k}}}}}", str(val))
    assert "{{" not in page, "埋まっていない項目がある"
    return page


if __name__ == "__main__":
    out = R / "report.html"
    out.write_text(build())
    print(out, out.stat().st_size)
