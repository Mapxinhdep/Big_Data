"""Phan tich loi cua mo hinh chinh (XGBoost, 37 dac trung) tren tap test.

    docker compose exec app python src/analyze_errors.py

- Gia tri tien gian lan chan duoc / bo sot; tien cua giao dich hop le bi canh bao nham.
- Recall theo khoang so tien, nhom hang, ban ngay / ban dem; dac diem cua giao dich bi bo sot so voi giao dich bat duoc.
- Precision, Recall, PR-AUC theo tung thang cua tap test (do on dinh theo thoi gian).
Ket qua: reports/error_analysis.json, reports/figures/err_01_recall.png, err_02_monthly.png
"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import average_precision_score

import plotstyle
from common import FEATURE_SETS, FEATURES, MODELS, PARQUET, RESULTS
from plotstyle import BLUE, INK2, ORANGE, vn, vn_ticks

FIG = RESULTS.parent / "figures"
BINS = [0, 10, 50, 100, 250, 500, 1000, np.inf]
BIN_LABELS = ["< 10", "10–50", "50–100", "100–250", "250–500", "500–1.000", "≥ 1.000"]


def rate(num, den):
    return float(num / den) if den else None


def group_stats(df, key):
    g = df.groupby(key, observed=True)
    out = pd.DataFrame({
        "giao_dich": g.size(),
        "gian_lan": g["is_fraud"].sum(),
        "bat_duoc": g["tp"].sum(),
        "bo_sot": g["fn"].sum(),
        "canh_bao_sai": g["fp"].sum(),
    })
    out["recall"] = out["bat_duoc"] / out["gian_lan"].replace(0, np.nan)
    return out


def profile(d):
    return {
        "so_giao_dich": int(len(d)),
        "so_tien_trung_vi": round(float(d["amt"].median()), 2),
        "ty_le_ban_dem_pct": round(100 * float(d["is_night"].mean()), 1),
        "giao_dich_1h_truoc_trung_binh": round(float(d["cnt_1h"].mean()), 2),
        "tong_tien_24h_truoc_trung_vi": round(float(d["amt_sum_24h"].median()), 2),
        "so_tien_chia_trung_binh_30_ngay_trung_vi": round(float(d["amt_ratio_mean_30d"].median()), 2),
        "nhom_hang_nhieu_nhat": d["category"].value_counts().head(3).to_dict(),
    }


def main() -> None:
    plotstyle.apply()
    feats = pd.read_parquet(FEATURES, filters=[("part", "==", "test")])
    raw = pd.read_parquet(PARQUET, columns=["trans_num", "amt", "category", "ts"], filters=[("split", "==", "test")])
    df = feats.drop(columns=["ts"]).merge(raw, on="trans_num", how="inner")
    assert len(df) == len(feats), "ghep du lieu bi thieu dong"

    model = xgb.XGBClassifier()
    model.load_model(str(MODELS / "xgboost_full.json"))
    thr = json.loads((MODELS / "model_meta.json").read_text())["thresholds"]["xgboost_full"]
    df["score"] = model.predict_proba(df[FEATURE_SETS["full"]].to_numpy(dtype=np.float32))[:, 1]
    df["alert"] = (df["score"] >= thr).astype(int)
    df["tp"] = ((df.alert == 1) & (df.is_fraud == 1)).astype(int)
    df["fp"] = ((df.alert == 1) & (df.is_fraud == 0)).astype(int)
    df["fn"] = ((df.alert == 0) & (df.is_fraud == 1)).astype(int)

    fraud = df[df.is_fraud == 1]
    res = {
        "threshold": thr,
        "test_rows": int(len(df)), "fraud": int(len(fraud)),
        "tp": int(df.tp.sum()), "fp": int(df.fp.sum()), "fn": int(df.fn.sum()),
        "fraud_amount_total": round(float(fraud.amt.sum()), 2),
        "fraud_amount_caught": round(float(df.loc[df.tp == 1, "amt"].sum()), 2),
        "fraud_amount_missed": round(float(df.loc[df.fn == 1, "amt"].sum()), 2),
        "legit_amount_alerted": round(float(df.loc[df.fp == 1, "amt"].sum()), 2),
    }
    res["fraud_amount_caught_pct"] = round(100 * res["fraud_amount_caught"] / res["fraud_amount_total"], 2)
    res["recall_count_pct"] = round(100 * res["tp"] / res["fraud"], 2)

    df["amt_bin"] = pd.cut(df["amt"], BINS, right=False, labels=BIN_LABELS)
    by_amt = group_stats(df, "amt_bin")
    by_cat = group_stats(df, "category").sort_values("recall")
    df["khung_gio"] = np.where(df["is_night"] == 1, "22h–3h", "4h–21h")
    by_time = group_stats(df, "khung_gio")
    df["thang"] = pd.to_datetime(df["ts"]).dt.strftime("%m/%Y")
    by_month = group_stats(df, "thang")
    by_month["precision"] = by_month["bat_duoc"] / (by_month["bat_duoc"] + by_month["canh_bao_sai"])
    by_month["pr_auc"] = df.groupby("thang").apply(lambda d: average_precision_score(d.is_fraud, d.score))
    by_month = by_month.loc[sorted(by_month.index, key=lambda s: (s[3:], s[:2]))]

    def to_dict(t):
        return {str(k): {c: (round(float(v), 4) if isinstance(v, (float, np.floating)) else int(v)) for c, v in row.items() if pd.notna(v)}
                for k, row in t.iterrows()}

    res["by_amount"], res["by_category"], res["by_time"], res["by_month"] = to_dict(by_amt), to_dict(by_cat), to_dict(by_time), to_dict(by_month)
    res["profile_missed_fraud"] = profile(df[df.fn == 1])
    res["profile_caught_fraud"] = profile(df[df.tp == 1])
    res["profile_false_alarm"] = profile(df[df.fp == 1])
    (RESULTS.parent / "error_analysis.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- Hinh 1: recall theo khoang so tien va theo nhom hang ----
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.4), gridspec_kw={"width_ratios": [1, 1.25]})
    t = by_amt[by_amt.gian_lan > 0]
    a1.barh(t.index.astype(str), 100 * t.recall, height=0.55, color=BLUE)
    for yy, (r, n) in enumerate(zip(t.recall, t.gian_lan)):
        a1.text(100 * r, yy, f" {vn(100 * r, 1)}% ({vn(n)})", va="center", fontsize=8, color=INK2)
    a1.invert_yaxis()
    a1.set_xlim(0, 125)
    a1.set_xlabel("Recall (%)")
    a1.set_title("Theo khoảng số tiền (USD)")
    t = by_cat[by_cat.gian_lan > 0]
    a2.barh(t.index, 100 * t.recall, height=0.55, color=BLUE)
    for yy, (r, n) in enumerate(zip(t.recall, t.gian_lan)):
        a2.text(100 * r, yy, f" {vn(100 * r, 1)}% ({vn(n)})", va="center", fontsize=8, color=INK2)
    a2.set_xlim(0, 125)
    a2.set_xlabel("Recall (%)")
    a2.set_title("Theo nhóm hàng")
    for ax in (a1, a2):
        plotstyle.hgrid(ax)
        ax.set_xticks(range(0, 101, 20))  # chua cho de ghi so ben phai, nhung truc chi den 100%
    fig.suptitle("Tỷ lệ gian lận được phát hiện trên tập test (trong ngoặc: số giao dịch gian lận)", x=0.01, ha="left", fontsize=11, fontweight="bold")
    plotstyle.save(fig, FIG / "err_01_recall.png")

    # ---- Hinh 2: theo thang (hai khung, khong dung hai truc tung) ----
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 5), sharex=True, gridspec_kw={"height_ratios": [1, 1.4]})
    x = np.arange(len(by_month))
    a1.bar(x, by_month.gian_lan, width=0.5, color=ORANGE)
    a1.set_title("Số giao dịch gian lận mỗi tháng")
    vn_ticks(a1.yaxis)
    for col, label, color in (("precision", "Precision", BLUE), ("recall", "Recall", ORANGE)):
        a2.plot(x, 100 * by_month[col], marker="o", markersize=6, markeredgecolor="white", markeredgewidth=1.5, color=color, label=label)
    a2.set_ylim(70, 102)
    a2.set_ylabel("%")
    a2.set_title("Precision và Recall theo tháng")
    a2.legend(loc="lower left", ncol=2)
    a2.set_xticks(x, by_month.index)
    plotstyle.save(fig, FIG / "err_02_monthly.png")

    print(json.dumps({k: v for k, v in res.items() if not k.startswith("by_")}, indent=1, ensure_ascii=False))
    pd.set_option("display.width", 200)
    for name, t in (("THEO SO TIEN", by_amt), ("THEO KHUNG GIO", by_time), ("THEO THANG", by_month), ("THEO NHOM HANG", by_cat)):
        print("\n" + name)
        print(t.round(4).to_string())


if __name__ == "__main__":
    main()
