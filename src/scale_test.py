"""Thi nghiem kha nang mo rong.

Mot lan do (buoc tao dac trung theo lo):
    docker compose exec app python src/scale_test.py batch --copies 5 --cores 12
Ca bo thi nghiem (moi cau hinh chay trong mot tien trinh Spark rieng):
    docker compose exec app python src/scale_test.py plan

batch: nhan ban du lieu goc K lan, moi ban la mot tap the moi (so the bam bang xxhash64), chay toan bo phep tinh
       dac trung cua src/features.py va ghi bang dinh dang "noop" (tinh het nhung khong ghi ra dia).
       Ghi 1 dong JSON vao reports/scaling/batch.jsonl.
plan:  (1) kich thuoc du lieu x1, x2, x5, x10 voi 12 nhan; so partition cua buoc tron (shuffle) tang ti le voi du lieu
           (48 partition cho moi ban) va tat gop partition tu dong cua AQE, de kich thuoc moi tac vu khong doi.
           Hai cach da thu va that bai (SparkOutOfMemoryError o buoc tinh cua so, driver 4 GB, 12 tac vu cung luc):
           48 partition co dinh (x10: moi tac vu ~386 nghin dong, log o reports/scaling/loi_x10_48partition.txt);
           so partition tang theo du lieu nhung de AQE tu gop thanh khoi toi 64 MB (x2, x5 deu het bo nho);
       (2) so nhan 2, 4, 8, 12 voi du lieu x1 va voi du lieu x5;
       (3) nang luc xu ly toi da cua luong streaming voi 2, 4, 8, 12 nhan (goi src/benchmark.py --drain,
           ket qua o reports/benchmark/coresN__drain.json).
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

OUT = Path("reports/scaling")
PY = sys.executable


def io_stall_us():
    """Tong thoi gian (micro giay) co it nhat mot tien trinh phai cho doc/ghi dia, theo /proc/pressure/io cua Linux."""
    try:
        return int(Path("/proc/pressure/io").read_text().splitlines()[0].rsplit("total=", 1)[1])
    except (OSError, IndexError, ValueError):
        return None


def shuffle_metrics(spark) -> dict:
    """Tong du lieu trung gian (shuffle) va du lieu tran xuong dia cua cac stage, doc tu REST API cua Spark UI."""
    import urllib.request

    sc = spark.sparkContext
    try:
        stages = json.load(urllib.request.urlopen(f"{sc.uiWebUrl}/api/v1/applications/{sc.applicationId}/stages", timeout=10))
    except Exception:
        return {}
    return {"shuffle_write_mb": round(sum(s.get("shuffleWriteBytes", 0) for s in stages) / 2**20),
            "spill_disk_mb": round(sum(s.get("diskBytesSpilled", 0) for s in stages) / 2**20),
            "max_stage_tasks": max((s.get("numTasks", 0) for s in stages), default=0)}


def run_batch(copies: int, cores: int, partitions: int) -> None:
    from pyspark.sql import functions as F

    from common import PARQUET, spark_session
    from features import add_features

    spark = spark_session(f"scale-{copies}x-{cores}c", shuffle_partitions=partitions, cores=cores)
    # Tat gop partition tu dong cua AQE: neu khong, Spark gop cac partition nho thanh khoi khoang 64 MB va so partition dat o day mat
    # tac dung; voi 12 tac vu chay dong thoi, khoi 64 MB o buoc tinh cua so de het bo nho thuc thi.
    spark.conf.set("spark.sql.adaptive.coalescePartitions.enabled", "false")
    raw = spark.read.parquet(PARQUET)
    base_rows = raw.count()  # cung lam nong JVM truoc khi bam gio
    parts = [
        raw.withColumn("cc_num", F.xxhash64("cc_num", F.lit(i))).withColumn("trans_num", F.concat_ws("_", "trans_num", F.lit(str(i))))
        for i in range(copies)
    ]
    data = parts[0]
    for p in parts[1:]:
        data = data.unionByName(p)
    io0, t0 = io_stall_us(), time.time()
    add_features(data).write.format("noop").mode("overwrite").save()
    sec, io1 = time.time() - t0, io_stall_us()
    io = {"io_stall_pct": round(100 * (io1 - io0) / 1e6 / sec, 1)} if io0 is not None and io1 is not None else {}
    rec = {"copies": copies, "cores": cores, "partitions": partitions, "aqe_coalesce": False, "rows": base_rows * copies, "seconds": round(sec, 1),
           "rows_per_s": round(base_rows * copies / sec), **io, **shuffle_metrics(spark), "time": datetime.now().isoformat(timespec="seconds")}
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "batch.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"batch: x{copies} ({rec['rows']:,} dong), {cores} nhan -> {sec:.1f} s = {rec['rows_per_s']:,} dong/giay", flush=True)
    spark.stop()


def run_plan(partitions: int) -> None:
    configs = [(k, 12) for k in (1, 2, 5, 10)] + [(k, c) for k in (1, 5) for c in (2, 4, 8)]
    for copies, cores in configs:
        subprocess.run([PY, "src/scale_test.py", "batch", "--copies", str(copies), "--cores", str(cores),
                        "--partitions", str(partitions * copies)], check=True)
    for cores in (2, 4, 8, 12):
        subprocess.run([PY, "src/benchmark.py", "--tag", f"cores{cores}", "--rates", "--drain", f"--job-args=--cores {cores}"], check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["batch", "plan"])
    ap.add_argument("--copies", type=int, default=1)
    ap.add_argument("--cores", type=int, default=12)
    ap.add_argument("--partitions", type=int, default=48)
    args = ap.parse_args()
    if args.mode == "batch":
        run_batch(args.copies, args.cores, args.partitions)
    else:
        run_plan(args.partitions)


if __name__ == "__main__":
    main()
