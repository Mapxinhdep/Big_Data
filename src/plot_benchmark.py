"""Tong hop ket qua benchmark thanh bang CSV va bieu do.

    docker compose exec app python src/plot_benchmark.py

Doc reports/benchmark/*.json (tao boi src/benchmark.py).
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import plotstyle
from plotstyle import INK2, SERIES, vn, vn_ticks

SRC = Path("reports/benchmark")
FIG = Path("reports/figures")
TAGS = {"baseline": "Trước tối ưu", "optimized": "Sau tối ưu"}


def grouped(ax, table, title, ylabel, label_tag=None):
    """Cot nhom theo toc do; moi cau hinh mot mau. Chi ghi so tren cau hinh label_tag."""
    tags = [t for t in TAGS if t in table.columns]
    x = np.arange(len(table))
    width = 0.34
    for i, tag in enumerate(tags):
        pos = x + (i - (len(tags) - 1) / 2) * (width + 0.04)
        ax.bar(pos, table[tag], width, color=SERIES[i], label=TAGS[tag])
        if tag == label_tag:
            for px, v in zip(pos, table[tag]):
                ax.text(px, v, vn(v), ha="center", va="bottom", fontsize=8, color=INK2)
    ax.set_xticks(x, table.index)
    ax.set_xlabel("Tốc độ gửi (giao dịch/giây)")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.set_ylim(0, 1.12 * float(table[tags].max().max()))
    vn_ticks(ax.yaxis)


def main() -> None:
    plotstyle.apply()
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SRC.glob("*.json"))]
    rate = [r for r in recs if r["label"] != "drain"]
    drain = {r["tag"]: r for r in recs if r["label"] == "drain"}

    df = pd.DataFrame([{
        "tag": r["tag"], "label": r["label"], "target_rate": r["target_rate"], "rows": r["rows"],
        "input_rate": r["input_rate"], "output_rate": r["output_rate"],
        "latency_p50_ms": r["latency_ms"]["p50"], "latency_p95_ms": r["latency_ms"]["p95"], "latency_p99_ms": r["latency_ms"]["p99"],
        "alert_latency_p50_ms": r["alert_latency_ms"]["p50"], "alert_latency_p95_ms": r["alert_latency_ms"]["p95"],
        "batch_ms_mean": r["batch_ms_mean"], "batch_rows_mean": r["batch_rows_mean"],
        # do tre cuoi dot cao hon han dau dot nghia la job khong theo kip toc do gui
        "latency_p50_first_third_ms": r["latency_p50_first_third"], "latency_p50_last_third_ms": r["latency_p50_last_third"],
        "duplicates": r["duplicates"],
    } for r in rate])
    df["order"] = df.target_rate.replace(0, 10**9)
    df = df.sort_values(["order", "tag"]).drop(columns="order")
    df["capacity_per_s"] = df.tag.map(lambda t: drain.get(t, {}).get("capacity_per_s_steady"))
    df.round(1).to_csv("reports/benchmark.csv", index=False, encoding="utf-8-sig")

    df["x"] = df.target_rate.map(lambda r: vn(r) if r else "Tối đa")
    # Bieu do chi gom cac toc do co dinh. O che do "toi da" toc do gui thuc te cua hai cau hinh khac nhau
    # (producer va job tranh CPU tren cung 1 may) nen khong so sanh truc tiep duoc; so lieu do nam trong bang CSV.
    fixed = df[df.target_rate > 0]
    order = list(dict.fromkeys(fixed.x))

    def pivot(col):
        return fixed.pivot(index="x", columns="tag", values=col).loc[order]

    label_tag = "optimized" if "optimized" in set(df.tag) else "baseline"
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    grouped(axes[0], pivot("latency_p50_ms"), "Độ trễ trung vị (ms)", "ms", label_tag)
    grouped(axes[1], pivot("latency_p95_ms"), "Độ trễ p95 (ms)", "", label_tag)  # goi sau: dat gioi han truc chung theo p95
    axes[1].legend(loc="upper left", ncol=2)
    fig.suptitle("Độ trễ từ lúc gửi đến lúc chấm điểm xong, theo tốc độ gửi", x=0.01, ha="left", fontsize=11, fontweight="bold")
    plotstyle.save(fig, FIG / "bench_01_latency.png")

    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    grouped(ax, pivot("batch_ms_mean"), "Thời gian xử lý trung bình mỗi micro-batch (ms)", "ms", label_tag)
    ax.legend(loc="upper left")
    plotstyle.save(fig, FIG / "bench_02_batch_time.png")

    pd.set_option("display.width", 250)
    print(df[["tag", "x", "input_rate", "output_rate", "latency_p50_ms", "latency_p95_ms", "latency_p99_ms", "alert_latency_p50_ms", "alert_latency_p95_ms",
              "batch_ms_mean", "latency_p50_first_third_ms", "latency_p50_last_third_ms"]].round(0).to_string(index=False))
    for tag, r in drain.items():
        print(f"{tag}: nang luc toi da {r['capacity_per_s_steady']:,} giao dich/giay (xu ly {r['rows']:,} giao dich ton trong {r['seconds']}s)")
    plot_scaling(drain)


def _line(ax, x, y, labels, title, xlabel, ylabel, xticks=None):
    ax.plot(x, y, color=SERIES[0], marker="o", markersize=7, markeredgecolor="white", markeredgewidth=1.5)
    for xi, yi, lab in zip(x, y, labels):
        ax.annotate(lab, (xi, yi), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, color=INK2)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.2 * max(y))
    if xticks is not None:
        ax.set_xticks(xticks)
    vn_ticks(ax.yaxis)


def _spread(values, gap):
    """Vi tri nhan o cuoi duong: giu thu tu, cach nhau it nhat `gap` (don vi du lieu) de khong chong chu."""
    order = np.argsort(values)
    pos = np.array(values, dtype=float)
    for a, b in zip(order[:-1], order[1:]):
        pos[b] = max(pos[b], pos[a] + gap)
    return pos


def plot_scaling(drain: dict) -> None:
    """Thi nghiem mo rong (src/scale_test.py): kich thuoc du lieu, so luong CPU.

    Khung trai: thoi gian tao dac trung theo kich thuoc du lieu (12 luong). Khung phai: he so tang toc so voi 2 luong
    cua tung thi nghiem (cung mot thang do, khong dung hai truc tung), kem duong tang ti le voi so luong.
    """
    path = Path("reports/scaling/batch.jsonl")
    cores_tags = {int(t[5:]): r for t, r in drain.items() if t.startswith("cores") and t[5:].isdigit()}
    if not path.exists() or not cores_tags:
        return
    raw = pd.DataFrame([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()])
    for col in ("shuffle_write_mb", "spill_disk_mb", "io_stall_pct"):  # cac lan do cu chua co cac chi so nay
        if col not in raw:
            raw[col] = np.nan
    # Moi cau hinh co the do nhieu lan (may dung chung nen thoi gian dao dong): lay trung vi, giu ca min/max va so lan do
    b = raw.groupby(["copies", "cores", "partitions"], as_index=False).agg(
        rows=("rows", "first"), seconds=("seconds", "median"), smin=("seconds", "min"), smax=("seconds", "max"), runs=("seconds", "size"),
        shuffle=("shuffle_write_mb", "median"), spill=("spill_disk_mb", "median"), io=("io_stall_pct", "median"))
    b["rows_per_s"] = (b.rows / b.seconds).round().astype(int)
    size = b[b.cores == 12].sort_values("copies")
    by_cores = {k: t.sort_values("cores") for k, t in b.groupby("copies") if t.cores.nunique() > 1}
    s = pd.DataFrame([{"cores": c, "capacity_per_s": r["capacity_per_s_steady"], "seconds": r["seconds"], "batch_ms": r["batch_ms_mean"]}
                      for c, r in sorted(cores_tags.items())])

    def batch_row(name, cfg, r):
        return {"thi_nghiem": name, "cau_hinh": cfg, "partition": r.partitions, "so_dong": r.rows, "giay": r.seconds,
                "dong_moi_giay": r.rows_per_s, "so_lan_do": r.runs, "giay_min": r.smin, "giay_max": r.smax,
                "tron_mb": r.shuffle, "tran_dia_mb": r.spill, "cho_dia_pct": r.io}

    rows = [batch_row("tao dac trung theo lo, 12 nhan", f"x{r.copies}", r) for r in size.itertuples()]
    for k, t in by_cores.items():
        rows += [batch_row(f"tao dac trung theo lo, du lieu x{k}", f"{r.cores} nhan", r) for r in t.itertuples()]
    # luong: giay = tong thoi gian xu ly ca tap test (ke ca batch dau); dong_moi_giay = nang luc on dinh (bo batch dau, xem benchmark.py)
    rows += [{"thi_nghiem": "luong streaming, nang luc toi da", "cau_hinh": f"{r.cores} nhan", "partition": None, "so_dong": 555719,
              "giay": r.seconds, "dong_moi_giay": r.capacity_per_s, "batch_ms": round(r.batch_ms)} for r in s.itertuples()]
    pd.DataFrame(rows).to_csv("reports/scaling.csv", index=False, encoding="utf-8-sig")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 4.3), gridspec_kw={"width_ratios": [1, 1.2]})
    xm = size.rows.to_numpy() / 1e6
    # duong tham chieu: neu thoi gian tang ti le thuan voi du lieu, tinh tu lan do x1
    slope = size.seconds.iloc[0] / xm[0]
    a1.plot([0, xm.max()], [0, slope * xm.max()], color=plotstyle.MUTED, linewidth=1.2, linestyle=(0, (4, 3)))
    xa = 0.62 * xm.max()
    a1.annotate("nếu tăng tỉ lệ thuận\nvới dữ liệu (từ ×1)", (xa, slope * xa), xytext=(8, -8), textcoords="offset points",
                ha="left", va="top", fontsize=8, color=INK2)
    _line(a1, xm, size.seconds, [f"{vn(v, 1)} s" for v in size.seconds],
          "Thời gian tạo đặc trưng theo kích thước dữ liệu\n(12 luồng CPU)", "Số giao dịch (triệu)", "Thời gian (giây)")
    a1.set_xlim(0, 1.08 * xm.max())
    a1.set_xticks(np.arange(0, 1.08 * xm.max(), 5))
    vn_ticks(a1.xaxis)

    series = [(f"Tạo đặc trưng, {vn(t.rows.iloc[0] / 1e6, 2)} triệu giao dịch", t.cores.to_numpy(), t.seconds.iloc[0] / t.seconds.to_numpy())
              for k, t in by_cores.items()]
    series.append(("Streaming, năng lực tối đa", s.cores.to_numpy(), s.capacity_per_s.to_numpy() / s.capacity_per_s.iloc[0]))
    top = max(s.cores.max(), max(c.max() for _, c, _ in series))
    ymax = max(2.0, 1.25 * max(y.max() for _, _, y in series))
    # muc tang ly tuong (6 lan o 12 luong) nam ngoai khung; chi ve duong "bang 2 luong" de thay cau hinh nao cham di
    a2.axhline(1, color=plotstyle.AXIS, linewidth=1)
    a2.annotate("bằng 2 luồng", (9.0, 1), xytext=(0, 3), textcoords="offset points", fontsize=8, color=INK2, va="bottom")
    a2.vlines(6, 0, ymax, color=plotstyle.AXIS, linewidth=1, linestyle=":")
    a2.annotate("6 nhân vật lý", (6, ymax), xytext=(4, -3), textcoords="offset points", fontsize=8, color=INK2, va="top")
    ends = []
    for i, (label, x, y) in enumerate(series):
        a2.plot(x, y, color=SERIES[i], marker="osD"[i % 3], markersize=7, markeredgecolor="white", markeredgewidth=1.5, label=label)
        ends.append(y[-1])
    for (label, x, y), pos in zip(series, _spread(ends, 0.045 * ymax)):
        a2.annotate(f"{vn(y[-1], 2)} lần", (x[-1], pos), xytext=(7, 0), textcoords="offset points", va="center", fontsize=8, color=INK2)
    a2.set_xticks(sorted(set(np.concatenate([x for _, x, _ in series]))))
    a2.set_xlim(1.5, top + 1.9)
    a2.set_ylim(0, ymax)
    a2.set_yticks(np.arange(0, ymax + 1e-9, 0.5))
    a2.set_title("Hệ số tăng tốc so với khi dùng 2 luồng CPU\n(nếu tăng tỉ lệ với số luồng: 6 lần ở 12 luồng)")
    a2.set_xlabel("Số luồng CPU Spark dùng")
    a2.set_ylabel("Số lần nhanh hơn")
    vn_ticks(a2.yaxis, 1)
    a2.legend(loc="lower right")
    plotstyle.save(fig, FIG / "bench_03_scaling.png")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
