"""Chuyen CSV Sparkov (data/sparkov, tren Windows) sang Parquet trong volume Docker (/data).

Chay 1 lan sau khi tai du lieu:
    docker compose exec app python src/prepare_data.py

Ly do: Spark doc song song truc tiep tu thu muc Windows (mount 9p) bi loi "Cannot allocate memory".
Buoc nay sao chep tuan tu CSV vao /data/raw roi ghi Parquet vao /data/parquet/sparkov.

Cot unix_time cua file goc KHONG khop hoan toan voi trans_date_trans_time: khoang 28/02/2019 - 28/02/2020 lech
them dung 1 ngay so voi phan con lai (bo sinh du lieu lui 7 nam theo lich, vuong nam nhuan). Vi vay unix_time
duoc tinh lai tu trans_date_trans_time (gio UTC); gia tri goc giu o cot unix_time_goc de doi chieu.
"""
import os
import shutil
import sys
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, IntegerType, LongType, StringType, StructField, StructType

SRC = Path("data/sparkov")
RAW = Path("/data/raw/sparkov")
OUT = "/data/parquet/sparkov"
FILES = {"train": "fraudTrain.csv", "test": "fraudTest.csv"}

SCHEMA = StructType(
    [
        StructField("row_id", IntegerType()),
        StructField("trans_date_trans_time", StringType()),
        StructField("cc_num", LongType()),
        StructField("merchant", StringType()),
        StructField("category", StringType()),
        StructField("amt", DoubleType()),
        StructField("first", StringType()),
        StructField("last", StringType()),
        StructField("gender", StringType()),
        StructField("street", StringType()),
        StructField("city", StringType()),
        StructField("state", StringType()),
        StructField("zip", IntegerType()),
        StructField("lat", DoubleType()),
        StructField("long", DoubleType()),
        StructField("city_pop", IntegerType()),
        StructField("job", StringType()),
        StructField("dob", StringType()),
        StructField("trans_num", StringType()),
        StructField("unix_time", LongType()),
        StructField("merch_lat", DoubleType()),
        StructField("merch_long", DoubleType()),
        StructField("is_fraud", IntegerType()),
    ]
)


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    for name in FILES.values():
        src, dst = SRC / name, RAW / name
        if not src.exists():
            print(f"Khong thay {src}. Chay src/download_data.py truoc.")
            return 1
        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
            print(f"Sao chep {name} ({src.stat().st_size / 1e6:.0f} MB) vao {RAW} ...")
            shutil.copyfile(src, dst)

    with open(RAW / FILES["train"], encoding="utf-8") as f:
        header = f.readline().strip().split(",")
    expected = [""] + [f.name for f in SCHEMA.fields[1:]]
    if header != expected:
        print(f"Cot trong CSV khac mong doi:\n  co:       {header}\n  mong doi: {expected}")
        return 1

    spark = (
        SparkSession.builder.appName("prepare-data")
        .master("local[*]")
        .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "4g"))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    parts = []
    for split, name in FILES.items():
        # mode FAILFAST: dong nao khong khop schema se bao loi thay vi am tham thanh null
        df = spark.read.csv(str(RAW / name), header=True, schema=SCHEMA, mode="FAILFAST", quote='"', escape='"')
        parts.append(df.drop("row_id").withColumn("split", F.lit(split)))
    df = parts[0].unionByName(parts[1])
    df = df.withColumn("ts", F.to_timestamp("trans_date_trans_time", "yyyy-MM-dd HH:mm:ss")).withColumn("dob", F.to_date("dob", "yyyy-MM-dd")).drop("trans_date_trans_time")
    # Thoi diem giao dich (giay) lay tu ts, khong dung unix_time goc (xem docstring)
    df = df.withColumnRenamed("unix_time", "unix_time_goc").withColumn("unix_time", F.unix_timestamp("ts"))

    df.repartition(8, "split").write.mode("overwrite").partitionBy("split").parquet(OUT)

    out = spark.read.parquet(OUT)
    out.groupBy("split").agg(F.count("*").alias("rows"), F.sum("is_fraud").alias("fraud"), F.min("ts").alias("from"), F.max("ts").alias("to")).show(truncate=False)
    print("Do lech giua unix_time goc va thoi diem tinh tu trans_date_trans_time:")
    (
        out.groupBy((F.col("unix_time") - F.col("unix_time_goc")).alias("do_lech_giay"))
        .agg(F.count("*").alias("so_dong"), F.min("ts").alias("tu"), F.max("ts").alias("den"))
        .orderBy("tu").show(truncate=False)
    )
    print(f"Da ghi Parquet vao {OUT}")
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
