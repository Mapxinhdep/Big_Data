"""Kiem tra moi truong: gui N ban tin vao Kafka roi doc lai bang Spark Structured Streaming.

Chay trong container app:
    docker compose exec app python src/smoke_test.py
"""
import json
import os
import shutil
import sys
import time

from kafka import KafkaProducer
from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import TopicAlreadyExistsError
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
PACKAGE = os.environ.get("SPARK_KAFKA_PACKAGE", "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3")
TOPIC = f"smoke-test-{int(time.time())}"
N = 100
CHECKPOINT = "/tmp/smoke_checkpoint"


def main() -> int:
    # 1. Tao topic va gui ban tin
    admin = KafkaAdminClient(bootstrap_servers=BOOTSTRAP)
    try:
        admin.create_topics([NewTopic(TOPIC, num_partitions=3, replication_factor=1)])
    except TopicAlreadyExistsError:
        pass

    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    for i in range(N):
        producer.send(TOPIC, {"id": i, "amt": round(10.5 + i, 2), "card": f"card-{i % 5}"})
    producer.flush()
    producer.close()
    print(f"[1/3] Da gui {N} ban tin vao Kafka topic '{TOPIC}'")

    # 2. Spark doc tu Kafka (streaming, trigger availableNow)
    spark = (
        SparkSession.builder.appName("smoke-test")
        .master("local[2]")
        .config("spark.jars.packages", PACKAGE)
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    print(f"[2/3] Spark {spark.version} da khoi dong")

    schema = StructType(
        [
            StructField("id", IntegerType()),
            StructField("amt", DoubleType()),
            StructField("card", StringType()),
        ]
    )
    stream = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP)
        .option("subscribe", TOPIC)
        .option("startingOffsets", "earliest")
        .load()
        .select(F.from_json(F.col("value").cast("string"), schema).alias("j"))
        .select("j.*")
    )

    shutil.rmtree(CHECKPOINT, ignore_errors=True)
    query = (
        stream.writeStream.format("memory")
        .queryName("smoke")
        .option("checkpointLocation", CHECKPOINT)
        .trigger(availableNow=True)
        .start()
    )
    query.awaitTermination()

    result = spark.sql("SELECT COUNT(*) AS n, ROUND(SUM(amt), 2) AS total, COUNT(DISTINCT card) AS cards FROM smoke").first()
    expected_total = round(sum(10.5 + i for i in range(N)), 2)
    spark.stop()
    admin.delete_topics([TOPIC])
    admin.close()

    ok = result["n"] == N and result["total"] == expected_total and result["cards"] == 5
    print(f"[3/3] Spark doc duoc {result['n']}/{N} ban tin, tong amt={result['total']} (mong doi {expected_total}), so the={result['cards']}")
    print("KET QUA: THANH CONG" if ok else "KET QUA: THAT BAI")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
