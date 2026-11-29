"""Doi chieu ket qua streaming voi ban offline tren cung giao dich (theo trans_num).

    docker compose exec app python src/verify_stream.py
    docker compose exec app python src/verify_stream.py --out reports/fault_verify.json --allow-duplicates

Kiem tra: (1) khong mat, khong trung giao dich; (2) 15 dac trung hanh vi khop voi src/features.py;
(3) diem va canh bao khop voi model offline; (4) chat luong canh bao va do tre.
Ket qua luu vao reports/stream_verify.json (hoac file chi dinh bang --out).
--allow-duplicates: dung sau thi nghiem chiu loi, khi ghi lap lai mot batch la dieu duoc phep (at-least-once);
khi do chi doi hoi khong mat giao dich va moi giao dich (sau khi bo ban trung) deu khop.
"""
import argparse
import json
import sys

import numpy as np
import pandas as pd
import xgboost as xgb
from kafka import KafkaConsumer, TopicPartition

from common import BEHAVIOR_FEATURES, FEATURE_SETS, FEATURES, KAFKA_BOOTSTRAP, MODELS, STREAM_SCORED, TOPIC_ALERTS

TOL = 1e-6


def alert_topic_stats():
    """Doc toan bo topic alerts: so ban tin va so giao dich khac nhau."""
    consumer = KafkaConsumer(bootstrap_servers=KAFKA_BOOTSTRAP, enable_auto_commit=False, consumer_timeout_ms=5000)
    tp0 = TopicPartition(TOPIC_ALERTS, 0)
    consumer.assign([tp0])
    consumer.seek_to_beginning(tp0)
    end = consumer.end_offsets([tp0])[tp0]
    start = consumer.position(tp0)
    ids = []
    if end > start:
        for msg in consumer:
            ids.append(json.loads(msg.value)["trans_num"])
            if msg.offset >= end - 1:
                break
    consumer.close()
    return end - start, len(set(ids))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(MODELS.parent / "reports" / "stream_verify.json"))
    ap.add_argument("--allow-duplicates", action="store_true")
    args = ap.parse_args()

    s = pd.read_parquet(STREAM_SCORED)
    off = pd.read_parquet(FEATURES, filters=[("part", "==", "test")]).sort_values(["unix_time", "trans_num"], kind="stable").reset_index(drop=True)
    thr = json.loads((MODELS / "model_meta.json").read_text())["thresholds"]["xgboost_full"]
    model = xgb.XGBClassifier()
    model.load_model(str(MODELS / "xgboost_full.json"))
    off["score_off"] = model.predict_proba(off[FEATURE_SETS["full"]].to_numpy(dtype=np.float32))[:, 1]

    report = {"stream_rows": len(s), "duplicates": int(s.trans_num.duplicated().sum())}
    dup = s[s.trans_num.duplicated(keep=False)]
    # cac ban ghi trung (neu co) phai giong het nhau: cung diem, cung quyet dinh canh bao
    report["duplicates_identical"] = bool(dup.groupby("trans_num")[["score", "is_alert"]].nunique().max().max() <= 1) if len(dup) else True
    s = s.drop_duplicates("trans_num")
    expected = off.iloc[: len(s)]  # producer gui theo thu tu thoi gian tu dau tap test
    report["missing_vs_expected_prefix"] = int((~expected.trans_num.isin(s.trans_num)).sum())
    m = s.merge(off, on="trans_num", suffixes=("", "_off"))
    report["matched_rows"] = len(m)

    # the co 2 giao dich cung 1 giay: thu tu giua chung khong xac dinh nen log_secs_since_prev co the hoan doi
    tie = m.duplicated(["cc_num", "unix_time"], keep=False)
    report["same_second_ties"] = int(tie.sum())
    feats = {}
    for c in BEHAVIOR_FEATURES:
        d = (m[c] - m[f"{c}_off"]).abs() / (1 + m[f"{c}_off"].abs())
        feats[c] = {"max_rel_diff": float(d.max()), "mismatch": int((d > TOL).sum()), "mismatch_excluding_ties": int((d[~tie] > TOL).sum())}
    report["features"] = feats
    report["feature_mismatch_rows_excluding_ties"] = int(sum(v["mismatch_excluding_ties"] for v in feats.values()))

    ds = (m.score - m.score_off).abs()
    report["score"] = {"max_abs_diff": float(ds.max()), "rows_diff_gt_1e-4": int((ds > 1e-4).sum())}
    alert_off = (m.score_off >= thr).astype(int)
    report["alert_disagreements"] = int((alert_off != m.is_alert).sum())

    y, a = m.is_fraud.to_numpy(), m.is_alert.to_numpy()
    tp, fp, fn = int(((a == 1) & (y == 1)).sum()), int(((a == 1) & (y == 0)).sum()), int(((a == 0) & (y == 1)).sum())
    p, r = (tp / (tp + fp) if tp + fp else 0.0), (tp / (tp + fn) if tp + fn else 0.0)
    report["alerts"] = {"fraud_in_stream": int(y.sum()), "alerts": int(a.sum()), "tp": tp, "fp": fp, "fn": fn,
                        "precision": round(p, 4), "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}

    lat = (s.done_ms - s.sent_ms).to_numpy()
    report["latency_ms"] = {k: float(np.percentile(lat, q)) for k, q in (("p50", 50), ("p95", 95), ("p99", 99), ("max", 100))}
    span = (s.done_ms.max() - s.sent_ms.min()) / 1000
    report["wall_seconds"] = round(float(span), 1)
    report["throughput_per_s"] = round(len(s) / span, 0)

    msgs, unique_ids = alert_topic_stats()
    report["alerts_topic_messages"], report["alerts_topic_unique"] = int(msgs), int(unique_ids)

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(json.dumps(report, indent=2))
    bad = {k: v for k, v in feats.items() if v["mismatch"]}
    print(json.dumps({k: v for k, v in report.items() if k != "features"}, indent=1))
    print("Dac trung lech:", json.dumps(bad) if bad else "khong co")
    ok = (report["missing_vs_expected_prefix"] == 0 and report["feature_mismatch_rows_excluding_ties"] == 0
          and report["alert_disagreements"] <= report["same_second_ties"] and report["alerts_topic_unique"] == report["alerts"]["alerts"])
    if args.allow_duplicates:
        ok = ok and report["duplicates_identical"]
    else:
        ok = ok and report["duplicates"] == 0 and report["alerts_topic_messages"] == report["alerts"]["alerts"]
    print("KET QUA:", "KHOP" if ok else "CO SAI LECH")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
