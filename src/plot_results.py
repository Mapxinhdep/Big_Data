"""Tong hop ket qua huan luyen thanh bang CSV va bieu do.

    docker compose exec app python src/plot_results.py

Doc reports/results/*.json va /data/results/scores/*.npy (tao boi train_local.py, train_spark.py).
"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from sklearn.metrics import precision_recall_curve

import plotstyle
from common import BEHAVIOR_FEATURES, FEATURE_SET_LABELS, RESULTS, SCORES
from plotstyle import BLUE, INK, INK2, ORANGE, SEQ_BLUE, SERIES, vn, vn_ticks

FIG = RESULTS.parent / "figures"
ORDER = ["Isolation Forest", "Logistic Regression (Spark)", "Random Forest (Spark)", "GBT (Spark)", "LightGBM", "XGBoost"]
METRICS = ["pr_auc", "roc_auc", "precision", "recall", "f1", "recall_at_p90", "accuracy"]
MODEL_COLOR = dict(zip(ORDER, SERIES))  # moi mo hinh mot mau co dinh trong moi bieu do


def short(names):
    return [n.replace(" (Spark)", "\n(Spark)").replace("Isolation Forest", "Isolation\nForest").replace("Logistic Regression", "Logistic\nRegression") for n in names]


def main() -> None:
    plotstyle.apply()
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RESULTS.glob("*.json"))]
    df = pd.DataFrame([{k: v for k, v in r.items() if k != "importance_gain"} for r in recs])
    y = np.load(SCORES / "y_test.npy")

    # ---- Bang so sanh mo hinh ----
    m = df[df.group == "models"].copy()
    m["order"] = m.model.map({n: i for i, n in enumerate(ORDER)})
    m = m.sort_values(["order", "feature_set"])
    cols = ["model", "feature_set"] + METRICS + ["threshold", "tp", "fp", "fn", "tn", "train_seconds"]
    m[cols].round(4).to_csv(RESULTS.parent / "results_models.csv", index=False, encoding="utf-8-sig")
    present = [n for n in ORDER if n in set(m.model)]

    pivot = m.pivot(index="model", columns="feature_set", values="pr_auc").loc[present]
    ablation = pivot.assign(gain=pivot["full"] - pivot["base"])
    ablation.round(4).to_csv(RESULTS.parent / "results_ablation.csv", encoding="utf-8-sig")

    # ---- Bang xu ly mat can bang ----
    imb = df[df.group == "imbalance"]
    if len(imb):
        imb[["model"] + METRICS + ["train_rows", "train_pos", "train_seconds"]].round(4).to_csv(RESULTS.parent / "results_imbalance.csv", index=False, encoding="utf-8-sig")

    x = np.arange(len(present))

    # ---- Hinh 1: PR-AUC, co ban so voi day du (chi ghi so tren cot "day du", so con lai nam trong bang) ----
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for off, fs, color in [(-0.19, "base", BLUE), (0.19, "full", ORANGE)]:
        ax.bar(x + off, pivot[fs], 0.34, color=color, label=FEATURE_SET_LABELS[fs])
    for px, v in zip(x + 0.19, pivot["full"]):
        ax.text(px, v + 0.012, vn(v, 3), ha="center", fontsize=8, color=INK2)
    ax.set_xticks(x, short(present))
    ax.set_ylim(0, 1.12)
    vn_ticks(ax.yaxis, 1)
    ax.set_title("PR-AUC trên tập test theo mô hình và bộ đặc trưng")
    ax.legend(loc="upper left", ncol=2)
    plotstyle.save(fig, FIG / "model_01_pr_auc.png")

    # ---- Hinh 2: Precision / Recall / F1 voi dac trung day du ----
    full = m[m.feature_set == "full"].set_index("model").loc[present]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for i, (col, label) in enumerate([("precision", "Precision"), ("recall", "Recall"), ("f1", "F1")]):
        ax.bar(x + (i - 1) * 0.26, full[col], 0.23, label=label, color=SERIES[i])
    ax.set_xticks(x, short(present))
    ax.set_ylim(0, 1.12)
    vn_ticks(ax.yaxis, 1)
    ax.set_title("Precision, Recall, F1 trên tập test (đặc trưng cơ bản + hành vi)")
    ax.legend(ncol=3, loc="upper left")
    plotstyle.save(fig, FIG / "model_02_prf.png")

    # ---- Hinh 3: duong cong PR, mot chu giai chung cho ca hai khung ----
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, fs in zip(axes, ["base", "full"]):
        for name in present:
            s = np.load(SCORES / f"models__{name}__{fs}.npy".replace(" ", "_"))
            p, r, _ = precision_recall_curve(y, s)
            ax.plot(r, p, color=MODEL_COLOR[name], linewidth=1.8, label=name)
        ax.set_xlabel("Recall")
        ax.set_title(f"Đặc trưng: {FEATURE_SET_LABELS[fs].lower()}")
        ax.grid(axis="x", visible=True)
        vn_ticks(ax.xaxis, 1)
        vn_ticks(ax.yaxis, 1)
    axes[0].set_ylabel("Precision")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=6, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    fig.suptitle("Đường cong Precision–Recall trên tập test", x=0.01, ha="left", fontsize=11, fontweight="bold")
    plotstyle.save(fig, FIG / "model_03_pr_curves.png")

    # ---- Hinh 4: do quan trong dac trung (LightGBM day du) ----
    imp = next((r["importance_gain"] for r in recs if r["group"] == "models" and r["model"] == "LightGBM" and r["feature_set"] == "full"), None)
    if imp:
        top = pd.Series(imp).head(15)[::-1]
        top = 100 * top / sum(imp.values())
        fig, ax = plt.subplots(figsize=(7, 4.6))
        ax.barh(top.index, top.values, height=0.55, color=[ORANGE if f in BEHAVIOR_FEATURES else BLUE for f in top.index])
        for yy, v in enumerate(top.values):
            ax.text(v, yy, f" {vn(v, 1)}", va="center", fontsize=8, color=INK2)
        plotstyle.hgrid(ax)
        ax.set_xlabel("Tỷ trọng gain (%)")
        ax.set_title("15 đặc trưng quan trọng nhất của LightGBM")
        ax.legend(handles=[Patch(color=BLUE, label="Đặc trưng cơ bản"), Patch(color=ORANGE, label="Đặc trưng hành vi")], loc="lower right")
        plotstyle.save(fig, FIG / "model_04_importance.png")
        share = 100 * sum(v for k, v in imp.items() if k in BEHAVIOR_FEATURES) / sum(imp.values())
        print(f"Dac trung hanh vi chiem {share:.1f}% tong gain cua LightGBM")

    # ---- Hinh 5: ma tran nham lan cua mo hinh tot nhat (mau theo thang log vi cac o chenh nhau nhieu bac) ----
    best = full.sort_values("pr_auc").iloc[-1]
    cm = np.array([[best.tn, best.fp], [best.fn, best.tp]], dtype=int)
    fig, ax = plt.subplots(figsize=(4.6, 3.8))
    shade = np.log10(cm + 1)
    ax.imshow(shade, cmap=SEQ_BLUE, vmin=0, vmax=shade.max())
    ax.grid(False)
    for side in ("bottom", "left"):
        ax.spines[side].set_visible(False)
    ax.set_xticks([0, 1], ["Hợp lệ", "Gian lận"])
    ax.set_yticks([0, 1], ["Hợp lệ", "Gian lận"])
    ax.set_xlabel("Dự đoán")
    ax.set_ylabel("Thực tế")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, vn(cm[i, j]), ha="center", va="center", color="white" if shade[i, j] > 0.55 * shade.max() else INK, fontsize=12)
    ax.set_title(f"Ma trận nhầm lẫn: {best.name}")
    plotstyle.save(fig, FIG / "model_05_confusion.png")

    # ---- Hinh 6: xu ly mat can bang. Dung diem thay cho cot de phong to duoc truc ma khong lam sai lech do dai ----
    if len(imb):
        im = imb.iloc[::-1]
        fig, ax = plt.subplots(figsize=(7, 3))
        for col, label, color in [("pr_auc", "PR-AUC", BLUE), ("f1", "F1", ORANGE)]:
            ax.plot(im[col], im.model, "o", color=color, markersize=9, markeredgecolor="white", markeredgewidth=1.5, label=label)
        ax.set_xlim(0.92, 0.985)
        ax.margins(y=0.25)
        plotstyle.hgrid(ax)
        ax.grid(axis="y", visible=True)
        vn_ticks(ax.xaxis, 2)
        ax.set_title("Các cách xử lý mất cân bằng (LightGBM, đủ đặc trưng): chênh lệch rất nhỏ")
        ax.legend(loc="lower left", ncol=2)
        plotstyle.save(fig, FIG / "model_06_imbalance.png")

    pd.set_option("display.width", 200)
    print(m[["model", "feature_set", "pr_auc", "roc_auc", "precision", "recall", "f1", "recall_at_p90", "accuracy", "tp", "fp", "fn", "train_seconds"]].round(4).to_string(index=False))
    print()
    print(ablation.round(4).to_string())
    if len(imb):
        print()
        print(imb[["model", "pr_auc", "precision", "recall", "f1", "recall_at_p90", "train_rows", "train_pos"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
