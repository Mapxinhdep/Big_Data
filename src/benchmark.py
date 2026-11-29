"""Do hieu nang luong streaming: do tre va thong luong o nhieu toc do giao dich.

    docker compose exec app python src/benchmark.py --tag baseline
    docker compose exec app python src/benchmark.py --tag optimized --job-args="--trigger-ms 200"

Moi lan do: xoa trang thai cu -> bat streaming_job.py -> producer gui giao dich o toc do co dinh -> cho job xu ly het.
  - Do tre cham diem  = done_ms - sent_ms  (tu luc producer gui den luc giao dich duoc cham diem xong), moi giao dich.
  - Do tre canh bao   = thoi diem ban tin canh bao duoc ghi vao Kafka - sent_ms, chi cac giao dich bi canh bao.
  - Bo WARMUP giay dau cua moi lan do (khoi dong tien trinh Python, nap model).
Che do --drain: nap san toan bo tap test vao Kafka roi moi bat job, de do nang luc xu ly toi da (khong phu thuoc producer).
Ket qua: reports/benchmark/<tag>__<nhan>.json
"""
import argparse
import json
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from kafka import KafkaConsumer, TopicPartition

from common import KAFKA_BOOTSTRAP, STREAM_PROGRESS, STREAM_SCORED, TOPIC_ALERTS

OUT = Path("reports/benchmark")
JOB_LOG = "/data/bench_job.log"
WARMUP = 10          # giay dau bi loai khoi thong ke
TEST_ROWS = 555_719
PY = sys.executable


def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else None


def start_job(job_args):
    log = open(JOB_LOG, "w")
    job = subprocess.Popen([PY, "src/streaming_job.py", "--idle-stop", "12", *job_args], stdout=log, stderr=subprocess.STDOUT)
    deadline = time.time() + 240
    while time.time() < deadline:
        if job.poll() is not None:
            raise RuntimeError("streaming_job dung som:\n" + Path(JOB_LOG).read_text()[-3000:])
        if "Dang chay" in Path(JOB_LOG).read_text():
            time.sleep(5)  # cho batch rong dau tien
            return job
        time.sleep(1)
    job.kill()
    raise RuntimeError("streaming_job khong san sang sau 240s")


def wait_job(job):
    code = job.wait(timeout=1800)
    if code != 0:
        raise RuntimeError(f"streaming_job loi (ma {code}):\n" + Path(JOB_LOG).read_text()[-3000:])


def read_progress():
    rows = [json.loads(line) for line in Path(STREAM_PROGRESS).read_text().splitlines() if line.strip()]
    for r in rows:
        r["start_ms"] = datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp() * 1000
        r["end_ms"] = r["start_ms"] + r["durationMs"].get("triggerExecution", 0)
    return rows


def alert_latencies(after_ms):
    consumer = KafkaConsumer(bootstrap_servers=KAFKA_BOOTSTRAP, enable_auto_commit=False, consumer_timeout_ms=5000)
    tp = TopicPartition(TOPIC_ALERTS, 0)
    consumer.assign([tp])
    consumer.seek_to_beginning(tp)
    end = consumer.end_offsets([tp])[tp]
    lat = []
    if end > consumer.position(tp):
        for msg in consumer:
            sent = json.loads(msg.value)["sent_ms"]
            if sent >= after_ms:
                lat.append(msg.timestamp - sent)
            if msg.offset >= end - 1:
                break
    consumer.close()
    return np.array(lat), int(end)


def collect(tag, label, target_rate):
    s = pd.read_parquet(STREAM_SCORED, columns=["trans_num", "sent_ms", "done_ms", "is_alert"])
    t0 = int(s.sent_ms.min())
    m = s[s.sent_ms >= t0 + WARMUP * 1000].sort_values("sent_ms")
    lat = (m.done_ms - m.sent_ms).to_numpy()
    third = len(lat) // 3
    alat, n_alert_msgs = alert_latencies(t0 + WARMUP * 1000)
    prog = [p for p in read_progress() if p["start_ms"] >= t0 + WARMUP * 1000]
    dur = np.array([p["durationMs"].get("triggerExecution", 0) for p in prog])
    send_span = (s.sent_ms.max() - t0) / 1000
    res = {
        "tag": tag, "label": label, "target_rate": target_rate, "rows": len(s), "duplicates": int(s.trans_num.duplicated().sum()),
        "send_seconds": round(float(send_span), 1), "input_rate": round(len(s) / send_span) if send_span else None,
        "output_rate": round(len(s) / ((s.done_ms.max() - t0) / 1000)),
        "latency_ms": {"mean": float(lat.mean()), "p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99), "max": pct(lat, 100)},
        # do tre tang dan theo thoi gian nghia la job khong theo kip (ton dong)
        "latency_p50_first_third": pct(lat[:third], 50), "latency_p50_last_third": pct(lat[-third:], 50),
        "alert_latency_ms": {"n": len(alat), "p50": pct(alat, 50), "p95": pct(alat, 95), "max": pct(alat, 100)},
        "alerts": int(s.is_alert.sum()), "alerts_topic_messages": n_alert_msgs,
        "batches": len(prog), "batch_ms_mean": float(dur.mean()) if len(dur) else None, "batch_ms_p95": pct(dur, 95),
        "batch_rows_mean": float(np.mean([p["numInputRows"] for p in prog])) if prog else None,
        "phase_ms_mean": {k: float(np.mean([p["durationMs"].get(k, 0) for p in prog])) for k in ("latestOffset", "queryPlanning", "walCommit", "addBatch", "commitOffsets")} if prog else None,
        "sink_ms_mean": {k: float(np.mean([p["sinkMs"][k] for p in prog if p.get("sinkMs")])) for k in (prog[0].get("sinkMs") or {})} if prog else None,
        "state_ms_mean": {k: float(np.mean([p["state"].get(k) or 0 for p in prog])) for k in ("allUpdatesTimeMs", "commitTimeMs")} if prog else None,
    }
    return res


def save(res):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{res['tag']}__{res['label']}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")


def run_rate(tag, rate, seconds, job_args):
    label = f"rate{rate}" if rate else "max"
    n = rate * (seconds + WARMUP) if rate else TEST_ROWS
    subprocess.run([PY, "src/reset_stream.py"], check=True, stdout=subprocess.DEVNULL)
    job = start_job(job_args)
    subprocess.run([PY, "src/producer.py", "--rate", str(rate), "--limit", str(min(n, TEST_ROWS))], check=True, stdout=subprocess.DEVNULL)
    wait_job(job)
    res = collect(tag, label, rate)
    save(res)
    a = res["alert_latency_ms"]
    print(f"[{tag}] {label:>8}: vao {res['input_rate']:>6,}/s  ra {res['output_rate']:>6,}/s  do tre p50={res['latency_ms']['p50']:,.0f} p95={res['latency_ms']['p95']:,.0f} "
          f"p99={res['latency_ms']['p99']:,.0f} ms | canh bao p50={a['p50'] or 0:,.0f} p95={a['p95'] or 0:,.0f} ms | batch {res['batch_ms_mean'] or 0:,.0f} ms x {res['batches']} "
          f"| p50 dau/cuoi {res['latency_p50_first_third']:,.0f}/{res['latency_p50_last_third']:,.0f}", flush=True)


def run_drain(tag, job_args):
    subprocess.run([PY, "src/reset_stream.py"], check=True, stdout=subprocess.DEVNULL)
    subprocess.run([PY, "src/producer.py", "--rate", "0"], check=True, stdout=subprocess.DEVNULL)
    job = start_job(["--max-offsets", "100000", *job_args])
    wait_job(job)
    prog = [p for p in read_progress() if p["numInputRows"]]
    rows = sum(p["numInputRows"] for p in prog)
    elapsed = (prog[-1]["end_ms"] - prog[0]["start_ms"]) / 1000
    steady = prog[1:] or prog  # bo batch dau (khoi dong)
    res = {"tag": tag, "label": "drain", "rows": rows, "batches": len(prog), "seconds": round(elapsed, 1), "capacity_per_s": round(rows / elapsed),
           "capacity_per_s_steady": round(sum(p["numInputRows"] for p in steady) / (sum(p["durationMs"]["triggerExecution"] for p in steady) / 1000)),
           "batch_ms_mean": float(np.mean([p["durationMs"]["triggerExecution"] for p in steady]))}
    save(res)
    print(f"[{tag}]    drain: {rows:,} giao dich trong {elapsed:.1f}s = {res['capacity_per_s']:,}/s (on dinh: {res['capacity_per_s_steady']:,}/s)", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--rates", type=int, nargs="*", default=[500, 1000, 2000, 4000, 0], help="giao dich/giay; 0 = nhanh nhat co the, gui ca tap test")
    ap.add_argument("--seconds", type=int, default=60, help="thoi gian do moi toc do (khong ke warm-up)")
    ap.add_argument("--drain", action="store_true", help="do them nang luc xu ly toi da")
    ap.add_argument("--job-args", default="", help="tham so them cho streaming_job.py")
    args = ap.parse_args()
    job_args = shlex.split(args.job_args)
    for rate in args.rates:
        run_rate(args.tag, rate, args.seconds, job_args)
    if args.drain:
        run_drain(args.tag, job_args)


if __name__ == "__main__":
    main()
