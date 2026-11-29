"""Xoa sach trang thai cua luong streaming de chay lai tu dau.

    docker compose exec app python src/reset_stream.py

Xoa topic `transactions` va `alerts`, checkpoint va ket qua trong /data/stream. Khong dung den du lieu hay model.
Phai dung streaming_job.py truoc khi chay.
"""
import shutil
import time

from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import UnknownTopicOrPartitionError

from common import CHECKPOINT, KAFKA_BOOTSTRAP, STREAM_DIR, TOPIC_ALERTS, TOPIC_TX

admin = KafkaAdminClient(bootstrap_servers=KAFKA_BOOTSTRAP)
for topic in (TOPIC_TX, TOPIC_ALERTS):
    try:
        admin.delete_topics([topic])
    except UnknownTopicOrPartitionError:
        pass
for _ in range(30):
    if not {TOPIC_TX, TOPIC_ALERTS} & set(admin.list_topics()):
        break
    time.sleep(1)
for _ in range(10):  # tao lai; Kafka co the can vai giay moi xoa xong
    try:
        admin.create_topics([NewTopic(TOPIC_TX, num_partitions=6, replication_factor=1), NewTopic(TOPIC_ALERTS, num_partitions=1, replication_factor=1)])
        break
    except Exception:
        time.sleep(1)
admin.close()

shutil.rmtree(CHECKPOINT, ignore_errors=True)
shutil.rmtree(STREAM_DIR, ignore_errors=True)
print("Da xoa topic, checkpoint va ket qua streaming.")
