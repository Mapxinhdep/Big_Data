"""Anh huong cua cach chia du lieu toi ket qua danh gia (XGBoost, 37 dac trung, cung tham so).

    docker compose exec app python src/split_protocol.py

Ba cach chia:
  1. Theo thoi gian (cach cua do an): train den 20/03/2020, validation den 21/06/2020, test sau do.
     Lay lai ket qua da co trong reports/results/models__XGBoost__full.json (cung seed 42).
  2. Ngau nhien, phan tang theo nhan, 70/15/15 tren toan bo 1.852.394 giao dich.
  3. SMOTE tren toan bo du lieu (ty le 1:10) roi moi chia ngau nhien 70/15/15. Day la cach lam bi ro ri du lieu:
     mau gian lan tong hop sinh ra tu cung mot giao dich that roi vao ca tap huan luyen lan tap kiem tra.
Ket qua: reports/split_protocol.json
"""
import json
import time
import warnings

import numpy as np
import pandas as pd
import xgboost as xgb
from imblearn.over_sampling import SMOTE
from sklearn.model_selection import train_test_split

from common import FEATURE_SETS, FEATURES, RESULTS, evaluate

warnings.filterwarnings("ignore")
SEED = 42
COLS = FEATURE_SETS["full"]


def fit_eval(Xtr, ytr, Xva, yva, Xte, yte):
    spw = float((ytr == 0).sum() / (ytr == 1).sum())
    model = xgb.XGBClassifier(
        n_estimators=2000, learning_rate=0.05, max_depth=8, subsample=0.8, colsample_bytree=0.8, tree_method="hist",
        scale_pos_weight=spw, eval_metric="aucpr", early_stopping_rounds=100, random_state=SEED, n_jobs=12,
    )
    t = time.time()
    model.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
    met = evaluate(yva, model.predict_proba(Xva)[:, 1], yte, model.predict_proba(Xte)[:, 1])
    met["train_seconds"] = round(time.time() - t, 1)
    met["best_iteration"] = int(model.best_iteration)
    return met


def split_70_15_15(X, y):
    Xtr, Xrest, ytr, yrest = train_test_split(X, y, test_size=0.30, stratify=y, random_state=SEED)
    Xva, Xte, yva, yte = train_test_split(Xrest, yrest, test_size=0.50, stratify=yrest, random_state=SEED)
    return Xtr, ytr, Xva, yva, Xte, yte


def summary(name, met, sizes):
    keep = ["pr_auc", "roc_auc", "precision", "recall", "f1", "tp", "fp", "fn", "threshold", "train_seconds"]
    out = {"protocol": name, **{k: met[k] for k in keep if k in met}, **sizes}
    print(f"  {name:<34} PR-AUC={out['pr_auc']:.4f} P={out['precision']:.3f} R={out['recall']:.3f} F1={out['f1']:.3f} "
          f"| test {sizes['test_rows']:,} dong, {sizes['test_fraud']:,} gian lan", flush=True)
    return out


def main() -> None:
    df = pd.read_parquet(FEATURES, columns=COLS + ["is_fraud", "part"])
    X = df[COLS].to_numpy(dtype=np.float32)
    y = df["is_fraud"].to_numpy()
    results = []

    # 1. Theo thoi gian: dung lai lan chay chinh
    base = json.loads((RESULTS / "models__XGBoost__full.json").read_text(encoding="utf-8"))
    test_mask = (df["part"] == "test").to_numpy()
    results.append(summary("1. Theo thời gian (đồ án)", base, {"test_rows": int(test_mask.sum()), "test_fraud": int(y[test_mask].sum())}))

    # 2. Ngau nhien phan tang
    Xtr, ytr, Xva, yva, Xte, yte = split_70_15_15(X, y)
    met = fit_eval(Xtr, ytr, Xva, yva, Xte, yte)
    results.append(summary("2. Ngẫu nhiên 70/15/15", met, {"test_rows": len(yte), "test_fraud": int(yte.sum())}))

    # 3. SMOTE truoc khi chia (ro ri)
    Xs, ys = SMOTE(sampling_strategy=0.1, random_state=SEED).fit_resample(X, y)
    Xtr, ytr, Xva, yva, Xte, yte = split_70_15_15(Xs, ys)
    met = fit_eval(Xtr, ytr, Xva, yva, Xte, yte)
    results.append(summary("3. SMOTE trước rồi chia ngẫu nhiên", met, {"test_rows": len(yte), "test_fraud": int(yte.sum()),
                                                                       "synthetic_added": int(len(ys) - len(y))}))

    (RESULTS.parent / "split_protocol.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
