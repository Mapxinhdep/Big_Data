"""Thi nghiem chiu loi: giet dot ngot job xu ly giua chung, chay lai tu checkpoint, kiem tra ket qua.

    docker compose exec app python src/fault_test.py

1. Xoa trang thai cu, bat src/streaming_job.py, producer gui 120.000 giao dich o 2.000 giao dich/giay (60 giay).
2. Sau 25 giay, giet ca nhom tien trinh cua job bang SIGKILL (mo phong may hong, mat dien: job khong kip don dep).
3. Cho 10 giay (producer van gui, ban tin don lai trong Kafka), bat lai job; job doc checkpoint va chay tiep.
4. Khi xu ly xong: doi chieu voi ban offline bang src/verify_stream.py --allow-duplicates.
Ket qua: reports/fault_test.json (dien bien) va reports/fault_verify.json (doi chieu).
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

from common import STREAM_SCORED

PY = sys.executable
N_TX, RATE, KILL_AFTER, DOWN_FOR = 120_000, 2000, 25, 10
LOG1, LOG2 = Path("/data/fault_job1.log"), Path("/data/fault_job2.log")


def start_job(log: Path) -> subprocess.Popen:
    f = open(log, "w")
    job = subprocess.Popen([PY, "src/streaming_job.py", "--idle-stop", "15"], stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(240):
        if job.poll() is not None:
            raise RuntimeError("streaming_job dung som:\n" + log.read_text()[-2000:])
        if "Dang chay" in log.read_text():
            return job
        time.sleep(1)
    raise RuntimeError("streaming_job khong san sang sau 240 giay")


def scored_rows() -> int:
    try:
        return len(pd.read_parquet(STREAM_SCORED, columns=["trans_num"]))
    except Exception:
        return 0


def spark_left() -> list:
    out = subprocess.run(["pgrep", "-f", "org.apache.spark.deploy.SparkSubmit"], capture_output=True, text=True).stdout.split()
    return out


def main() -> int:
    timeline = []

    def mark(event, **kw):
        timeline.append({"t": round(time.time() - t0, 1), "event": event, **kw})
        print(f"[{timeline[-1]['t']:>6}s] {event} {kw if kw else ''}", flush=True)

    subprocess.run([PY, "src/reset_stream.py"], check=True, stdout=subprocess.DEVNULL)
    others = set(spark_left())  # tien trinh Spark khac dang chay (neu co) se khong bi dung toi
    t0 = time.time()
    job = start_job(LOG1)
    mark("job 1 san sang")
    producer = subprocess.Popen([PY, "src/producer.py", "--rate", str(RATE), "--limit", str(N_TX)], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    mark("producer bat dau", giao_dich=N_TX, toc_do=RATE)

    time.sleep(KILL_AFTER)
    before = scored_rows()
    os.killpg(os.getpgid(job.pid), signal.SIGKILL)
    job.wait()
    time.sleep(3)
    left = [p for p in spark_left() if p not in others]
    if left:  # phong truong hop JVM cua job 1 con sot lai
        subprocess.run(["kill", "-9", *left])
    mark("SIGKILL job 1", da_cham_diem_truoc_khi_giet=before, jvm_con_sot=len(left))

    time.sleep(DOWN_FOR)
    mark("job dang tat, producer van gui", da_cham_diem=scored_rows())
    job = start_job(LOG2)
    mark("job 2 san sang (chay tiep tu checkpoint)")

    producer.wait()
    mark("producer gui xong")
    job.wait(timeout=900)
    mark("job 2 xu ly xong", da_cham_diem=scored_rows())

    v = subprocess.run([PY, "src/verify_stream.py", "--out", "reports/fault_verify.json", "--allow-duplicates"], capture_output=True, text=True)
    print(v.stdout[-2500:])
    ver = json.loads(Path("reports/fault_verify.json").read_text(encoding="utf-8"))
    result = {
        "giao_dich_gui": N_TX, "toc_do_gui": RATE, "giet_sau_giay": KILL_AFTER, "tat_trong_giay": DOWN_FOR,
        "timeline": timeline,
        "ket_qua": {
            "ban_ghi_parquet": ver["stream_rows"], "ban_ghi_trung": ver["duplicates"], "ban_trung_giong_het": ver["duplicates_identical"],
            "giao_dich_bi_mat": ver["missing_vs_expected_prefix"], "dong_doi_chieu": ver["matched_rows"],
            "dac_trung_lech_ngoai_cung_giay": ver["feature_mismatch_rows_excluding_ties"], "canh_bao_khac_offline": ver["alert_disagreements"],
            "canh_bao": ver["alerts"]["alerts"], "ban_tin_topic_alerts": ver["alerts_topic_messages"], "canh_bao_khac_nhau_trong_topic": ver["alerts_topic_unique"],
            "verify_ok": v.returncode == 0,
        },
    }
    Path("reports/fault_test.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result["ket_qua"], indent=1, ensure_ascii=False))
    return v.returncode


if __name__ == "__main__":
    sys.exit(main())
