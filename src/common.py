"""Hang so va ham dung chung cho buoc tao dac trung, huan luyen va danh gia."""
import glob
import json
import os
from pathlib import Path

import numpy as np

PARQUET = "/data/parquet/sparkov"       # du lieu goc (src/prepare_data.py)
FEATURES = "/data/features/sparkov"     # dac trung (src/features.py)
SPARK_MODELS = "/data/models"           # model Spark MLlib
SCORES = Path("/data/results/scores")   # diem du doan tren tap test
RESULTS = Path("reports/results")       # 1 file JSON cho moi lan chay
MODELS = Path("models")                 # model XGBoost/LightGBM + metadata

VAL_START = "2020-03-21 00:00:00"       # 3 thang cuoi cua tap train lam validation

CATEGORIES = [
    "entertainment", "food_dining", "gas_transport", "grocery_net", "grocery_pos", "health_fitness", "home",
    "kids_pets", "misc_net", "misc_pos", "personal_care", "shopping_net", "shopping_pos", "travel",
]

# Dac trung co ban: chi dung thong tin cua chinh giao dich
BASE_FEATURES = ["log_amt", "hour", "dow", "is_night", "age", "gender_m", "log_city_pop", "dist_km"] + [f"cat_{c}" for c in CATEGORIES]

# Dac trung hanh vi: tinh tu cac giao dich TRUOC do cua cung the (cua so 1h / 24h / 7 ngay / 30 ngay)
BEHAVIOR_FEATURES = [
    "cnt_1h", "cnt_24h", "cnt_7d", "cnt_30d",
    "amt_sum_24h", "amt_mean_30d", "amt_std_30d", "amt_max_30d",
    "amt_ratio_mean_30d", "amt_z_30d", "amt_ratio_max_30d",
    "log_secs_since_prev", "night_frac_30d", "cat_cnt_30d", "merch_cnt_30d",
]

FEATURE_SETS = {"base": BASE_FEATURES, "full": BASE_FEATURES + BEHAVIOR_FEATURES}
FEATURE_SET_LABELS = {"base": "Cơ bản", "full": "Cơ bản + hành vi"}


KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
KAFKA_PACKAGE = os.environ.get("SPARK_KAFKA_PACKAGE", "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3")
TOPIC_TX, TOPIC_ALERTS = "transactions", "alerts"
STREAM_DIR = "/data/stream"                 # ket qua cham diem cua luong streaming
STREAM_SCORED = f"{STREAM_DIR}/scored"
STREAM_PROGRESS = f"{STREAM_DIR}/progress.jsonl"   # thoi gian xu ly tung micro-batch
STREAM_BOOTSTRAP = "/data/bootstrap/history_30d.pkl"  # ngoai STREAM_DIR de reset_stream.py khong xoa
CHECKPOINT = "/data/checkpoints/stream"


def spark_session(app: str, kafka: bool = False, shuffle_partitions: int = 24, cores: int | None = None):
    """cores: so luong tinh toan Spark duoc dung (None = tat ca nhan CPU cua container)."""
    from pyspark.sql import SparkSession

    builder = (
        SparkSession.builder.appName(app)
        .master(f"local[{cores or '*'}]")
        .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "4g"))
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.showConsoleProgress", "false")
    )
    if kafka:
        # Nap bo ket noi Kafka bang spark.jars (cac JAR da tai san trong image), KHONG dung spark.jars.packages.
        # Voi packages, Spark dua ca 11 JAR (58 MB, ~32.000 muc) vao sys.path cua tien trinh Python; PySpark goi
        # importlib.invalidate_caches() o dau moi task va Python phai quet lai muc luc cac JAR do: ~100-200 ms
        # cho moi task Python, tuc gan mot nua thoi gian cua moi micro-batch.
        jars = sorted(glob.glob(os.path.expanduser("~/.ivy2/jars/*.jar")))
        if jars:
            builder = builder.config("spark.jars", ",".join(jars))
        else:  # image chua co JAR: de Spark tu tai (cham hon o moi task, nhung van chay dung)
            builder = builder.config("spark.jars.packages", KAFKA_PACKAGE)
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def evaluate(y_val, s_val, y_test, s_test) -> dict:
    """Chon nguong toi da F1 tren validation, roi do tren test."""
    from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

    y_val, s_val, y_test, s_test = (np.asarray(a) for a in (y_val, s_val, y_test, s_test))
    p, r, t = precision_recall_curve(y_val, s_val)
    f1 = 2 * p[:-1] * r[:-1] / (p[:-1] + r[:-1] + 1e-12)
    thr = float(t[int(np.argmax(f1))])

    pred = s_test >= thr
    tp = int(((pred == 1) & (y_test == 1)).sum())
    fp = int(((pred == 1) & (y_test == 0)).sum())
    fn = int(((pred == 0) & (y_test == 1)).sum())
    tn = int(((pred == 0) & (y_test == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    pt, rt, _ = precision_recall_curve(y_test, s_test)
    ok = pt >= 0.9
    return {
        "pr_auc": float(average_precision_score(y_test, s_test)),
        "roc_auc": float(roc_auc_score(y_test, s_test)),
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        "recall_at_p90": float(rt[ok].max()) if ok.any() else 0.0,  # Recall cao nhat khi Precision >= 90% (tren test)
        "accuracy": (tp + tn) / len(y_test),
        "threshold": thr,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "val_pr_auc": float(average_precision_score(y_val, s_val)),
    }


def save_result(group: str, model: str, feature_set: str, metrics: dict, y_test, s_test, extra: dict | None = None) -> None:
    """Luu chi so (JSON, trong du an) va diem du doan tren test (npy, trong /data)."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    SCORES.mkdir(parents=True, exist_ok=True)
    key = f"{group}__{model}__{feature_set}".replace(" ", "_")
    record = {"group": group, "model": model, "feature_set": feature_set, **metrics, **(extra or {})}
    (RESULTS / f"{key}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    np.save(SCORES / f"{key}.npy", np.asarray(s_test, dtype=np.float32))
    np.save(SCORES / "y_test.npy", np.asarray(y_test, dtype=np.int8))
    print(
        f"  {model:<22} [{feature_set:<4}] PR-AUC={metrics['pr_auc']:.4f} ROC-AUC={metrics['roc_auc']:.4f} "
        f"P={metrics['precision']:.3f} R={metrics['recall']:.3f} F1={metrics['f1']:.3f} "
        f"R@P90={metrics['recall_at_p90']:.3f}  ({record.get('train_seconds', 0):.0f}s)",
        flush=True,
    )
