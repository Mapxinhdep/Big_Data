"""Dashboard giam sat luong phat hien gian lan thoi gian thuc.

Tu chay cung `docker compose up -d` tai http://localhost:8501 (service `dashboard`).
Doc ket qua cham diem ma streaming_job.py ghi ra /data/stream/scored va tu lam moi moi 2 giay.
Chi doc cac file moi xuat hien ke tu lan lam moi truoc, nen khong cham di khi du lieu lon dan.
"""
import glob
import json
import os
import threading
import time
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from common import MODELS, STREAM_SCORED

COLS = ["trans_num", "cc_num", "ts", "amt", "category", "merchant", "is_fraud", "sent_ms", "score", "is_alert", "done_ms"]
TZ = "Asia/Ho_Chi_Minh"
REFRESH_S = 2      # chu ky lam moi
BUCKET_S = 5       # do rong moi diem tren bieu do thoi gian
WINDOW_S = 300     # bieu do thoi gian hien 5 phut gan nhat
ACTIVE_S = 10      # coi la "dang nhan du lieu" neu co ket qua trong 10 giay gan nhat

# Bang mau da kiem tra bang validate_palette.js (an toan voi nguoi mu mau), co buoc rieng cho nen toi
PALETTE = {
    "light": {"s1": "#2a78d6", "s2": "#eb6834", "ink2": "#52514e", "muted": "#898781", "grid": "#e1e0d9", "axis": "#c3c2b7"},
    "dark": {"s1": "#3987e5", "s2": "#d95926", "ink2": "#c3c2b7", "muted": "#898781", "grid": "#2c2c2a", "axis": "#383835"},
}

st.set_page_config(page_title="Giám sát gian lận", layout="wide")


def vn(x, digits=0):
    """So theo kieu Viet Nam: 1.234.567,8"""
    return f"{x:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def colors():
    try:
        return PALETTE["dark" if st.context.theme.type == "dark" else "light"]
    except Exception:
        return PALETTE["light"]


@st.cache_resource
def _store():
    return {"seen": set(), "df": pd.DataFrame(columns=COLS), "lock": threading.Lock()}


def load() -> pd.DataFrame:
    """Doc them cac file Parquet moi; neu luong vua bi reset thi bat dau lai tu dau."""
    s = _store()
    with s["lock"]:
        files = set(glob.glob(os.path.join(STREAM_SCORED, "*.parquet")))
        if not s["seen"] <= files:
            s["seen"], s["df"] = set(), pd.DataFrame(columns=COLS)
        frames = []
        for f in sorted(files - s["seen"]):
            try:
                frames.append(pd.read_parquet(f, columns=COLS))
                s["seen"].add(f)
            except Exception:
                pass  # file chua ghi xong, doc o lan lam moi sau
        if frames:
            s["df"] = pd.concat(([s["df"]] if len(s["df"]) else []) + frames, ignore_index=True)
        return s["df"]


@st.cache_data
def model_info():
    meta = json.loads((Path(MODELS) / "model_meta.json").read_text())
    return "XGBoost (37 đặc trưng)", meta["thresholds"]["xgboost_full"]


def time_chart(wide, series, palette, y_title, c, area=False):
    """Bieu do duong theo thoi gian; re chuot de doc gia tri cua moi chuoi tai thoi diem do."""
    labels = list(series.values())
    long = wide.rename(columns=series).melt(id_vars="t", value_vars=labels, var_name="Chuỗi", value_name="value")
    x = alt.X("t:T", title=None, axis=alt.Axis(format="%H:%M:%S", grid=False, tickCount=6, labelColor=c["muted"], domainColor=c["axis"], tickColor=c["axis"]))
    y = alt.Y("value:Q", title=y_title, axis=alt.Axis(format="d", gridColor=c["grid"], domain=False, ticks=False, labelColor=c["muted"], titleColor=c["ink2"]))
    color = alt.Color("Chuỗi:N", scale=alt.Scale(domain=labels, range=palette),
                      legend=alt.Legend(title=None, orient="top", symbolType="stroke", symbolStrokeWidth=2) if len(labels) > 1 else None)
    layers = []
    if area:
        layers.append(alt.Chart(long).mark_area(opacity=0.1, color=palette[0]).encode(x=x, y=y))
    layers.append(alt.Chart(long).mark_line(strokeWidth=2, strokeJoin="round", strokeCap="round").encode(x=x, y=y, color=color))
    hover = alt.selection_point(fields=["t"], nearest=True, on="pointerover", clear="pointerout", empty=False)
    tooltip = [alt.Tooltip(f"{col}:Q", title=label, format=",.0f") for col, label in series.items()] + [alt.Tooltip("t:T", title="Thời điểm", format="%H:%M:%S")]
    layers.append(
        alt.Chart(wide).mark_rule(color=c["muted"], strokeWidth=1)
        .encode(x="t:T", opacity=alt.condition(hover, alt.value(1), alt.value(0)), tooltip=tooltip).add_params(hover)
    )
    return alt.layer(*layers).properties(height=250)


def bar_chart(data, c):
    """Thanh ngang xep hang, mot mau; gia tri ghi o dau thanh."""
    base = alt.Chart(data).encode(
        y=alt.Y("Nhóm hàng:N", sort="-x", title=None, axis=alt.Axis(labelColor=c["ink2"], domain=False, ticks=False, labelLimit=160, labelOverlap=False)),
        x=alt.X("Cảnh báo:Q", title="Số cảnh báo", axis=alt.Axis(format="d", tickMinStep=1, gridColor=c["grid"], domain=False, ticks=False, labelColor=c["muted"], titleColor=c["ink2"])),
        tooltip=[alt.Tooltip("Nhóm hàng:N"), alt.Tooltip("Cảnh báo:Q", format=",.0f"), alt.Tooltip("Đúng:Q", title="Trong đó gian lận thật", format=",.0f")],
    )
    bars = base.mark_bar(cornerRadiusEnd=4, height=14, color=c["s1"])
    text = base.mark_text(align="left", dx=5, color=c["ink2"]).encode(text=alt.Text("Cảnh báo:Q", format=",.0f"))
    return (bars + text).properties(height=alt.Step(24))  # moi nhom hang 1 dong cao 24px, thanh day 14px


@st.fragment(run_every=REFRESH_S)
def live():
    df = load()
    c = colors()
    model, threshold = model_info()
    if df.empty:
        st.info("Chưa có dữ liệu. Mở hai cửa sổ terminal trong thư mục dự án và chạy lần lượt:")
        st.code("docker compose exec app python src/reset_stream.py\ndocker compose exec app python src/streaming_job.py", language="bash")
        st.code("docker compose exec app python src/producer.py --rate 500", language="bash")
        return

    n = len(df)
    last_done = int(df.done_ms.max())
    active = time.time() * 1000 - last_done < ACTIVE_S * 1000
    alerts = df[df.is_alert == 1]
    tp = int((alerts.is_fraud == 1).sum())
    fp = len(alerts) - tp
    fn = int(((df.is_alert == 0) & (df.is_fraud == 1)).sum())
    recent = df[df.done_ms > last_done - 60_000]
    lat = (recent.done_ms - recent.sent_ms).to_numpy()
    p50, p95 = np.percentile(lat, [50, 95])
    span_s = min(10.0, max(1.0, (last_done - int(df.done_ms.min())) / 1000))
    rate = int((df.done_ms > last_done - span_s * 1000).sum()) / span_s

    stamp = pd.Timestamp(last_done, unit="ms", tz="UTC").tz_convert(TZ).strftime("%H:%M:%S")
    left, right = st.columns([1, 3])
    with left:
        if active:
            st.badge("Đang nhận dữ liệu", icon=":material/sensors:", color="green")
        else:
            st.badge("Không có dữ liệu mới", icon=":material/pause_circle:", color="gray")
    right.caption(f"Kết quả mới nhất lúc {stamp} · Mô hình {model}, ngưỡng cảnh báo {vn(threshold, 3)}")

    k = st.columns(5)
    k[0].metric("Giao dịch đã xử lý", vn(n))
    k[1].metric("Cảnh báo", vn(len(alerts)), help=f"{vn(100 * len(alerts) / n, 2)}% số giao dịch")
    k[2].metric("Thông lượng", f"{vn(rate)} /giây", help=f"Trung bình {vn(span_s)} giây gần nhất")
    k[3].metric("Độ trễ trung vị", f"{vn(p50)} ms", help="Từ lúc giao dịch được gửi đến lúc chấm điểm xong, 60 giây gần nhất")
    k[4].metric("Độ trễ p95", f"{vn(p95)} ms", help="95% giao dịch có độ trễ thấp hơn mức này, 60 giây gần nhất")

    st.caption("Chất lượng cảnh báo, tính nhờ nhãn có sẵn trong dữ liệu phát lại (thực tế nhãn chỉ có sau khi điều tra)")
    q = st.columns(5)
    q[0].metric("Precision", vn(100 * tp / len(alerts), 1) + "%" if len(alerts) else "–", help="Trong số cảnh báo, bao nhiêu là gian lận thật")
    q[1].metric("Recall", vn(100 * tp / (tp + fn), 1) + "%" if tp + fn else "–", help="Trong số gian lận thật, bao nhiêu được cảnh báo")
    q[2].metric("Bắt đúng", vn(tp))
    q[3].metric("Báo động giả", vn(fp))
    q[4].metric("Bỏ sót", vn(fn))

    # Chuoi thoi gian: gom theo khoang BUCKET_S giay cua thoi diem xu ly xong, trong WINDOW_S giay gan nhat
    w = df[df.done_ms > last_done - WINDOW_S * 1000]
    bucket = (w.done_ms // (BUCKET_S * 1000)) * BUCKET_S * 1000
    g = pd.DataFrame({"bucket": bucket.to_numpy(), "lat": (w.done_ms - w.sent_ms).to_numpy()}).groupby("bucket").lat
    ts = pd.DataFrame({"rate": g.size() / BUCKET_S, "p50": g.quantile(0.5), "p95": g.quantile(0.95)}).reset_index()
    if len(ts) > 2:
        ts = ts.iloc[1:-1]  # bo khoang dau va khoang cuoi vi chua tron BUCKET_S giay, so giao dich/giay se thap gia
    ts["t"] = pd.to_datetime(ts.bucket, unit="ms", utc=True).dt.tz_convert(TZ).dt.tz_localize(None)

    a, b = st.columns(2)
    with a:
        st.markdown("**Giao dịch xử lý mỗi giây**")
        st.altair_chart(time_chart(ts, {"rate": "Giao dịch/giây"}, [c["s1"]], "giao dịch/giây", c, area=True), use_container_width=True)
    with b:
        st.markdown("**Độ trễ từ lúc gửi đến lúc chấm điểm xong (ms)**")
        st.altair_chart(time_chart(ts, {"p50": "Trung vị", "p95": "p95"}, [c["s1"], c["s2"]], "ms", c), use_container_width=True)

    by_cat = alerts.groupby("category").agg(**{"Cảnh báo": ("is_alert", "size"), "Đúng": ("is_fraud", "sum")}).reset_index().rename(columns={"category": "Nhóm hàng"})
    by_cat = by_cat.sort_values("Cảnh báo", ascending=False)
    latest = alerts.sort_values(["done_ms", "ts"], ascending=False).head(50)
    table = pd.DataFrame({
        "Thời điểm giao dịch": pd.to_datetime(latest.ts).dt.strftime("%d/%m/%Y %H:%M:%S"),
        "Thẻ": "•••• " + latest.cc_num.astype(str).str[-4:],
        "Số tiền (USD)": latest.amt,
        "Nhóm hàng": latest.category,
        "Điểm": latest.score,
        "Thực tế": np.where(latest.is_fraud == 1, "✓ Gian lận", "✗ Báo giả"),
        "Độ trễ (ms)": latest.done_ms - latest.sent_ms,
        "Cửa hàng": latest.merchant.str.replace("fraud_", "", regex=False),
    })

    a, b = st.columns([2, 3])
    with a:
        st.markdown("**Cảnh báo theo nhóm hàng**")
        if len(by_cat):
            st.altair_chart(bar_chart(by_cat, c), use_container_width=True)
        else:
            st.caption("Chưa có cảnh báo nào.")
    with b:
        st.markdown("**50 cảnh báo mới nhất**")
        st.dataframe(table, hide_index=True, height=360, use_container_width=True, column_config={
            "Số tiền (USD)": st.column_config.NumberColumn(format="%.2f"),
            "Điểm": st.column_config.NumberColumn(format="%.3f"),
            "Độ trễ (ms)": st.column_config.NumberColumn(format="%d"),
        })

    with st.expander("Số liệu của các biểu đồ dạng bảng"):
        x, y = st.columns(2)
        x.dataframe(ts.assign(**{"Thời điểm": ts.t.dt.strftime("%H:%M:%S")})[["Thời điểm", "rate", "p50", "p95"]]
                    .rename(columns={"rate": "Giao dịch/giây", "p50": "Độ trễ trung vị (ms)", "p95": "Độ trễ p95 (ms)"}).iloc[::-1],
                    hide_index=True, height=240, use_container_width=True)
        y.dataframe(by_cat.rename(columns={"Đúng": "Trong đó gian lận thật"}), hide_index=True, height=240, use_container_width=True)


st.title("Phát hiện gian lận thời gian thực")
st.caption("Kafka → Spark Structured Streaming → XGBoost → cảnh báo. Trang tự làm mới mỗi 2 giây.")
live()
