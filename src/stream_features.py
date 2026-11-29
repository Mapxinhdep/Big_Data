"""Dac trung hanh vi cho luong streaming: tinh tu lich su 30 ngay cua tung the (trang thai).

Phai cho ra cung gia tri voi add_behavior_features() trong src/features.py (ban offline dung cua so Spark).
Module nay chi dung numpy nen chay duoc trong tien trinh Python cua Spark va kiem thu doc lap.

Lich su cua 1 the la mot mang co cau truc (25 byte / giao dich), luu thang thanh bytes trong state store.
Nhom hang va cua hang duoc luu bang ma CRC32 cua ten (so nguyen) thay cho chuoi de trang thai nho va so sanh nhanh.
"""
import pickle
import sys

import numpy as np

H1, D1, D7, D30 = 3600, 86400, 7 * 86400, 30 * 86400
HIST = np.dtype([("t", "<i8"), ("amt", "<f8"), ("night", "i1"), ("cat", "<u4"), ("merch", "<u4")])
# Thu tu cot cua ma tran ket qua; phai trung voi common.BEHAVIOR_FEATURES
NAMES = ["cnt_1h", "cnt_24h", "cnt_7d", "cnt_30d", "amt_sum_24h", "amt_mean_30d", "amt_std_30d", "amt_max_30d",
         "amt_ratio_mean_30d", "amt_z_30d", "amt_ratio_max_30d", "log_secs_since_prev", "night_frac_30d", "cat_cnt_30d", "merch_cnt_30d"]
(CNT_1H, CNT_24H, CNT_7D, CNT_30D, SUM_24H, MEAN_30D, STD_30D, MAX_30D,
 RATIO_MEAN, Z_30D, RATIO_MAX, LOG_GAP, NIGHT_FRAC, CAT_CNT, MERCH_CNT) = range(len(NAMES))
_CACHE: dict = {}


def empty_history():
    return np.empty(0, HIST)


def make_history(t, amt, night, cat, merch):
    h = np.empty(len(t), HIST)
    h["t"], h["amt"], h["night"], h["cat"], h["merch"] = t, amt, night, cat, merch
    return h


def behavior_features(hist, t, amt, night, cat, merch):
    """Tinh 15 dac trung hanh vi cho cac giao dich moi cua 1 the.

    hist: lich su cua the (mang HIST, da sap theo thoi gian). Cac tham so con lai: mang cua cac giao dich moi.
    Tra ve (ma tran n x 15 theo thu tu dau vao va thu tu cot NAMES, lich su moi da cat con 30 ngay).
    Moi giao dich chi nhin thay cac giao dich co thoi diem nho hon no it nhat 1 giay.
    """
    h, n = len(hist), len(t)
    both = np.concatenate([hist, make_history(t, amt, night, cat, merch)])
    order = np.argsort(both["t"], kind="stable")
    both = both[order]
    T, A, N, C, M = (np.ascontiguousarray(both[k]) for k in ("t", "amt", "night", "cat", "merch"))
    pos = np.nonzero(order >= h)[0]      # vi tri cua giao dich moi trong day da sap
    src = order[pos] - h                  # chi so tuong ung trong dau vao
    tt = T[pos]

    hi = np.searchsorted(T, tt - 1, "right")   # cac giao dich co thoi diem <= t - 1
    lo1, lo24, lo7, lo30 = (np.searchsorted(T, tt - k, "left") for k in (H1, D1, D7, D30))

    out = np.zeros((n, len(NAMES)))
    out[src, CNT_1H], out[src, CNT_24H], out[src, CNT_7D], out[src, CNT_30D] = hi - lo1, hi - lo24, hi - lo7, hi - lo30

    for j in range(n):
        p, i, b, a = pos[j], src[j], hi[j], lo30[j]
        x = A[p]
        row = out[i]
        if b > lo24[j]:
            row[SUM_24H] = A[lo24[j]:b].sum()
        if b > a:
            w = A[a:b]
            k = b - a
            mean = w.sum() / k
            dev = w - mean
            std = np.sqrt(np.dot(dev, dev) / k)   # do lech chuan tong the, nhu stddev_pop cua Spark
            mx = w.max()
            row[NIGHT_FRAC] = N[a:b].sum() / k
            row[CAT_CNT] = np.count_nonzero(C[a:b] == C[p])
            row[MERCH_CNT] = np.count_nonzero(M[a:b] == M[p])
        else:  # chua co lich su trong 30 ngay
            mean, std, mx = x, 0.0, x
        row[MEAN_30D], row[STD_30D], row[MAX_30D] = mean, std, mx
        row[RATIO_MEAN] = x / mean
        row[Z_30D] = (x - mean) / (std + 1.0)
        row[RATIO_MAX] = x / mx
        row[LOG_GAP] = np.log1p(min(T[p] - T[p - 1], D30) if p > 0 else D30)

    return out, both[T >= T[-1] - D30]


def update_bucket(histories: dict, bootstrap: dict, cc, t, amt, night, cat, merch):
    """Xu ly 1 lo giao dich cua nhieu the trong cung 1 ngan trang thai.

    histories: {so the: lich su dang bytes} cua ngan, duoc cap nhat tai cho.
    bootstrap: {so the: mang HIST} lich su co san truoc khi luong bat dau, dung cho the chua tung xuat hien.
    Cac mang dau vao phai da sap theo (so the, thoi diem). Tra ve ma tran n x 15 theo dung thu tu dau vao.
    """
    out = np.empty((len(cc), len(NAMES)))
    starts = np.flatnonzero(np.r_[True, cc[1:] != cc[:-1]])
    ends = np.r_[starts[1:], len(cc)]
    for s, e in zip(starts, ends):
        card = int(cc[s])
        blob = histories.get(card)
        if blob is not None:
            hist = np.frombuffer(blob, dtype=HIST)
        else:
            hist = bootstrap.get(card)
            if hist is None:
                hist = empty_history()
        out[s:e], hist = behavior_features(hist, t[s:e], amt[s:e], night[s:e], cat[s:e], merch[s:e])
        histories[card] = hist.tobytes()
    return out


def _drop_jars_from_import_path() -> None:
    """Bo cac file .jar khoi duong dan import cua tien trinh Python nay.

    Spark tu them JAR spark-core vao PYTHONPATH cua tien trinh Python. O dau moi task, PySpark goi
    importlib.invalidate_caches(), va Python (tu 3.10) quet lai muc luc cua moi file zip/jar tren sys.path:
    ~60-80 ms moi task chi rieng voi JAR nay. PySpark duoc cai bang pip nen khong can JAR de import.
    """
    for p in [p for p in sys.path if p.endswith(".jar")]:
        sys.path.remove(p)
        sys.path_importer_cache.pop(p, None)


def load_model(path: str):
    """Nap model XGBoost 1 lan cho moi tien trinh Python. Moi tien trinh dung 1 luong: Spark da chay song song theo partition."""
    if path not in _CACHE:
        import xgboost as xgb

        _drop_jars_from_import_path()
        model = xgb.XGBClassifier()
        model.load_model(path)
        model.set_params(n_jobs=1)
        model.get_booster().set_param({"nthread": 1})
        _CACHE[path] = model
    return _CACHE[path]


def load_bootstrap(path: str) -> dict:
    """Lich su 30 ngay truoc khi luong bat dau, cho moi the: {cc_num: mang HIST}."""
    if path not in _CACHE:
        with open(path, "rb") as f:
            _CACHE[path] = pickle.load(f)
    return _CACHE[path]
