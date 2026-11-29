"""Chay lai XGBoost va LightGBM voi nhieu seed de uoc luong do dao dong cua ket qua.

    docker compose exec app python src/train_seeds.py
    docker compose exec app python src/train_seeds.py --seeds 42 1 2

Cung tham so voi src/train_local.py; seed anh huong toi viec lay mau dong va cot khi dung tung cay.
Moi lan chay chon nguong tren validation (toi da F1) roi do tren test, giong src/train_local.py.
Ket qua: reports/seeds.json (tung lan chay) va reports/seeds_summary.csv (trung binh, do lech chuan).
"""
import argparse
import json
import time
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb

from common import FEATURE_SETS, FEATURES, RESULTS, evaluate

warnings.filterwarnings("ignore")
N_JOBS = 12
METRICS = ["pr_auc", "roc_auc", "precision", "recall", "f1", "recall_at_p90", "tp", "fp", "fn"]


def fit_lgbm(Xtr, ytr, Xva, yva, spw, seed):
    model = lgb.LGBMClassifier(
        n_estimators=2000, learning_rate=0.05, num_leaves=63, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        scale_pos_weight=spw, random_state=seed, n_jobs=N_JOBS, verbose=-1,
    )
    model.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="average_precision", callbacks=[lgb.early_stopping(100, verbose=False)])
    return model, int(model.best_iteration_)


def fit_xgb(Xtr, ytr, Xva, yva, spw, seed):
    model = xgb.XGBClassifier(
        n_estimators=2000, learning_rate=0.05, max_depth=8, subsample=0.8, colsample_bytree=0.8, tree_method="hist",
        scale_pos_weight=spw, eval_metric="aucpr", early_stopping_rounds=100, random_state=seed, n_jobs=N_JOBS,
    )
    model.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
    return model, int(model.best_iteration)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[42, 1, 2, 3, 4])
    args = ap.parse_args()

    df = pd.read_parquet(FEATURES)
    parts = {p: df[df["part"] == p] for p in ("train", "val", "test")}
    y = {p: parts[p]["is_fraud"].to_numpy() for p in parts}
    ratio = float((y["train"] == 0).sum() / (y["train"] == 1).sum())

    runs = []
    for fs in ("full", "base"):
        X = {p: parts[p][FEATURE_SETS[fs]].to_numpy(dtype=np.float32) for p in parts}
        for name, fit in (("XGBoost", fit_xgb), ("LightGBM", fit_lgbm)):
            for seed in args.seeds:
                t = time.time()
                model, best_iter = fit(X["train"], y["train"], X["val"], y["val"], ratio, seed)
                sec = time.time() - t
                met = evaluate(y["val"], model.predict_proba(X["val"])[:, 1], y["test"], model.predict_proba(X["test"])[:, 1])
                runs.append({"model": name, "feature_set": fs, "seed": seed, "best_iteration": best_iter, "train_seconds": round(sec, 1),
                             "val_pr_auc": met["val_pr_auc"], **{k: met[k] for k in METRICS}})
                print(f"  {name:<8} [{fs}] seed={seed:<3} PR-AUC={met['pr_auc']:.4f} P={met['precision']:.3f} R={met['recall']:.3f} "
                      f"F1={met['f1']:.3f} ({sec:.0f}s)", flush=True)

    (RESULTS.parent / "seeds.json").write_text(json.dumps(runs, indent=2), encoding="utf-8")
    r = pd.DataFrame(runs)
    g = r.groupby(["model", "feature_set"])[METRICS]
    summary = g.mean().add_suffix("_mean").join(g.std(ddof=1).add_suffix("_std")).join(g.size().rename("runs")).reset_index()
    summary.round(4).to_csv(RESULTS.parent / "seeds_summary.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 220)
    show = ["model", "feature_set", "runs"] + [f"{m}_{s}" for m in ("pr_auc", "precision", "recall", "f1") for s in ("mean", "std")]
    print(summary[show].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
