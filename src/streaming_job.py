"""Phat hien gian lan thoi gian thuc: Kafka -> Spark Structured Streaming -> canh bao.

    docker compose exec app python src/streaming_job.py                  # chay lien tuc
    docker compose exec app python src/streaming_job.py --idle-stop 30   # tu dung sau 30s khong co du lieu moi

Luong xu ly moi micro-batch:
  1. Doc giao dich JSON tu topic `transactions`.
  2. Buoc co trang thai (applyInPandasWithState): giu lich su 30 ngay cua tung the va tinh 15 dac trung
     hanh vi (stream_features). Cac the duoc gom vao BUCKETS "ngan" theo ma bam cua so the; trang thai cua
     1 ngan la tu dien {so the: lich su}. Spark ton khoang 2 ms cho moi lan goi ham Python theo khoa, nen
     goi theo ngan (64 lan moi batch) nhanh hon nhieu so voi goi theo tung the (gan 1.000 lan moi batch).
     Buoc nay chi nhan vai cot va tra 2 cot (ban tin goc + mang dac trung) de giam chi phi chuyen du lieu.
  3. Tinh dac trung co ban bang chinh bieu thuc Spark cua ban offline (features.add_base_features).
  4. Cham diem bang XGBoost theo tung lo (mapInPandas): moi partition goi model 1 lan cho ca lo.
  5. Gui giao dich vuot nguong vao topic `alerts` truoc, roi moi ghi toan bo ket qua ra Parquet.

Trang thai ban dau cua moi the lay tu 30 ngay cuoi cua du lieu lich su (train + val).
Nhan is_fraud chi duoc mang theo de danh gia sau, khong dung khi cham diem.
"""
import argparse
import json
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import TopicAlreadyExistsError
from pyspark.sql import functions as F
from pyspark.sql.streaming.state import GroupStateTimeout
from pyspark.sql.types import ArrayType, BinaryType, DoubleType, IntegerType, LongType, StringType, StructField, StructType

import stream_features as sf
from common import (BASE_FEATURES, BEHAVIOR_FEATURES, CHECKPOINT, FEATURE_SETS, KAFKA_BOOTSTRAP, MODELS, PARQUET, SPARK_MODELS, STREAM_BOOTSTRAP,
                    STREAM_DIR, STREAM_PROGRESS, STREAM_SCORED, TOPIC_ALERTS, TOPIC_TX, spark_session)
from features import add_base_features

MODEL_NAME = "xgboost_full"
ROCKSDB = "org.apache.spark.sql.execution.streaming.state.RocksDBStateStoreProvider"

TX_SCHEMA = StructType([
    StructField("trans_num", StringType()), StructField("cc_num", LongType()), StructField("unix_time", LongType()),
    StructField("ts", StringType()), StructField("merchant", StringType()), StructField("category", StringType()),
    StructField("amt", DoubleType()), StructField("gender", StringType()), StructField("lat", DoubleType()),
    StructField("long", DoubleType()), StructField("city_pop", IntegerType()), StructField("dob", StringType()),
    StructField("merch_lat", DoubleType()), StructField("merch_long", DoubleType()), StructField("is_fraud", IntegerType()),
    StructField("sent_ms", LongType()),
])
PASS_THROUGH = ["trans_num", "cc_num", "unix_time", "ts", "amt", "category", "merchant", "is_fraud", "sent_ms"]
CODES = ["cat_code", "merch_code"]  # ma CRC32 cua nhom hang va cua hang, chi dung cho trang thai
STATE_IN = ["bucket", "cc_num", "unix_time", "trans_num", "amt", "is_night", *CODES, "value"]
STATE_OUT = StructType([StructField("value", StringType()), StructField("beh", ArrayType(DoubleType()))])
STATE_SCHEMA = StructType([StructField("histories", BinaryType())])

assert sf.NAMES == BEHAVIOR_FEATURES, "thu tu dac trung hanh vi cua stream_features phai trung voi common"


def with_codes(df):
    return df.withColumn("cat_code", F.crc32("category")).withColumn("merch_code", F.crc32("merchant"))


def parse(df):
    """Tach JSON trong cot `value` thanh cac cot goc cua giao dich; giu lai `value` va moi cot khac cua df."""
    others = [c for c in df.columns if c != "value"]
    return (
        df.select("value", *others, F.from_json("value", TX_SCHEMA).alias("j")).select("value", *others, "j.*")
        .withColumn("ts", F.to_timestamp("ts", "yyyy-MM-dd HH:mm:ss")).withColumn("dob", F.to_date("dob", "yyyy-MM-dd"))
    )


def make_update(model_path: str):
    def update_bucket(key, pdfs, state):
        """Goi 1 lan cho moi ngan trang thai trong moi micro-batch."""
        sf.load_model(model_path)  # lam nong: tien trinh nay co the duoc Spark dung de cham diem o batch sau
        pdf = pd.concat(list(pdfs), ignore_index=True).sort_values(["cc_num", "unix_time", "trans_num"], kind="stable")
        histories = pickle.loads(state.get[0]) if state.exists else {}
        beh = sf.update_bucket(histories, sf.load_bootstrap(STREAM_BOOTSTRAP), pdf["cc_num"].to_numpy(), pdf["unix_time"].to_numpy(),
                               pdf["amt"].to_numpy(), pdf["is_night"].to_numpy(), pdf["cat_code"].to_numpy(), pdf["merch_code"].to_numpy())
        state.update((pickle.dumps(histories, protocol=pickle.HIGHEST_PROTOCOL),))
        yield pd.DataFrame({"value": pdf["value"].to_numpy(), "beh": list(beh)})

    return update_bucket


def make_score(model_path: str, threshold: float, out_cols):
    feature_cols = FEATURE_SETS["full"]

    def score(batches):
        model = sf.load_model(model_path)
        for pdf in batches:
            s = model.predict_proba(pdf[feature_cols].to_numpy(dtype=np.float32))[:, 1] if len(pdf) else np.empty(0)
            pdf["score"] = s.astype(np.float64)
            pdf["is_alert"] = (s >= threshold).astype(np.int32)
            pdf["done_ms"] = np.int64(time.time() * 1000)
            yield pdf[out_cols]

    return score


def prepare_model() -> str:
    """Tao ban sao nhi phan (UBJSON) cua model, chi gom cac cay den vong lap tot nhat.

    Du doan giong het ban JSON (XGBoost von chi dung den vong lap tot nhat) nhung nap nhanh hon,
    va nam trong volume /data thay vi thu muc Windows.
    """
    src = MODELS / f"{MODEL_NAME}.json"
    dst = Path(SPARK_MODELS) / f"{MODEL_NAME}.ubj"
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        booster = xgb.Booster()
        booster.load_model(str(src))
        dst.parent.mkdir(parents=True, exist_ok=True)
        booster[: booster.best_iteration + 1].save_model(str(dst))
    return str(dst)


def build_bootstrap(spark) -> None:
    """Lich su 30 ngay ngay truoc giao dich test dau tien, cho tung the."""
    raw = spark.read.parquet(PARQUET)
    start = raw.filter("split = 'test'").agg(F.min("unix_time")).first()[0]
    hist = with_codes(add_base_features(raw.filter((F.col("split") == "train") & (F.col("unix_time") >= start - sf.D30))))
    pdf = hist.select("cc_num", "unix_time", "amt", "is_night", *CODES).toPandas().sort_values(["cc_num", "unix_time"], kind="stable")
    boot = {int(cc): sf.make_history(g.unix_time.to_numpy(), g.amt.to_numpy(), g.is_night.to_numpy(), g.cat_code.to_numpy(), g.merch_code.to_numpy())
            for cc, g in pdf.groupby("cc_num", sort=False)}
    Path(STREAM_BOOTSTRAP).parent.mkdir(parents=True, exist_ok=True)
    with open(STREAM_BOOTSTRAP, "wb") as f:
        pickle.dump(boot, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"Trang thai ban dau: {len(pdf):,} giao dich lich su cua {len(boot):,} the", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trigger-ms", type=int, default=0, help="chu ky micro-batch; 0 = chay batch ke tiep ngay khi batch truoc xong")
    ap.add_argument("--max-offsets", type=int, default=0, help="so ban tin toi da moi micro-batch; 0 = khong gioi han")
    ap.add_argument("--idle-stop", type=int, default=0, help="dung sau N giay khong co du lieu moi (0 = chay mai)")
    # Doi 3 tham so duoi day thi phai chay reset_stream.py, vi trang thai cu khong con dung duoc
    ap.add_argument("--buckets", type=int, default=64, help="so ngan trang thai")
    ap.add_argument("--shuffle-partitions", type=int, default=4, help="so partition cua buoc co trang thai")
    ap.add_argument("--state-store", choices=["hdfs", "rocksdb"], default="hdfs")
    ap.add_argument("--cores", type=int, default=0, help="so nhan CPU Spark duoc dung; 0 = tat ca (dung cho thi nghiem mo rong)")
    args = ap.parse_args()

    threshold = json.loads((MODELS / "model_meta.json").read_text())["thresholds"][MODEL_NAME]
    model_path = prepare_model()
    spark = spark_session("fraud-streaming", kafka=True, shuffle_partitions=args.shuffle_partitions, cores=args.cores or None)
    spark.conf.set("spark.sql.execution.arrow.maxRecordsPerBatch", "20000")
    spark.conf.set("spark.sql.streaming.minBatchesToRetain", "30")  # giu it phien ban trang thai cu tren dia
    if args.state_store == "rocksdb":
        spark.conf.set("spark.sql.streaming.stateStore.providerClass", ROCKSDB)
    boot, src_mark = Path(STREAM_BOOTSTRAP), Path(PARQUET) / "_SUCCESS"
    if not boot.exists() or (src_mark.exists() and src_mark.stat().st_mtime > boot.stat().st_mtime):
        build_bootstrap(spark)   # chua co, hoac du lieu goc vua duoc chuan bi lai

    admin = KafkaAdminClient(bootstrap_servers=KAFKA_BOOTSTRAP)
    for topic, parts in ((TOPIC_TX, 6), (TOPIC_ALERTS, 1)):
        try:
            admin.create_topics([NewTopic(topic, num_partitions=parts, replication_factor=1)])
        except TopicAlreadyExistsError:
            pass
    admin.close()

    reader = spark.readStream.format("kafka").option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP).option("subscribe", TOPIC_TX).option("startingOffsets", "earliest").option("failOnDataLoss", "false")
    if args.max_offsets:
        reader = reader.option("maxOffsetsPerTrigger", args.max_offsets)
    raw = reader.load().select(F.col("value").cast("string").alias("value"))
    # Buoc co trang thai: moi the luon roi vao cung 1 ngan, nen lich su cua the nam tron trong trang thai cua ngan do
    with_behavior = (
        with_codes(add_base_features(parse(raw))).withColumn("bucket", F.pmod(F.hash("cc_num"), F.lit(args.buckets))).select(*STATE_IN)
        .groupBy("bucket")
        .applyInPandasWithState(make_update(model_path), STATE_OUT, STATE_SCHEMA, "append", GroupStateTimeout.NoTimeout)
    )
    # Sau do tach lai ban tin goc, tinh dac trung co ban va trai mang hanh vi thanh 15 cot
    feats = add_base_features(parse(with_behavior)).select(
        *PASS_THROUGH, *BASE_FEATURES, *[F.col("beh")[i].alias(c) for i, c in enumerate(BEHAVIOR_FEATURES)]
    )
    out_schema = StructType(
        [f for f in feats.schema.fields if f.name in PASS_THROUGH] + [StructField(c, DoubleType()) for c in BEHAVIOR_FEATURES]
        + [StructField("score", DoubleType()), StructField("is_alert", IntegerType()), StructField("done_ms", LongType())]
    )
    scored = feats.mapInPandas(make_score(model_path, threshold, out_schema.names), out_schema)

    sink_ms = {}

    def sink(batch, batch_id):
        t0 = time.time()
        batch.persist()
        # Canh bao di truoc: day la dau ra can nhanh nhat. Lan ghi nay cung la luc ca batch duoc tinh.
        (
            batch.filter("is_alert = 1")
            .select(F.col("cc_num").cast("string").alias("key"),
                    F.to_json(F.struct("trans_num", "cc_num", "unix_time", "amt", "category", "merchant", "score", "is_fraud", "sent_ms", "done_ms")).alias("value"))
            .write.format("kafka").option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP).option("topic", TOPIC_ALERTS).save()
        )
        t1 = time.time()
        batch.coalesce(1).write.mode("append").parquet(STREAM_SCORED)  # 1 file moi batch
        batch.unpersist()
        sink_ms[batch_id] = {"compute_and_alerts": round((t1 - t0) * 1000), "parquet": round((time.time() - t1) * 1000)}

    Path(STREAM_DIR).mkdir(parents=True, exist_ok=True)
    writer = scored.writeStream.foreachBatch(sink).option("checkpointLocation", CHECKPOINT)
    query = (writer.trigger(processingTime=f"{args.trigger_ms} milliseconds") if args.trigger_ms else writer).start()
    print(f"Dang chay. Model={MODEL_NAME}, nguong={threshold:.4f}, chu ky={args.trigger_ms or 'lien tuc'}, "
          f"ngan={args.buckets}, partition={args.shuffle_partitions}, state store={args.state_store}", flush=True)

    total, last_data, seen_ts = 0, None, ""
    win_rows, win_ms, win_batches, last_print = 0, 0, 0, time.time()
    try:
        while query.isActive:
            time.sleep(1)
            # Duyet moi ban ghi tien do moi. So theo timestamp vi luc khong co du lieu,
            # Spark bao tien do voi cung batchId cua batch sap chay.
            for p in query.recentProgress:
                if p["timestamp"] <= seen_ts:
                    continue
                seen_ts = p["timestamp"]
                n = p["numInputRows"]
                if not n:
                    continue
                total += n
                last_data = time.time()
                win_rows, win_ms, win_batches = win_rows + n, win_ms + p["durationMs"].get("triggerExecution", 0), win_batches + 1
                so = (p.get("stateOperators") or [{}])[0]
                rec = {"timestamp": p["timestamp"], "batchId": p["batchId"], "numInputRows": n, "durationMs": p["durationMs"],
                       "sinkMs": sink_ms.pop(p["batchId"], None),
                       "state": {k: so.get(k) for k in ("numRowsTotal", "allUpdatesTimeMs", "commitTimeMs", "memoryUsedBytes")}}
                with open(STREAM_PROGRESS, "a") as f:
                    f.write(json.dumps(rec) + "\n")
            if win_batches and time.time() - last_print >= 5:  # in tom tat moi 5 giay thay vi moi batch
                print(f"  {win_batches} batch, {win_rows:,} giao dich, trung binh {win_ms / win_batches:,.0f} ms/batch, tong {total:,}", flush=True)
                win_rows, win_ms, win_batches, last_print = 0, 0, 0, time.time()
            if args.idle_stop and last_data and time.time() - last_data > args.idle_stop:
                print(f"Khong co du lieu moi trong {args.idle_stop}s, dung.", flush=True)
                break
    except KeyboardInterrupt:
        pass
    query.stop()
    if query.exception():
        raise query.exception()
    print(f"Da xu ly {total:,} giao dich.")
    spark.stop()


if __name__ == "__main__":
    main()
