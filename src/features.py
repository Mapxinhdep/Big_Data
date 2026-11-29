"""Tao dac trung (offline, bang Spark) va chia train / val / test theo thoi gian.

    docker compose exec app python src/features.py

Dac trung hanh vi cua moi giao dich chi dung cac giao dich TRUOC do cua cung the
(cua so ket thuc truoc thoi diem giao dich 1 giay), nen khong ro ri thong tin tuong lai
va tinh lai duoc y het trong luong streaming. Nhan is_fraud cua qua khu KHONG duoc dung.
"""
import sys

from pyspark.sql import Window
from pyspark.sql import functions as F

from common import BASE_FEATURES, BEHAVIOR_FEATURES, CATEGORIES, FEATURES, PARQUET, VAL_START, spark_session

H1, D1, D7, D30 = 3600, 86400, 7 * 86400, 30 * 86400


def add_features(df):
    """df can cac cot goc cua Sparkov + ts (timestamp), dob (date)."""
    return add_behavior_features(add_base_features(df))


def add_base_features(df):
    """Dac trung co ban: khong can trang thai, dung chung cho ca offline va streaming."""
    hour = F.hour("ts")
    df = (
        df.withColumn("hour", hour)
        .withColumn("dow", F.dayofweek("ts"))
        .withColumn("is_night", ((hour >= 22) | (hour <= 3)).cast("int"))
        .withColumn("log_amt", F.log1p("amt"))
        .withColumn("age", F.floor(F.months_between("ts", "dob") / 12).cast("int"))
        .withColumn("gender_m", (F.col("gender") == "M").cast("int"))
        .withColumn("log_city_pop", F.log1p("city_pop"))
        .withColumn(
            "dist_km",
            6371.0 * 2 * F.asin(F.sqrt(
                F.pow(F.sin(F.radians(F.col("merch_lat") - F.col("lat")) / 2), 2)
                + F.cos(F.radians("lat")) * F.cos(F.radians("merch_lat")) * F.pow(F.sin(F.radians(F.col("merch_long") - F.col("long")) / 2), 2)
            )),
        )
    )
    for c in CATEGORIES:
        df = df.withColumn(f"cat_{c}", (F.col("category") == c).cast("int"))
    return df


def add_behavior_features(df):
    """Dac trung hanh vi bang cua so (chi cho xu ly lo). Ban streaming tuong duong: src/stream_features.py."""
    by_card = Window.partitionBy("cc_num").orderBy("unix_time")

    def past(seconds, *extra_keys):
        return Window.partitionBy("cc_num", *extra_keys).orderBy("unix_time").rangeBetween(-seconds, -1)

    df = (
        df.withColumn("cnt_1h", F.count("*").over(past(H1)))
        .withColumn("cnt_24h", F.count("*").over(past(D1)))
        .withColumn("cnt_7d", F.count("*").over(past(D7)))
        .withColumn("cnt_30d", F.count("*").over(past(D30)))
        .withColumn("amt_sum_24h", F.coalesce(F.sum("amt").over(past(D1)), F.lit(0.0)))
        # chua co lich su: coi nhu giao dich nay "binh thuong" so voi chinh no
        .withColumn("amt_mean_30d", F.coalesce(F.avg("amt").over(past(D30)), F.col("amt")))
        .withColumn("amt_std_30d", F.coalesce(F.stddev_pop("amt").over(past(D30)), F.lit(0.0)))
        .withColumn("amt_max_30d", F.coalesce(F.max("amt").over(past(D30)), F.col("amt")))
        .withColumn("amt_ratio_mean_30d", F.col("amt") / F.col("amt_mean_30d"))
        .withColumn("amt_z_30d", (F.col("amt") - F.col("amt_mean_30d")) / (F.col("amt_std_30d") + 1.0))
        .withColumn("amt_ratio_max_30d", F.col("amt") / F.col("amt_max_30d"))
        .withColumn("log_secs_since_prev", F.log1p(F.least(F.coalesce(F.col("unix_time") - F.lag("unix_time").over(by_card), F.lit(D30)), F.lit(D30))))
        .withColumn("night_frac_30d", F.coalesce(F.avg("is_night").over(past(D30)), F.lit(0.0)))
        .withColumn("cat_cnt_30d", F.count("*").over(past(D30, "category")))
        .withColumn("merch_cnt_30d", F.count("*").over(past(D30, "merchant")))
    )
    return df


def main() -> int:
    spark = spark_session("features")
    df = add_features(spark.read.parquet(PARQUET))
    df = df.withColumn("part", F.when(F.col("split") == "test", "test").when(F.col("ts") < F.lit(VAL_START).cast("timestamp"), "train").otherwise("val"))
    cols = ["trans_num", "cc_num", "unix_time", "ts", "is_fraud", "part"] + BASE_FEATURES + BEHAVIOR_FEATURES
    df.select(cols).repartition(8, "part").write.mode("overwrite").partitionBy("part").parquet(FEATURES)

    out = spark.read.parquet(FEATURES)
    out.groupBy("part").agg(
        F.count("*").alias("rows"), F.sum("is_fraud").alias("fraud"),
        F.round(100 * F.avg("is_fraud"), 3).alias("fraud_pct"), F.min("ts").alias("from"), F.max("ts").alias("to"),
    ).orderBy("from").show(truncate=False)
    feats = BASE_FEATURES + BEHAVIOR_FEATURES
    nulls = {k: v for k, v in out.select([F.sum((F.col(c).isNull() | F.isnan(c)).cast("int")).alias(c) for c in feats]).first().asDict().items() if v}
    print(f"{len(BASE_FEATURES)} dac trung co ban + {len(BEHAVIOR_FEATURES)} dac trung hanh vi; gia tri null/NaN: {nulls or 'khong co'}")
    out.groupBy("is_fraud").agg(*[F.round(F.avg(c), 3).alias(c) for c in ["cnt_1h", "cnt_24h", "amt_ratio_mean_30d", "amt_z_30d", "amt_ratio_max_30d", "night_frac_30d", "cat_cnt_30d"]]).orderBy("is_fraud").show(truncate=False)
    spark.stop()
    return 1 if nulls else 0


if __name__ == "__main__":
    sys.exit(main())
