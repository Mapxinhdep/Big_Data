"""Tao 2 hinh chuyen biet cho bai bao khoa hoc:
1. baocao/fig_paper_arch.png  : So do kien truc tong quat he thong (phong cach hoc thuat giong Hinh 1 mau NLP).
2. baocao/fig_paper_split.png : Thong ke phan chia tap du lieu Sparkov theo thoi gian (giong Hinh 2 mau NLP).
"""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "baocao"
EDA = json.loads((ROOT / "reports" / "eda_summary.json").read_text(encoding="utf-8"))
META = json.loads((ROOT / "models" / "model_meta.json").read_text(encoding="utf-8"))
TAU = META["thresholds"]["xgboost_full"]

plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.unicode_minus"] = False


def vn(x, digits=0):
    return f"{float(x):,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def draw_box(ax, x, y, w, h, title, lines=(), fc="#FFFFFF", ec="#3B5B92",
             title_color="#1A2B4C", text_color="#2B2B2B", lw=1.4,
             title_size=8.8, body_size=7.6, radius=0.18, ls="-",
             header_bg=None, title_y_pad=0.0):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.03,rounding_size={radius}",
        facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=2
    )
    ax.add_patch(box)

    if header_bg:
        hh = min(0.46, h * 0.28)
        hdr = FancyBboxPatch(
            (x, y + h - hh), w, hh,
            boxstyle=f"round,pad=0.03,rounding_size={radius}",
            facecolor=header_bg, edgecolor=ec, linewidth=lw, zorder=3
        )
        ax.add_patch(hdr)
        ax.text(x + w / 2, y + h - hh / 2, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=title_color, zorder=4)
        if lines:
            body_text = "\n".join(lines)
            ax.text(x + w / 2, y + (h - hh) / 2, body_text, ha="center", va="center",
                    fontsize=body_size, color=text_color, linespacing=1.35, zorder=4)
    else:
        if lines:
            all_lines = [title] + list(lines)
            # Compute vertical positions
            ax.text(x + w / 2, y + h * 0.68 + title_y_pad, title,
                    ha="center", va="center", fontsize=title_size,
                    fontweight="bold", color=title_color, zorder=4)
            ax.text(x + w / 2, y + h * 0.30, "\n".join(lines),
                    ha="center", va="center", fontsize=body_size,
                    color=text_color, linespacing=1.32, zorder=4)
        else:
            ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                    fontsize=title_size, fontweight="bold", color=title_color, zorder=4)


def draw_arrow(ax, x1, y1, x2, y2, color="#37474F", lw=1.45, ls="-", rad=0.0):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=6.0,head_width=3.6",
        color=color, linewidth=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}", zorder=5
    )
    ax.add_patch(arr)


def make_arch():
    fig, ax = plt.subplots(figsize=(12.2, 6.9), dpi=300)
    ax.set_xlim(0, 16.0)
    ax.set_ylim(0, 9.2)
    ax.axis("off")

    # Background panel 1: Offline Training Pipeline (Top)
    top_bg = FancyBboxPatch(
        (0.2, 5.58), 15.6, 2.38,
        boxstyle="round,pad=0.05,rounding_size=0.22",
        facecolor="#F4F8FD", edgecolor="#5B84B1", linewidth=1.3, linestyle="--", zorder=1
    )
    ax.add_patch(top_bg)
    ax.text(0.42, 7.73, "GIAI ĐOẠN 1: LUỒNG HUẤN LUYỆN NGOẠI TUYẾN (OFFLINE TRAINING PIPELINE)",
            fontsize=8.6, fontweight="bold", color="#1E4E79", va="center", zorder=3)

    # Top title banner (Dataset)
    draw_box(
        ax, 3.3, 8.32, 9.4, 0.76,
        "BỘ DỮ LIỆU SPARKOV (Credit Card Transactions Fraud Detection)",
        ["1.852.394 giao dịch  |  9.651 gian lận (0,52%)  |  999 thẻ  |  01/01/2019 – 31/12/2020"],
        fc="#EEF3FA", ec="#2F5597", title_color="#1B365D", title_size=9.1, body_size=7.8, lw=1.6
    )

    # Clean vertical arrow from dataset banner straight down to Stage 1 top border
    draw_arrow(ax, 8.0, 8.30, 8.0, 8.00, color="#2F5597", lw=1.6)

    # Offline boxes (4 stages)
    draw_box(
        ax, 0.45, 5.82, 3.15, 1.62,
        "1. Tiền xử lý & Chia thời gian",
        ["• Chuyển CSV → Parquet", "• Sửa lệch unix_time (1 ngày)", "• Train / Val / Test theo thời gian"],
        fc="#FFFFFF", ec="#4A7EBB", header_bg="#DCE8F8", title_size=8.2, body_size=7.4
    )
    draw_box(
        ax, 4.18, 5.82, 3.55, 1.62,
        "2. Trích xuất 37 đặc trưng (Spark)",
        ["• 22 đặc trưng cơ bản (log_amt, giờ,", "  haversine, one-hot 14 nhóm hàng)", "• 15 đặc trưng hành vi (1h, 24h, 7d, 30d)"],
        fc="#FFFFFF", ec="#2E8B57", header_bg="#DAF0E4", title_color="#1A5233", title_size=8.2, body_size=7.3
    )
    draw_box(
        ax, 8.30, 5.82, 3.55, 1.62,
        "3. Huấn luyện & So sánh 6 mô hình",
        ["• LR, RF, GBT (Spark), Isolation Forest,", "  LightGBM & XGBoost (trọng số 170,4)", "• Dừng sớm trên tập Validation"],
        fc="#FFFFFF", ec="#C57B27", header_bg="#FCECD6", title_color="#7A440A", title_size=8.2, body_size=7.3
    )
    draw_box(
        ax, 12.42, 5.82, 3.12, 1.62,
        "4. Mô hình & Ngưỡng tối ưu",
        ["• Chọn XGBoost (37 đặc trưng)", f"• Tối ưu F1(val) → τ* = {vn(TAU, 4)}", "• Lưu mô hình & lịch sử 30 ngày đầu"],
        fc="#FFFFFF", ec="#8E44AD", header_bg="#EFE0F7", title_color="#53226B", title_size=8.2, body_size=7.4
    )

    draw_arrow(ax, 3.63, 6.63, 4.15, 6.63, color="#37474F")
    draw_arrow(ax, 7.76, 6.63, 8.27, 6.63, color="#37474F")
    draw_arrow(ax, 11.88, 6.63, 12.39, 6.63, color="#37474F")

    # Background panel 2: Real-Time Streaming Pipeline (Bottom)
    bot_bg = FancyBboxPatch(
        (0.2, 0.22), 15.6, 4.65,
        boxstyle="round,pad=0.05,rounding_size=0.22",
        facecolor="#FBF9F4", edgecolor="#C07A28", linewidth=1.3, linestyle="--", zorder=1
    )
    ax.add_patch(bot_bg)
    ax.text(0.42, 4.65, "GIAI ĐOẠN 2: LUỒNG XỬ LÝ THỜI GIAN THỰC (REAL-TIME STREAMING PIPELINE – DOCKER COMPOSE)",
            fontsize=8.6, fontweight="bold", color="#8A4B08", va="center", zorder=3)

    # Producer
    draw_box(
        ax, 0.45, 2.05, 2.35, 1.85,
        "Nguồn giao dịch",
        ["(Producer JSON)", "Phát lại tập Test", "theo thứ tự thời gian", "500 – 4.000 tx/s"],
        fc="#FFFFFF", ec="#D97724", header_bg="#FDE6CE", title_color="#7F3F08", title_size=8.3, body_size=7.4
    )

    # Kafka transactions
    draw_box(
        ax, 3.25, 2.05, 2.35, 1.85,
        "Apache Kafka",
        ["Topic: transactions", "6 partitions", "Khóa phân vùng:", "cc_num (số thẻ)"],
        fc="#FFFFFF", ec="#2E6DA4", header_bg="#D9EAF7", title_color="#1A4266", title_size=8.3, body_size=7.4
    )

    # Spark Structured Streaming big container
    spark_outer = FancyBboxPatch(
        (6.05, 0.55), 6.25, 3.92,
        boxstyle="round,pad=0.04,rounding_size=0.20",
        facecolor="#FFFFFF", edgecolor="#2E8B57", linewidth=1.7, zorder=2
    )
    ax.add_patch(spark_outer)
    spark_hdr = FancyBboxPatch(
        (6.05, 3.98), 6.25, 0.49,
        boxstyle="round,pad=0.04,rounding_size=0.20",
        facecolor="#D5EFE0", edgecolor="#2E8B57", linewidth=1.5, zorder=3
    )
    ax.add_patch(spark_hdr)
    ax.text(9.175, 4.225, "Apache Spark Structured Streaming (Micro-batch ~600 ms)",
            ha="center", va="center", fontsize=8.4, fontweight="bold", color="#145232", zorder=4)

    # 3 sub-blocks inside Spark
    draw_box(
        ax, 6.28, 2.75, 5.78, 1.02,
        "Bước 1: Trạng thái theo thẻ (64 ngăn băm, 4 partitions, Checkpoint)",
        ["Lịch sử 30 ngày dạng nhị phân (25 byte/tx, CRC32) → 15 đặc trưng hành vi"],
        fc="#F3FBF6", ec="#3A9666", title_color="#145232", title_size=7.6, body_size=7.2, lw=1.1, radius=0.12
    )
    draw_box(
        ax, 6.28, 1.77, 5.78, 0.78,
        "Bước 2: 22 đặc trưng cơ bản (dùng chung biểu thức Spark)",
        ["Chuẩn hóa thời gian, haversine, log_amt, one-hot 14 nhóm hàng"],
        fc="#F3F8FD", ec="#4A7EBB", title_color="#1B365D", title_size=7.7, body_size=7.2, lw=1.1, radius=0.12
    )
    draw_box(
        ax, 6.28, 0.72, 5.78, 0.85,
        f"Bước 3: Chấm điểm theo lô bằng XGBoost & So ngưỡng τ* = {vn(TAU, 4)}",
        ["Xác suất rủi ro ŷᵢ = σ(Σ fₖ(xᵢ))  |  Cảnh báo ngay nếu ŷᵢ ≥ τ*"],
        fc="#FAF4FD", ec="#8E44AD", title_color="#53226B", title_size=7.7, body_size=7.2, lw=1.1, radius=0.12
    )
    draw_arrow(ax, 9.175, 2.73, 9.175, 2.57, color="#2E8B57", lw=1.2)
    draw_arrow(ax, 9.175, 1.75, 9.175, 1.59, color="#4A7EBB", lw=1.2)

    # Output sinks (Right side)
    draw_box(
        ax, 12.88, 3.28, 2.66, 1.15,
        "Kafka: topic alerts",
        ["Cảnh báo tức thời", "(ưu tiên ghi trước)"],
        fc="#FFFFFF", ec="#C0392B", header_bg="#FADBD8", title_color="#78281F", title_size=8.1, body_size=7.3
    )
    draw_box(
        ax, 12.88, 1.92, 2.66, 1.15,
        "Kho lưu trữ Parquet",
        ["Toàn bộ giao dịch", "đã chấm điểm & độ trễ"],
        fc="#FFFFFF", ec="#2E6DA4", header_bg="#D9EAF7", title_color="#1A4266", title_size=8.1, body_size=7.3
    )
    draw_box(
        ax, 12.88, 0.55, 2.66, 1.12,
        "Bảng theo dõi Streamlit",
        ["Giám sát trực tiếp", "(làm mới mỗi 2 giây)"],
        fc="#FFFFFF", ec="#16A085", header_bg="#D1F2EB", title_color="#0E6251", title_size=8.1, body_size=7.3
    )

    # Connecting arrows in streaming stage
    draw_arrow(ax, 2.83, 2.97, 3.22, 2.97, color="#37474F")
    draw_arrow(ax, 5.63, 2.97, 6.02, 2.97, color="#37474F")
    draw_arrow(ax, 12.33, 3.85, 12.85, 3.85, color="#C0392B", lw=1.5)
    draw_arrow(ax, 12.33, 2.49, 12.85, 2.49, color="#2E6DA4", lw=1.5)
    draw_arrow(ax, 14.21, 1.90, 14.21, 1.69, color="#16A085", lw=1.4)

    # Arrow from Offline Step 4 (Model + Threshold) down into Spark container
    ax.plot([13.98, 13.98, 11.45, 11.45], [5.80, 5.23, 5.23, 4.55],
            color="#8E44AD", lw=1.5, ls="--", zorder=5)
    draw_arrow(ax, 11.45, 4.62, 11.45, 4.49, color="#8E44AD", lw=1.5)
    ax.text(12.72, 5.23, "Nạp mô hình XGBoost, ngưỡng τ* & trạng thái khởi tạo",
            ha="center", va="center", fontsize=7.3, fontweight="bold", color="#6C3483",
            bbox=dict(boxstyle="round,pad=0.22", fc="#FFFFFF", ec="#B983D4", lw=0.9), zorder=6)

    # Note at bottom-left for Checkpoint & Fault Tolerance
    ax.text(3.02, 0.95,
            "Khôi phục sau sự cố (Checkpoint):\n"
            "• Lưu offset Kafka + trạng thái 64 ngăn\n"
            "• Bảo đảm at-least-once (0 mất dữ liệu)",
            ha="center", va="center", fontsize=7.3, color="#4A4A4A", linespacing=1.35,
            bbox=dict(boxstyle="round,pad=0.35", fc="#FFFDF7", ec="#D4AC0D", lw=1.0, ls=":"), zorder=3)
    draw_arrow(ax, 4.82, 1.15, 6.03, 1.15, color="#B7950B", lw=1.2, ls=":")

    plt.tight_layout(pad=0.15)
    out_path = OUT_DIR / "fig_paper_arch.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {out_path}")


def make_split():
    # Train: 1,070,966 (6,250 fraud, 0.584%)
    # Val:   225,709 (1,256 fraud, 0.556%)
    # Test:  555,719 (2,145 fraud, 0.386%)
    splits = ["Huấn luyện\n(01/2019–03/2020)", "Validation\n(03/2020–06/2020)", "Kiểm tra\n(06/2020–12/2020)"]
    counts = [1070966, 225709, int(EDA["splits"]["test"]["rows"])]
    frauds = [6250, 1256, int(EDA["splits"]["test"]["fraud"])]
    rates = [0.584, 0.556, float(EDA["splits"]["test"]["fraud_rate_pct"])]
    colors = ["#3B5B92", "#2E8B7A", "#66B266"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.8), dpi=300,
                                   gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Left: Sample count by temporal split (like Hinh 2 in NLP paper)
    bars1 = ax1.bar(splits, [c / 1e6 for c in counts], color=colors, width=0.56, edgecolor="none", zorder=3)
    ax1.set_title("Số lượng giao dịch theo tập chia thời gian", fontsize=10.5, fontweight="bold", pad=10, color="#1B2631")
    ax1.set_ylabel("Số giao dịch (triệu)", fontsize=9.5, color="#333333")
    ax1.set_xlim(-0.62, 2.62)
    ax1.set_ylim(0, 1.34)
    ax1.grid(axis="y", color="#E0E0E0", linestyle="-", linewidth=0.8, zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.tick_params(axis="x", labelsize=8.5)
    ax1.tick_params(axis="y", labelsize=8.8)

    for bar, c, f, r in zip(bars1, counts, frauds, rates):
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.03,
                 f"{vn(c)}\n({vn(f)} gian lận | {vn(r, 3)}%)",
                 ha="center", va="bottom", fontsize=7.7, fontweight="bold", color="#222222")

    # Right: Overall class imbalance
    tot = int(EDA["total"]["rows"])
    tot_fraud = int(EDA["total"]["fraud"])
    tot_legit = tot - tot_fraud
    bars2 = ax2.barh(["Gian lận\n(Lớp 1)", "Hợp lệ\n(Lớp 0)"],
                     [tot_fraud / 1e6, tot_legit / 1e6],
                     color=["#E05A2B", "#2B6CB0"], height=0.45, zorder=3)
    ax2.set_title("Mất cân bằng lớp toàn bộ dữ liệu (191 : 1)", fontsize=10.5, fontweight="bold", pad=10, color="#1B2631")
    ax2.set_xlabel("Số giao dịch (triệu)", fontsize=9.5, color="#333333")
    ax2.set_xlim(0, 2.65)
    ax2.grid(axis="x", color="#E0E0E0", linestyle="-", linewidth=0.8, zorder=0)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.tick_params(labelsize=8.8)

    ax2.text(tot_fraud / 1e6 + 0.06, 0, f"{vn(tot_fraud)} (0,52%)", va="center", ha="left",
             fontsize=8.6, fontweight="bold", color="#C0392B")
    ax2.text(tot_legit / 1e6 + 0.06, 1, f"{vn(tot_legit)}\n(99,48%)", va="center", ha="left",
             fontsize=8.6, fontweight="bold", color="#1B4F72")

    plt.tight_layout(w_pad=2.2)
    out_path = OUT_DIR / "fig_paper_split.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {out_path}")


if __name__ == "__main__":
    make_arch()
    make_split()
