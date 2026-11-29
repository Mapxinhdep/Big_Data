"""Huan luyen XGBoost, LightGBM, Isolation Forest va thu cac cach xu ly mat can bang.

    docker compose exec app python src/train_local.py

Can chay src/features.py truoc. Ket qua: reports/results/*.json, models/.
"""
import json
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from imblearn.over_sampling import SMOTE
from imblearn.under_sampling import RandomUnderSampler
from sklearn.ensemble import IsolationForest

from common import FEATURE_SETS, FEATURES, MODELS, evaluate, save_result

SEED = 42
N_JOBS = 12


def fit_lgbm(Xtr, ytr, Xva, yva, scale_pos_weight):
    model = lgb.LGBMClassifier(
        n_estimators=2000, learning_rate=0.05, num_leaves=63, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight, random_state=SEED, n_jobs=N_JOBS, verbose=-1,
    )
    model.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="average_precision", callbacks=[lgb.early_stopping(100, verbose=False)])
    return model


def fit_xgb(Xtr, ytr, Xva, yva, scale_pos_weight):
    model = xgb.XGBClassifier(
        n_estimators=2000, learning_rate=0.05, max_depth=8, subsample=0.8, colsample_bytree=0.8, tree_method="hist",
        scale_pos_weight=scale_pos_weight, eval_metric="aucpr", early_stopping_rounds=100, random_state=SEED, n_jobs=N_JOBS,
    )
    model.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
    return model


def main() -> None:
    df = pd.read_parquet(FEATURES)
    parts = {p: df[df["part"] == p] for p in ("train", "val", "test")}
    y = {p: parts[p]["is_fraud"].to_numpy() for p in parts}
    ratio = float((y["train"] == 0).sum() / (y["train"] == 1).sum())
    print(f"train={len(y['train']):,} val={len(y['val']):,} test={len(y['test']):,}; ty le am/duong tren train = {ratio:.1f}", flush=True)
    MODELS.mkdir(exist_ok=True)
    meta = {"features": FEATURE_SETS, "thresholds": {}}

    print("== So sanh mo hinh ==", flush=True)
    for fs, cols in FEATURE_SETS.items():
        X = {p: parts[p][cols].to_numpy(dtype=np.float32) for p in parts}

        t = time.time()
        m = fit_lgbm(X["train"], y["train"], X["val"], y["val"], ratio)
        sec = time.time() - t
        met = evaluate(y["val"], m.predict_proba(X["val"])[:, 1], y["test"], s := m.predict_proba(X["test"])[:, 1])
        imp = dict(sorted(zip(cols, m.booster_.feature_importance("gain").tolist()), key=lambda kv: -kv[1]))
        save_result("models", "LightGBM", fs, met, y["test"], s, {"train_seconds": sec, "best_iteration": int(m.best_iteration_), "importance_gain": imp})
        m.booster_.save_model(str(MODELS / f"lightgbm_{fs}.txt"))
        meta["thresholds"][f"lightgbm_{fs}"] = met["threshold"]

        t = time.time()
        m = fit_xgb(X["train"], y["train"], X["val"], y["val"], ratio)
        sec = time.time() - t
        met = evaluate(y["val"], m.predict_proba(X["val"])[:, 1], y["test"], s := m.predict_proba(X["test"])[:, 1])
        save_result("models", "XGBoost", fs, met, y["test"], s, {"train_seconds": sec, "best_iteration": int(m.best_iteration)})
        m.save_model(str(MODELS / f"xgboost_{fs}.json"))
        meta["thresholds"][f"xgboost_{fs}"] = met["threshold"]

        # Khong giam sat: khong dung nhan khi huan luyen; diem bat thuong cang cao cang nghi gian lan
        t = time.time()
        iso = IsolationForest(n_estimators=200, max_samples=4096, random_state=SEED, n_jobs=N_JOBS).fit(X["train"])
        sec = time.time() - t
        met = evaluate(y["val"], -iso.score_samples(X["val"]), y["test"], s := -iso.score_samples(X["test"]))
        save_result("models", "Isolation Forest", fs, met, y["test"], s, {"train_seconds": sec})

    print("== Xu ly mat can bang (LightGBM, dac trung day du) ==", flush=True)
    cols = FEATURE_SETS["full"]
    X = {p: parts[p][cols].to_numpy(dtype=np.float32) for p in parts}
    variants = {
        "Không xử lý": lambda: (X["train"], y["train"], 1.0),
        "Trọng số lớp": lambda: (X["train"], y["train"], ratio),
        "Undersampling 1:10": lambda: (*RandomUnderSampler(sampling_strategy=0.1, random_state=SEED).fit_resample(X["train"], y["train"]), 1.0),
        "SMOTE 1:10": lambda: (*SMOTE(sampling_strategy=0.1, random_state=SEED).fit_resample(X["train"], y["train"]), 1.0),
    }
    for name, make in variants.items():
        t = time.time()
        Xtr, ytr, spw = make()
        m = fit_lgbm(Xtr, ytr, X["val"], y["val"], spw)
        sec = time.time() - t
        met = evaluate(y["val"], m.predict_proba(X["val"])[:, 1], y["test"], s := m.predict_proba(X["test"])[:, 1])
        save_result("imbalance", name, "full", met, y["test"], s, {"train_seconds": sec, "train_rows": int(len(ytr)), "train_pos": int(ytr.sum()), "best_iteration": int(m.best_iteration_)})

    (MODELS / "model_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
