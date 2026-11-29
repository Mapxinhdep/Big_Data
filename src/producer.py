"""Gia lap nguon giao dich: phat lai tap test theo thu tu thoi gian vao Kafka.

    docker compose exec app python src/producer.py --rate 2000 --limit 50000
    docker compose exec app python src/producer.py --rate 0          # toan bo tap test, nhanh nhat co the

Khoa cua ban tin la so the, nen moi giao dich cua 1 the nam cung partition va giu dung thu tu.
Truong sent_ms (thoi diem gui) dung de do do tre dau-cuoi.
"""
import argparse
import json
import time

import pandas as pd
from kafka import KafkaProducer
from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import TopicAlreadyExistsError

from common import KAFKA_BOOTSTRAP, PARQUET, TOPIC_TX

COLUMNS = ["trans_num", "cc_num", "unix_time", "ts", "merchant", "category", "amt", "gender", "lat", "long", "city_pop", "dob", "merch_lat", "merch_long", "is_fraud"]


def ensure_topic(name: str, partitions: int) -> None:
    admin = KafkaAdminClient(bootstrap_servers=KAFKA_BOOTSTRAP)
    try:
        admin.create_topics([NewTopic(name, num_partitions=partitions, replication_factor=1)])
        print(f"Da tao topic '{name}' ({partitions} partition)")
    except TopicAlreadyExistsError:
        pass
    admin.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=int, default=1000, help="so giao dich / giay; 0 = nhanh nhat co the")
    ap.add_argument("--limit", type=int, default=0, help="so giao dich gui; 0 = toan bo tap test")
    ap.add_argument("--skip", type=int, default=0, help="bo qua N giao dich dau (de gui tiep)")
    ap.add_argument("--partitions", type=int, default=6)
    args = ap.parse_args()

    df = pd.read_parquet(PARQUET, columns=COLUMNS, filters=[("split", "==", "test")])
    df = df.sort_values(["unix_time", "trans_num"], kind="stable")
    df["ts"] = df["ts"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df["dob"] = df["dob"].astype(str)
    df = df.iloc[args.skip: args.skip + args.limit if args.limit else None]
    print(f"Se gui {len(df):,} giao dich ({df.ts.iloc[0]} -> {df.ts.iloc[-1]}), toc do {'toi da' if not args.rate else f'{args.rate}/giay'}", flush=True)

    ensure_topic(TOPIC_TX, args.partitions)
    producer = KafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP, linger_ms=20, batch_size=256 * 1024, acks=1)

    # Tao san JSON truoc khi bam gio; chi noi them sent_ms luc gui de producer khong thanh diem nghen
    payloads = [(str(r["cc_num"]).encode(), json.dumps(r)[:-1].encode()) for r in df.to_dict("records")]
    chunk = max(1, args.rate // 20) if args.rate else 500
    start = time.time()
    sent = 0
    for i in range(0, len(payloads), chunk):
        suffix = b', "sent_ms": %d}' % int(time.time() * 1000)
        part = payloads[i: i + chunk]
        for key, body in part:
            producer.send(TOPIC_TX, key=key, value=body + suffix)
        sent += len(part)
        if args.rate:
            delay = start + sent / args.rate - time.time()
            if delay > 0:
                time.sleep(delay)
        if sent % 50000 < chunk:
            print(f"  da gui {sent:,} ({sent / (time.time() - start):,.0f}/giay)", flush=True)
    producer.flush()
    elapsed = time.time() - start
    producer.close()
    print(f"Xong: {sent:,} giao dich trong {elapsed:.1f}s = {sent / elapsed:,.0f}/giay")


if __name__ == "__main__":
    main()
