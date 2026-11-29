"""EDA bo du lieu Sparkov bang PySpark.

    docker compose exec app python src/eda.py

Can chay src/prepare_data.py truoc (tao /data/parquet/sparkov).

Ket qua:
    reports/eda_summary.json      cac con so chinh
    reports/figures/eda_*.png     bieu do cho bao cao
"""
import json
import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

import plotstyle
from plotstyle import BLUE, INK2, ORANGE

DATA = "/data/parquet/sparkov"
FIG = Path("reports/figures")
FIG.mkdir(parents=True, exist_ok=True)

spark = (
    SparkSession.builder.appName("eda")
    .master("local[*]")
    .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "4g"))
    .config("spark.sql.shuffle.partitions", "24")
    .config("spark.ui.showConsoleProgress", "false")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("ERROR")


df = spark.read.parquet(DATA)  # tao boi src/prepare_data.py
df = (
    df.withColumn("hour", F.hour("ts"))
    .withColumn("dow", F.dayofweek("ts"))  # 1 = Chu nhat
    .withColumn("month", F.date_format("ts", "yyyy-MM"))
    .withColumn("age", F.floor(F.months_between("ts", "dob") / 12))
    .withColumn(
        "dist_km",
        6371.0
        * 2
        * F.asin(
            F.sqrt(
                F.pow(F.sin(F.radians(F.col("merch_lat") - F.col("lat")) / 2), 2)
                + F.cos(F.radians("lat")) * F.cos(F.radians("merch_lat")) * F.pow(F.sin(F.radians(F.col("merch_long") - F.col("long")) / 2), 2)
            )
        ),
    )
    .cache()
)

summary = {}

# 1. Quy mo, schema
summary["columns"] = [(f.name, f.dataType.simpleString()) for f in df.schema.fields if f.name not in ("split", "ts", "hour", "dow", "month", "age", "dist_km")]
per_split = df.groupBy("split").agg(F.count("*").alias("rows"), F.sum("is_fraud").alias("fraud"), F.min("ts").alias("from"), F.max("ts").alias("to")).collect()
summary["splits"] = {
    r["split"]: {"rows": r["rows"], "fraud": r["fraud"], "fraud_rate_pct": round(100 * r["fraud"] / r["rows"], 4), "from": str(r["from"]), "to": str(r["to"])}
    for r in per_split
}
total = df.count()
fraud = df.filter("is_fraud = 1").count()
summary["total"] = {"rows": total, "fraud": fraud, "fraud_rate_pct": round(100 * fraud / total, 4), "imbalance_ratio": round((total - fraud) / fraud, 1)}

# 2. Chat luong du lieu
raw_cols = [c for c, _ in summary["columns"]]
nulls = df.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in raw_cols]).first().asDict()
summary["nulls"] = {k: v for k, v in nulls.items() if v}
summary["duplicate_trans_num"] = total - df.select("trans_num").distinct().count()
summary["unparsed_timestamps"] = df.filter(F.col("ts").isNull()).count()

# 3. So thuc the
d = df.agg(
    F.countDistinct("cc_num").alias("cards"),
    F.countDistinct("merchant").alias("merchants"),
    F.countDistinct("category").alias("categories"),
    F.countDistinct("state").alias("states"),
    F.countDistinct("job").alias("jobs"),
).first()
summary["distinct"] = d.asDict()
cards_fraud = df.filter("is_fraud = 1").select("cc_num").distinct().count()
summary["distinct"]["cards_with_fraud"] = cards_fraud

# 4. So tien va khoang cach theo lop
amt = (
    df.groupBy("is_fraud")
    .agg(
        F.mean("amt").alias("mean"),
        F.expr("percentile_approx(amt, 0.5)").alias("median"),
        F.expr("percentile_approx(amt, 0.95)").alias("p95"),
        F.max("amt").alias("max"),
        F.mean("dist_km").alias("dist_mean_km"),
        F.expr("percentile_approx(dist_km, 0.5)").alias("dist_median_km"),
        F.mean("age").alias("age_mean"),
    )
    .orderBy("is_fraud")
    .toPandas()
)
summary["by_class"] = {int(r.is_fraud): {k: round(float(r[k]), 2) for k in amt.columns if k != "is_fraud"} for _, r in amt.iterrows()}

# 5. Giao dich moi the
per_card = df.groupBy("cc_num").agg(F.count("*").alias("n"), F.sum("is_fraud").alias("f"))
pc = per_card.agg(F.min("n"), F.expr("percentile_approx(n, 0.5)"), F.mean("n"), F.max("n")).first()
summary["tx_per_card"] = {"min": pc[0], "median": pc[1], "mean": round(pc[2], 1), "max": pc[3]}


def rate(col, name=None):
    key = F.col(col) if name is None else col.alias(name)
    name = name or col
    return (
        df.groupBy(key)
        .agg(F.count("*").alias("n"), F.sum("is_fraud").alias("fraud"), F.sum(F.when(F.col("is_fraud") == 1, F.col("amt"))).alias("fraud_amt"))
        .withColumn("rate_pct", 100 * F.col("fraud") / F.col("n"))
        .orderBy(name)
        .toPandas()
    )


by_hour, by_cat, by_dow, by_month, by_gender = rate("hour"), rate("category"), rate("dow"), rate("month"), rate("gender")
by_age = rate(F.when(F.col("age") < 25, "<25").when(F.col("age") < 35, "25-34").when(F.col("age") < 45, "35-44").when(F.col("age") < 55, "45-54").when(F.col("age") < 65, "55-64").otherwise("65+"), "age_group")
by_amt = rate(
    F.when(F.col("amt") < 10, "a.<10").when(F.col("amt") < 50, "b.10-50").when(F.col("amt") < 100, "c.50-100").when(F.col("amt") < 250, "d.100-250").when(F.col("amt") < 500, "e.250-500").when(F.col("amt") < 1000, "f.500-1000").otherwise("g.>=1000"),
    "amt_bin",
)

for name, t, key in [("by_hour", by_hour, "hour"), ("by_category", by_cat, "category"), ("by_dow", by_dow, "dow"), ("by_gender", by_gender, "gender"), ("by_age", by_age, "age_group"), ("by_amt_bin", by_amt, "amt_bin")]:
    summary[name] = {str(r[key]): {"n": int(r["n"]), "fraud": int(r["fraud"]), "rate_pct": round(float(r["rate_pct"]), 3)} for _, r in t.iterrows()}
night = by_hour[(by_hour.hour >= 22) | (by_hour.hour <= 3)]
summary["night_22h_03h"] = {"share_of_fraud_pct": round(100 * night.fraud.sum() / by_hour.fraud.sum(), 1), "share_of_all_tx_pct": round(100 * night.n.sum() / by_hour.n.sum(), 1)}
summary["by_month_range"] = {"months": len(by_month), "tx_min": int(by_month.n.min()), "tx_max": int(by_month.n.max()), "rate_min_pct": round(float(by_month.rate_pct.min()), 3), "rate_max_pct": round(float(by_month.rate_pct.max()), 3)}

# Mau so tien de ve histogram
sample = df.sampleBy("is_fraud", {0: 0.02, 1: 1.0}, seed=42).select("amt", "is_fraud", "dist_km").toPandas()

Path("reports/eda_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

# ---------------- Bieu do ----------------
# Mau co dinh theo doi tuong: hop le = xanh, gian lan = cam. Hai dai luong khac don vi
# (so giao dich va ty le gian lan) duoc ve thanh hai khung rieng, khong dung hai truc tung.
plotstyle.apply()
vn = plotstyle.vn


def save(fig, name):
    plotstyle.save(fig, FIG / name)


def share_hist(ax, col, bins):
    """Phan bo cua tung lop: ty le giao dich cua lop do roi vao moi khoang."""
    for cls, label, color in [(0, "Hợp lệ", BLUE), (1, "Gian lận", ORANGE)]:
        h, edges = np.histogram(sample.loc[sample.is_fraud == cls, col], bins=bins)
        share = 100 * h / h.sum()
        ax.stairs(share, edges, color=color, alpha=0.1, fill=True)
        ax.stairs(share, edges, color=color, linewidth=2, label=label)
    ax.set_ylabel("Tỷ lệ giao dịch của lớp (%)")
    ax.set_ylim(0, None)
    ax.legend()


# 1. Mat can bang lop, thang tuyen tinh de thay ro lop gian lan nho den muc nao
fig, ax = plt.subplots(figsize=(7, 2.2))
counts = [total - fraud, fraud]
ax.barh(["Hợp lệ", "Gian lận"], counts, height=0.45, color=[BLUE, ORANGE])
for i, v in enumerate(counts):
    ax.text(v, i, f"  {vn(v)} ({vn(100 * v / total, 2)}%)", va="center", color=INK2)
ax.invert_yaxis()
ax.set_xlim(0, total * 1.4)
plotstyle.hgrid(ax)
plotstyle.vn_ticks(ax.xaxis)
ax.set_xlabel("Số giao dịch")
ax.set_title(f"Phân bố nhãn: cứ {vn((total - fraud) / fraud)} giao dịch hợp lệ có 1 gian lận")
save(fig, "eda_01_class_balance.png")

# 2. Theo gio
fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
a1.bar(by_hour.hour, by_hour.n, width=0.6, color=BLUE)
a1.set_title("Số giao dịch theo giờ trong ngày")
plotstyle.vn_ticks(a1.yaxis)
a2.bar(by_hour.hour, by_hour.rate_pct, width=0.6, color=ORANGE)
a2.set_title("Tỷ lệ gian lận theo giờ trong ngày (%)")
plotstyle.vn_ticks(a2.yaxis, 1)
a2.set_xticks(range(24))
a2.set_xlabel("Giờ trong ngày")
save(fig, "eda_02_by_hour.png")

# 3. Theo nhom hang
c = by_cat.sort_values("rate_pct")
fig, ax = plt.subplots(figsize=(7, 4.4))
ax.barh(c.category, c.rate_pct, height=0.55, color=ORANGE)
for y, v in enumerate(c.rate_pct):
    ax.text(v, y, f" {vn(v, 2)}", va="center", fontsize=8, color=INK2)
plotstyle.hgrid(ax)
plotstyle.vn_ticks(ax.xaxis, 1)
ax.set_xlabel("Tỷ lệ gian lận (%)")
ax.set_title("Tỷ lệ gian lận theo nhóm hàng")
save(fig, "eda_03_by_category.png")

# 4. So tien: thang log, cac khoang deu nhau tren thang log
fig, ax = plt.subplots(figsize=(7, 3.8))
share_hist(ax, "amt", np.logspace(0, np.log10(30000), 37))
ax.set_xscale("log")
plotstyle.vn_ticks(ax.xaxis)
ax.set_xlabel("Số tiền giao dịch (USD, thang log)")
ax.set_title("Phân bố số tiền theo lớp")
save(fig, "eda_04_amount.png")

# 5. Theo thang
fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 5.2), sharex=True)
a1.bar(by_month.month, by_month.n, width=0.6, color=BLUE)
a1.set_title("Số giao dịch theo tháng")
plotstyle.vn_ticks(a1.yaxis)
a2.plot(by_month.month, by_month.rate_pct, color=ORANGE, marker="o", markersize=6, markeredgecolor="white", markeredgewidth=1.5)
a2.set_title("Tỷ lệ gian lận theo tháng (%)")
a2.set_ylim(0, None)
plotstyle.vn_ticks(a2.yaxis, 1)
a2.tick_params(axis="x", rotation=90, labelsize=7)
save(fig, "eda_05_by_month.png")

# 6. Theo nhom tuoi
order = ["<25", "25-34", "35-44", "45-54", "55-64", "65+"]
a = by_age.set_index("age_group").loc[order]
fig, ax = plt.subplots(figsize=(6, 3.4))
ax.bar(a.index, a.rate_pct, width=0.45, color=ORANGE)
plotstyle.vn_ticks(ax.yaxis, 1)
ax.set_xlabel("Nhóm tuổi")
ax.set_title("Tỷ lệ gian lận theo nhóm tuổi (%)")
save(fig, "eda_06_by_age.png")

# 7. Khoang cach khach hang - cua hang
fig, ax = plt.subplots(figsize=(6.5, 3.6))
share_hist(ax, "dist_km", np.linspace(0, 160, 41))
ax.set_xlabel("Khoảng cách khách hàng – cửa hàng (km)")
ax.set_title("Khoảng cách theo lớp: hai phân bố gần như trùng nhau")
save(fig, "eda_07_distance.png")


print(json.dumps({k: summary[k] for k in ["splits", "total", "nulls", "duplicate_trans_num", "unparsed_timestamps", "distinct", "by_class", "tx_per_card", "night_22h_03h", "by_month_range", "by_category", "by_hour", "by_amt_bin", "by_age", "by_gender", "by_dow"]}, indent=1, ensure_ascii=False, default=str))
print("columns:", summary["columns"])
spark.stop()
