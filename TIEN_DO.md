# TIẾN ĐỘ ĐỒ ÁN — Real-time Fraud Detection

> File này ghi lại nhóm đã làm gì, đang ở đâu và bước tiếp theo là gì.
> **Mỗi lần quay lại sau khi nghỉ: đọc mục "Bắt đầu lại sau khi nghỉ" và "Việc tiếp theo".**
> Cập nhật file này vào cuối mỗi buổi làm việc.
> Hướng dẫn cách hoạt động và cách chạy dự án (cho người mới, cho Toàn, cho lúc demo): [HUONG_DAN.md](HUONG_DAN.md).

## Thông tin chung

- **Môn:** Introduction to Big Data — GV: TS. Bùi Thanh Hùng (IUH)
- **Đề tài:** #12 Real-time fraud detection
- **Cần nộp:** (1) Báo cáo theo `MauBaocaoBigData.docx`, (2) Source code, (3) Bài báo theo mẫu `BaiBaoNLP_Nhom23_Project21.pdf`
- **Nhóm:** bạn + Phạm Ngọc Toàn *(chưa có MSSV, lớp)*
- **Hạn nộp:** *(chưa biết)*

## Trạng thái các bước

| # | Bước | Trạng thái | Ghi chú |
|---|---|---|---|
| 0 | Phân tích đề, chốt ý tưởng và kế hoạch | ✅ Xong (11/11/2026) | Xem mục "Quyết định đã chốt" |
| 1 | Dựng môi trường Docker | ✅ Xong (15/11/2026) | Smoke test Kafka → Spark thành công |
| 2 | Tải dữ liệu và EDA | ✅ Xong (15/11/2026) | Xem mục "Kết quả EDA" |
| 3 | Tạo đặc trưng và huấn luyện offline | ✅ Xong (15/11/2026) | Xem mục "Kết quả huấn luyện" |
| 4 | Pipeline real-time (producer + Spark Streaming) | ✅ Xong (15/11/2026) | Khớp bản offline trên toàn bộ tập test; xem "Kết quả streaming" |
| 5 | Dashboard và đo hiệu năng | ✅ Xong (16/11/2026) | Độ trễ trung vị ~0,7–0,85 giây; xem "Dashboard và hiệu năng" |
| 6 | Viết báo cáo (.docx theo mẫu) | 🟡 Bản nháp 2 (22/11/2026) | `BaoCao_RealTimeFraudDetection.docx` + `.pdf`, 58 trang, đã có kết quả P1; còn chỗ trống cho nhóm điền, xem "Báo cáo (bước 6)" |
| 7 | Viết bài báo | ⬜ Chưa làm | |

## Việc tiếp theo

Phần code và thực nghiệm đã xong, kể cả nhóm P1 (xong 22/11/2026, xem "Kết quả P1"). Báo cáo đã dựng lại với số liệu mới. Danh sách dưới đây lấy từ lần rà soát ngày 22/11/2026 (xem mục "Rà soát 22/11/2026").

**Thứ tự nên làm:** nhóm P1 đã xong nên số liệu sẽ không đổi nữa, trừ khi chạy lại thí nghiệm. Dựng lại báo cáo vẫn ghi đè mọi chỉnh sửa tay trong file Word, nên tốt nhất nhóm gửi tên, MSSV, lời cảm ơn, nội dung làm việc nhóm để đưa vào script trong `baocao/`; khi đó lần dựng nào cũng giữ nguyên các phần này.

**P0 — bắt buộc trước khi nộp**
1. Hỏi thầy/lớp: hạn nộp, hình thức nộp, bài báo tiếng Việt hay tiếng Anh, có demo/thuyết trình không. *(nhóm)*
2. ✅ Ghim chặt phiên bản thư viện, thêm `.dockerignore`, tạo file nén V2 *(Claude, 22/11/2026)*. ⬜ Toàn chạy lại dự án trên máy Toàn theo `HUONG_DAN.md` (mục 5–7) và báo lại: lệnh nào lỗi, `smoke_test.py` có in `THANH CONG`, `verify_stream.py` có in `KHOP` không. *(Toàn)*
3. Họ tên, MSSV, lớp, khóa; viết lại Lời cảm ơn; mục Làm việc nhóm; cột Tự chấm. *(nhóm)* Khi có tên, sửa luôn thuộc tính Tác giả của file Word (hiện là `BuiHung`, lấy từ file mẫu) trong `build_report.py`.
4. Bài báo theo mẫu (bước 7). *(Claude soạn nháp, nhóm duyệt)*
5. Chụp lại ảnh dashboard độ phân giải cao (Hình 1.11 hiện rộng 800px).
6. Bộ câu hỏi – trả lời để chuẩn bị vấn đáp; cả nhóm nắm được toàn bộ nội dung.

**P1 — ✅ xong 22/11/2026** (kết quả ở mục "Kết quả P1")
7. ✅ Sửa lệch `unix_time`, chạy lại đặc trưng → huấn luyện → đối chiếu luồng.
8. ✅ Thêm 6 tài liệu 2020–2025 và bảng so sánh với kết quả đã công bố trên Sparkov.
9. ✅ Phân tích lỗi trên tập test (số tiền, giờ, nhóm hàng, giá trị tiền chặn được, theo tháng).
10. ✅ Thí nghiệm mở rộng: kích thước dữ liệu ×1/×2/×5/×10, số luồng CPU 2/4/8/12 (dữ liệu gốc, ×5, luồng streaming).
11. ✅ Kiểm thử chịu lỗi: giết job giữa chừng, chạy lại từ checkpoint, đối chiếu.
12. ✅ Chạy 5 seed cho XGBoost/LightGBM.

**P2 — tùy chọn**
- XGBoost huấn luyện phân tán bằng `xgboost.spark`; bộ dữ liệu thứ hai (PaySim); một mô hình học sâu (MLP hoặc autoencoder) làm đối chứng; SMOTENC thay SMOTE; tinh chỉnh tham số Spark MLlib; chế độ demo không cần Kaggle (giấy phép CC0 cho phép kèm mẫu dữ liệu nhỏ); đổi chữ Courier trong báo cáo sang Times New Roman.

**File nén gửi nhóm:** `BTL_BigData_V2.zip` (khoảng 10 MB, Windows Explorer hiển thị khoảng 10.500 KB; Claude tạo ngày 22/11/2026; giải nén ra một thư mục `BTL_BigData_V2/`). Gồm 111 file: mã nguồn, model, kết quả (`reports/`), báo cáo 58 trang (`.docx` + `.pdf`), mẫu `MauBaocaoBigData.docx`, `README.md`, `HUONG_DAN.md`, `TIEN_DO.md`, `Dockerfile`, `docker-compose.yml`, `requirements.txt`, `constraints.txt`, `.dockerignore`, và thư mục trống `data/sparkov/` để đặt CSV khi tải tay. Không có token Kaggle, CSV dữ liệu, `__pycache__`. Script đóng gói `dong_goi.py` (thư mục gốc, không nằm trong file nén) chỉ gói một danh sách cố định và từ chối mọi file nằm trong `data/`, file token hoặc file lớn hơn 50 MB. Tạo bản sau: thêm file mới (ví dụ bài báo) vào danh sách trong script, rồi `py -I -X utf8 dong_goi.py . BTL_BigData_V3.zip BTL_BigData_V3`.
Bản cũ `BTL_BigData_V1.zip` (16/11) và thư mục `BTL_BigData_V1/` còn trong dự án: số liệu trước nhóm P1, thư viện chưa ghim, không nên gửi nữa.

## Bắt đầu lại sau khi nghỉ

```bash
# 1. Mở Docker Desktop, rồi trong thư mục dự án:
docker compose up -d

# 2. Kiểm tra môi trường (mất khoảng 30 giây, phải in "KET QUA: THANH CONG")
docker compose exec app python src/smoke_test.py

# 3. Khi xong việc (KHÔNG thêm -v, vì -v xóa luôn volume dữ liệu Parquet)
docker compose down
```

Dựng lại dữ liệu từ đầu (máy mới, hoặc lỡ xóa volume):

```bash
docker compose exec app python src/download_data.py   # cần token tại ~/.kaggle/access_token
docker compose exec app python src/prepare_data.py    # CSV -> Parquet trong /data
docker compose exec app python src/eda.py             # số liệu + biểu đồ
docker compose exec app python src/features.py        # đặc trưng + chia train/val/test (~35 giây)
docker compose exec app python src/train_local.py     # XGBoost, LightGBM, Isolation Forest, mất cân bằng (~7 phút)
docker compose exec app python src/train_spark.py     # LR, RF, GBT trên Spark MLlib (~5 phút)
docker compose exec app python src/plot_results.py    # bảng CSV + biểu đồ model_*.png
```

Chạy luồng real-time (2 cửa sổ terminal), rồi mở dashboard http://localhost:8501 để xem trực tiếp:

```bash
docker compose exec app python src/reset_stream.py           # xóa topic, checkpoint, kết quả cũ
docker compose exec app python src/streaming_job.py          # cửa sổ 1: đợi dòng "Dang chay"; Ctrl+C để dừng
docker compose exec app python src/producer.py --rate 500    # cửa sổ 2: 500 giao dịch/giây; thêm --limit N để gửi N giao dịch
docker compose exec app python src/verify_stream.py          # đối chiếu với bản offline (sau khi producer xong)
```

Producer luôn phát từ đầu tập test, nên **phải chạy `reset_stream.py` trước mỗi lần phát lại**, nếu không giao dịch sẽ bị trùng.
Để demo trước thầy nên dùng `--rate 500`: cả tập test chạy khoảng 18 phút, đủ thời gian trình bày.

Đo hiệu năng và vẽ lại biểu đồ (khoảng 11 phút cho mỗi lần chạy `benchmark.py`; đừng dùng máy cho việc nặng khác trong lúc đo):

```bash
docker compose exec app python src/benchmark.py --tag optimized --drain
docker compose exec app python src/plot_benchmark.py
```

- Dashboard: http://localhost:8501 (container `fraud-dashboard`, tự chạy cùng `docker compose up -d`)
- JupyterLab: http://localhost:8888 (không cần mật khẩu, chỉ truy cập được từ máy này)
- Spark UI (khi có job đang chạy): http://localhost:4040
- Kafka: trong container dùng `kafka:9092`, từ Windows dùng `localhost:29092`
- Chạy lệnh Python bất kỳ: `docker compose exec app python <file>`
- Thư mục dự án được gắn vào `/workspace` trong container, sửa file trên Windows là container thấy ngay.
- Sau khi sửa `requirements.txt` hoặc `Dockerfile`: `docker compose build app` rồi `docker compose up -d`.
- Máy này **không cần build lại** sau khi ghim phiên bản ngày 22/11: image `fraud-app:latest` hiện có đúng các phiên bản đã ghim. Build lại tốn khoảng 6 phút và thêm khoảng 4 GB ổ đĩa. Ổ C chỉ còn khoảng 12 GB trống.

## Quyết định đã chốt

- **Kiến trúc:** Giả lập giao dịch → Kafka → Spark Structured Streaming (đặc trưng hành vi theo thẻ + chấm điểm bằng model) → topic `alerts` + dashboard Streamlit.
- **Dữ liệu chính:** Sparkov (1.852.394 giao dịch, đã kiểm tra trên file thật). **Phụ:** PaySim (~6,3 triệu dòng, chưa tải) hoặc sinh thêm bằng tool Sparkov để thử khả năng mở rộng.
- **Nơi để dữ liệu:** CSV gốc ở `data/sparkov/` (Windows). Spark **chỉ đọc/ghi** ở `/data` (volume Docker `fraud-data`): Parquet tại `/data/parquet/sparkov`, checkpoint streaming sau này cũng đặt ở `/data`.
- **Mô hình so sánh:** Logistic Regression, Random Forest, GBT (Spark MLlib), XGBoost/LightGBM, Isolation Forest; chạy có/không có đặc trưng hành vi (ablation).
- **Độ đo:** Precision, Recall, F1, ROC-AUC, PR-AUC (chính); throughput và độ trễ p50/p95.
- **Nguyên tắc:** mọi con số trong báo cáo phải là kết quả chạy thật.

## Môi trường (bước 1)

| Thành phần | Phiên bản |
|---|---|
| Kafka | `apache/kafka:3.8.0`, 1 node KRaft (container `fraud-kafka`) |
| App image | `fraud-app:latest` (dựng 15/11/2026): Python 3.11.18, OpenJDK 17.0.21 (container `fraud-app`) |
| Ghim phiên bản (22/11) | Image gốc `python:3.11.18-slim-bookworm@sha256:a83ba18a…` (đúng mã sha256 mà lần build 15/11 dùng, lấy từ lịch sử build); `requirements.txt` ghim 15 thư viện dùng trực tiếp; `constraints.txt` = `pip freeze` của image (137 gói). Đã kiểm tra: `pip install --dry-run` trong image không phải cài hay đổi gói nào, `pip check` sạch. Chưa build lại từ đầu để thử (ổ C chỉ còn khoảng 12 GB trống) |
| PySpark | 3.5.3 + connector `spark-sql-kafka-0-10_2.12:3.5.3` (đã tải sẵn trong image) |
| ML | scikit-learn 1.5.2, XGBoost 2.1.4, LightGBM 4.7.0, imbalanced-learn 0.12.4, pandas 2.2.3 |
| Dashboard | container `fraud-dashboard`: cùng image, chạy Streamlit 1.67.0, chỉ đọc volume dữ liệu |
| Khác | JupyterLab, kafka-python 2.0.2 |
| Máy | 16 GB RAM, 12 luồng; Docker được cấp 8 GB. Spark driver đặt 4 GB (`SPARK_DRIVER_MEMORY`) |

Sự cố đã gặp và cách xử lý:
- Python trên máy là 3.14, quá mới cho PySpark → chạy mọi thứ trong container Python 3.11.
- LightGBM báo thiếu `libgomp.so.1` → đã thêm `libgomp1` vào `Dockerfile`.
- Spark đọc CSV song song từ thư mục Windows (mount `9p`) báo `Cannot allocate memory` dù RAM còn trống → thêm volume `fraud-data` gắn vào `/data`; `src/prepare_data.py` chép CSV vào đó rồi chuyển sang Parquet.

## Kết quả EDA (bước 2)

Chi tiết: `reports/eda_summary.json`; biểu đồ: `reports/figures/eda_01..07_*.png`.

| Chỉ số | Giá trị |
|---|---|
| Tổng giao dịch | 1.852.394 (train 1.296.675; test 555.719) |
| Gian lận | 9.651 = **0,521%** (train 0,579%; test 0,386%), tỷ lệ 1 : 191 |
| Thời gian | 01/01/2019 → 31/12/2020; train/test đã **chia theo thời gian** tại 21/06/2020 |
| Chất lượng | Không có giá trị thiếu, không trùng `trans_num`, 21 cột |
| Thực thể | 999 thẻ, 693 cửa hàng, 14 nhóm hàng, 51 bang |
| Giao dịch mỗi thẻ | trung vị 1.471, nhỏ nhất 6, lớn nhất 4.392 |

Phát hiện chính:
- **Số tiền:** gian lận trung vị 389,57 USD, hợp lệ 47,25 USD. Tỷ lệ gian lận 7,8% ở khoảng 250–500 USD và ~21–22% từ 500 USD trở lên; chỉ 0,011% ở khoảng 50–100 USD.
- **Giờ:** 84,6% gian lận rơi vào 22h–03h, trong khi khung giờ này chỉ chiếm 23,5% giao dịch. Tỷ lệ 2,6% lúc 22–23h, ~1,3% lúc 0–3h, ~0,1% các giờ còn lại.
- **Nhóm hàng:** cao nhất `shopping_net` 1,59%, `misc_net` 1,30%, `grocery_pos` 1,27%; thấp nhất `home`, `health_fitness` 0,15%.
- **Khoảng cách khách hàng – cửa hàng không phân biệt được hai lớp** (trung vị 78,1 km so với 78,2 km) → không nên kỳ vọng vào đặc trưng này.
- **976/999 thẻ từng bị gian lận** → không thể đánh giá kiểu "thẻ chưa từng thấy"; chia theo thời gian là cách đúng.
- Tỷ lệ gian lận theo tháng dao động 0,19%–1,04% → có trôi phân bố theo thời gian, đáng đưa vào báo cáo.
- Tuổi, giới tính, thứ trong tuần chỉ khác nhau ít (0,39%–0,69%).

Hệ quả cho bước 3: số tiền + giờ + nhóm hàng đã là tín hiệu rất mạnh, nên baseline sẽ cao. Đóng góp của đặc trưng hành vi phải được chứng minh bằng ablation trên **PR-AUC và Recall ở mức Precision cố định**, không phải Accuracy hay ROC-AUC.

Sửa lại so với ước lượng trước khi có file: số cửa hàng là 693 (đã nói ~800).

**Phát hiện thêm (22/11/2026):** cột `unix_time` không khớp hoàn toàn với `trans_date_trans_time`. 928.083 dòng lệch 220.924.800 giây (2.557 ngày), còn 924.311 dòng trong khoảng 28/02/2019 – 28/02/2020 lệch 220.838.400 giây (2.556 ngày). Có vẻ bộ sinh dữ liệu lùi 7 năm theo lịch và vướng năm nhuận. Hệ quả: thời gian tính theo `unix_time` nhảy 1 ngày quanh 01/03/2019 và chồng 1 ngày quanh 29/02/2020, làm lệch nhẹ đặc trưng hành vi của tập huấn luyện và vài ngày đầu tập validation. Tập test (từ 21/06/2020) và cửa sổ 30 ngày trước nó nằm trọn trong một mức lệch, nên kết quả test và luồng real-time không bị ảnh hưởng.

## Kết quả huấn luyện (bước 3)

Bảng: `reports/results_models.csv`, `results_ablation.csv`, `results_imbalance.csv`. Biểu đồ: `reports/figures/model_01..06_*.png`. Chi tiết từng lần chạy: `reports/results/*.json`.

**Cách làm**
- Chia theo thời gian: train 1.070.966 dòng (đến 20/03/2020), validation 225.709 (21/03–21/06/2020), test 555.719 (21/06–31/12/2020).
- 22 đặc trưng cơ bản (chỉ từ giao dịch hiện tại) + 15 đặc trưng hành vi (từ các giao dịch **trước đó** của cùng thẻ, cửa sổ 1h/24h/7 ngày/30 ngày). Không dùng nhãn gian lận của quá khứ. Danh sách ở `src/common.py`.
- Ngưỡng quyết định chọn trên validation (tối đa F1), mọi số dưới đây đo trên **test**.
- Các mô hình có giám sát đều dùng trọng số lớp (170,4 cho lớp gian lận).

**So sánh mô hình (tập test, 2.145 gian lận / 555.719)**

Số liệu dưới đây là của lần huấn luyện lại ngày 22/11/2026, sau khi sửa lệch `unix_time` (xem "Kết quả EDA").

| Mô hình | Đặc trưng | PR-AUC | ROC-AUC | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Isolation Forest | cơ bản | 0,077 | 0,883 | 0,141 | 0,177 | 0,157 |
| Isolation Forest | đầy đủ | 0,099 | 0,932 | 0,087 | 0,444 | 0,146 |
| Logistic Regression (Spark) | cơ bản | 0,238 | 0,921 | 0,447 | 0,339 | 0,386 |
| Logistic Regression (Spark) | đầy đủ | 0,317 | 0,984 | 0,377 | 0,699 | 0,490 |
| Random Forest (Spark) | cơ bản | 0,779 | 0,990 | 0,770 | 0,719 | 0,743 |
| Random Forest (Spark) | đầy đủ | 0,878 | 0,996 | 0,886 | 0,770 | 0,824 |
| GBT (Spark) | cơ bản | 0,740 | 0,996 | 0,683 | 0,766 | 0,722 |
| GBT (Spark) | đầy đủ | 0,894 | 0,997 | 0,861 | 0,816 | 0,838 |
| LightGBM | cơ bản | 0,867 | 0,996 | 0,871 | 0,769 | 0,817 |
| LightGBM | đầy đủ | 0,963 | 0,999 | 0,966 | 0,912 | 0,938 |
| XGBoost | cơ bản | 0,883 | 0,998 | 0,877 | 0,782 | 0,827 |
| **XGBoost** | **đầy đủ** | **0,975** | 0,999 | 0,957 | 0,918 | 0,937 |

**Nhận xét chính**
- **Đặc trưng hành vi cải thiện mọi mô hình.** PR-AUC tăng 0,09–0,15 ở các mô hình cây (XGBoost 0,883 → 0,975; GBT Spark 0,740 → 0,894).
- Với XGBoost đầy đủ: bắt được 1.969/2.145 gian lận, 89 báo động giả, bỏ sót 176; ngưỡng 0,7135. Bản cơ bản: bắt 1.677, 236 báo động giả, bỏ sót 468.
- XGBoost đầy đủ cũng đứng đầu trên validation (PR-AUC 0,986), nên chọn mô hình không dựa vào tập test.
- ROC-AUC và Accuracy gần như không phân biệt được mô hình → báo cáo dùng PR-AUC, Precision, Recall, F1.
- Đặc trưng quan trọng nhất của LightGBM: `log_amt`, `amt_sum_24h`, `is_night`. Nhóm hành vi chiếm 26,9% tổng gain.
- Mô hình Spark MLlib và Isolation Forest dao động khi thứ tự dữ liệu đổi: so với lần chạy 15/11, GBT cơ bản đổi từ 0,782 sang 0,740 dù đặc trưng cơ bản không đổi.

**Xử lý mất cân bằng (LightGBM, đặc trưng đầy đủ)**

| Cách | PR-AUC | Precision | Recall | F1 |
|---|---|---|---|---|
| Không xử lý | 0,971 | 0,942 | 0,912 | 0,927 |
| Trọng số lớp | 0,963 | 0,966 | 0,912 | 0,938 |
| Undersampling 1:10 | 0,970 | 0,945 | 0,918 | 0,931 |
| SMOTE 1:10 | 0,978 | 0,962 | 0,921 | 0,941 |

Khoảng chênh (0,963–0,978) cùng cỡ với dao động của LightGBM khi chỉ đổi seed (0,963–0,971), nên chưa đủ cơ sở nói SMOTE tốt hơn.

**Hạn chế cần ghi trong báo cáo**
- So sánh giữa Spark MLlib và XGBoost/LightGBM chưa công bằng hoàn toàn: RF Spark 60 cây, GBT Spark 80 vòng với tham số cố định; XGBoost/LightGBM tối đa 2.000 cây có early stopping trên validation. Chưa tinh chỉnh siêu tham số cho mô hình nào.
- Chỉ XGBoost và LightGBM được chạy lại 5 seed (xem "Kết quả P1"); các mô hình khác mới chạy một lần.
- Dữ liệu giả lập, quy luật gian lận đơn giản nên điểm số cao hơn thực tế.
- Tỷ lệ gian lận ở test (0,386%) thấp hơn train (0,584%).

**Model đã lưu**
- `models/xgboost_{base,full}.json`, `models/lightgbm_{base,full}.txt`, `models/model_meta.json` (danh sách đặc trưng + ngưỡng).
- Spark MLlib: `/data/models/` trong volume (`prep_*`, `logistic_regression_*`, `random_forest_*`, `gbt_*`).

## Kết quả streaming (bước 4)

Chi tiết lần chạy toàn bộ tập test: `reports/stream_verify.json`.

**Kiến trúc đã hiện thực (bản hiện tại, sau khi tối ưu ở bước 5)**
- `src/producer.py`: phát lại tập test theo thứ tự thời gian vào topic `transactions` (6 partition, khóa = số thẻ để giữ thứ tự theo thẻ), chỉnh được tốc độ, gắn `sent_ms` để đo độ trễ.
- `src/streaming_job.py`, mỗi micro-batch:
  1. Đọc JSON từ Kafka.
  2. Bước có trạng thái (`applyInPandasWithState`): giữ lịch sử 30 ngày của từng thẻ và tính 15 đặc trưng hành vi (`src/stream_features.py`). Các thẻ được gom vào **64 ngăn** theo mã băm số thẻ; trạng thái của một ngăn là từ điển {số thẻ: lịch sử}. Lịch sử là mảng nhị phân 25 byte/giao dịch.
  3. Đặc trưng cơ bản bằng **chính hàm Spark của bản offline** (`features.add_base_features`).
  4. Chấm điểm XGBoost theo lô (`mapInPandas`), ngưỡng lấy từ `models/model_meta.json` (hiện là 0,7135).
  5. Gửi cảnh báo vào topic `alerts` trước, rồi ghi mọi giao dịch ra `/data/stream/scored` (một file Parquet mỗi batch).
- Trạng thái ban đầu: 30 ngày cuối của dữ liệu lịch sử (train + val) cho từng thẻ, tạo tự động ở lần chạy đầu (`/data/bootstrap/history_30d.pkl`).
- Model dùng khi chạy: `/data/models/xgboost_full.ubj`, bản sao nhị phân của `models/xgboost_full.json` chỉ gồm 998 cây đến vòng lặp tốt nhất; dự đoán giống hệt bản JSON (lệch 0,0 trên 20.000 dòng thử), nạp trong 27 ms thay vì 255 ms.
- `src/verify_stream.py`: đối chiếu với bản offline theo `trans_num`. `src/reset_stream.py`: xóa để chạy lại.

**Đối chiếu trên toàn bộ tập test (555.719 giao dịch)**

Lần chạy mới nhất: 22/11/2026, sau khi sửa lệch `unix_time` và huấn luyện lại, phát 3.000 giao dịch/giây (các lần 15/11 và 16/11 với model cũ cũng khớp hoàn toàn).

| Kiểm tra | Kết quả |
|---|---|
| Số giao dịch ra / vào | 555.719 / 555.719, không trùng, không mất |
| 15 đặc trưng hành vi so với offline | Khớp (sai lệch tương đối < 1e-6), trừ 18 dòng nêu dưới |
| Điểm so với model offline | Lệch lớn nhất 9,2e-5; không dòng nào lệch quá 1e-4 |
| Quyết định cảnh báo | 0 khác biệt |
| Cảnh báo | 2.058 = 1.969 đúng + 89 sai; bỏ sót 176 → Precision 0,957, Recall 0,918, F1 0,937 (**trùng bảng offline**) |
| Bản tin trong topic `alerts` | 2.058 (2.058 cảnh báo khác nhau) |
| Độ trễ lần chạy này | trung vị 871 ms, p95 1.379 ms |

18 dòng lệch ở `log_secs_since_prev` đều là trường hợp một thẻ có 2 giao dịch **cùng một giây** (48 dòng như vậy trong tập test): thứ tự giữa chúng không xác định nên giá trị hoán đổi giữa hai dòng. Không làm thay đổi cảnh báo nào.

Hiệu năng: xem mục "Dashboard và hiệu năng (bước 5)".

**Lưu ý kỹ thuật**
- `PYTHONPATH=/workspace/src` đặt trong `docker-compose.yml` để tiến trình Python của Spark import được `stream_features` (model và bootstrap được nạp một lần cho mỗi tiến trình).
- Ghi Parquet trong `foreachBatch` là at-least-once: nếu job chết giữa batch rồi chạy lại từ checkpoint thì batch đó có thể bị ghi hai lần. Chưa gặp trong các lần chạy; `verify_stream.py` có kiểm tra trùng.
- Mỗi micro-batch ghi một file Parquet nhỏ (294 file, 76 MB cho cả tập test ở 3.000 giao dịch/giây; tốc độ gửi càng thấp thì càng nhiều file). Đủ cho demo; chạy lâu dài thì cần gộp file định kỳ.
- Đổi `--buckets`, `--shuffle-partitions` hoặc `--state-store` thì phải chạy `reset_stream.py`, vì trạng thái cũ không còn dùng được.
- Nhãn `is_fraud` đi kèm bản tin chỉ để đánh giá, không dùng khi chấm điểm.

## Dashboard và hiệu năng (bước 5)

Số liệu: `reports/benchmark.csv`, `reports/benchmark/*.json`. Biểu đồ: `reports/figures/bench_01_latency.png`, `bench_02_batch_time.png`. Ảnh dashboard: `reports/figures/dashboard_01_tong_quan.jpg`, `dashboard_02_canh_bao.jpg`.

**Dashboard** (`dashboard/app.py`, http://localhost:8501)
- Đọc kết quả chấm điểm trong `/data/stream/scored`, tự làm mới mỗi 2 giây, chỉ đọc các file mới.
- Hiển thị: số giao dịch đã xử lý, số cảnh báo, thông lượng, độ trễ trung vị và p95 (60 giây gần nhất); Precision, Recall, số bắt đúng / báo động giả / bỏ sót (tính nhờ nhãn có sẵn trong dữ liệu phát lại); biểu đồ thông lượng và độ trễ theo thời gian; cảnh báo theo nhóm hàng; bảng 50 cảnh báo mới nhất.
- Đã kiểm tra trên trình duyệt khi luồng chạy 3.000 giao dịch/giây, ở cả giao diện sáng và tối, không có lỗi console.

**Cách đo** (`src/benchmark.py`)
- Mỗi tốc độ: xóa trạng thái → bật job → producer gửi ở tốc độ cố định 70 giây → bỏ 10 giây đầu (khởi động) → thống kê 60 giây còn lại.
- Độ trễ chấm điểm = lúc chấm điểm xong − lúc producer gửi, tính trên mọi giao dịch. Độ trễ cảnh báo = lúc bản tin cảnh báo được ghi vào Kafka − lúc gửi, chỉ các giao dịch bị cảnh báo.
- "Trước tối ưu" là mã của bước 4 (chấm điểm theo từng thẻ, 12 partition, trigger 1 giây). "Sau tối ưu" là mã hiện tại.
- Năng lực tối đa: nạp sẵn cả tập test vào Kafka rồi mới bật job (tối đa 100.000 bản tin mỗi batch).

**Kết quả (một máy 12 luồng, Docker 8 GB; Kafka, Spark, producer và dashboard chạy chung)**

| Tốc độ gửi | Độ trễ trung vị trước → sau | Độ trễ p95 trước → sau | Thời gian mỗi batch trước → sau |
|---|---|---|---|
| 500 /giây | 2.803 → **689 ms** | 4.394 → **966 ms** | 2.638 → 537 ms |
| 1.000 /giây | 2.743 → **712 ms** | 4.304 → **993 ms** | 2.600 → 554 ms |
| 2.000 /giây | 2.980 → **767 ms** | 4.572 → **1.076 ms** | 2.827 → 594 ms |
| 4.000 /giây | 3.263 → **851 ms** | 5.052 → **1.215 ms** | 3.108 → 658 ms |

- Độ trễ cảnh báo sau tối ưu: trung vị 683–858 ms, p95 948–1.299 ms (trước: trung vị 3.744–4.565 ms).
- Gửi nhanh nhất có thể: bản tối ưu nhận 10.865 giao dịch/giây, độ trễ trung vị 1.295 ms, p95 1.816 ms, không tồn đọng. Bản cũ chỉ nhận được 6.833 giao dịch/giây (producer và job tranh CPU) với trung vị 3.758 ms. Hai con số này **không so sánh trực tiếp được** vì tốc độ gửi khác nhau.
- Năng lực tối đa khi xử lý dữ liệu tồn: 27.328 giao dịch/giây (trước: 22.113).
- Chạy cả tập test ở 3.000 giao dịch/giây: trung vị 811 ms, p95 1.280 ms, p99 3.781 ms. p99 cao là do khoảng 10 giây khởi động đầu tiên (nạp model, khởi tạo tiến trình Python).

**Các bước tối ưu và tác dụng đo được** (ở 2.000 giao dịch/giây; mỗi dòng là một lần đo nhanh 20 giây, nên số hơi khác bảng 60 giây ở trên)

| Thay đổi | Mỗi batch | Độ trễ trung vị |
|---|---|---|
| Bản bước 4 | ~2.830 ms | 2.980 ms |
| Chấm điểm theo lô thay vì theo từng thẻ; bước có trạng thái chỉ nhận 8 cột, trả 2 cột; trạng thái nhị phân gọn; chạy batch liên tục thay cho trigger 1 giây | ~1.450 ms | 1.866 ms |
| Gom thẻ vào 64 ngăn trạng thái (64 lần gọi Python mỗi batch thay vì gần 1.000) | ~830 ms | 1.091 ms |
| Nạp bộ kết nối Kafka bằng `spark.jars` thay cho `spark.jars.packages` | ~645 ms | 825 ms |
| Bỏ JAR spark-core khỏi đường dẫn import của tiến trình Python | ~600 ms | 760 ms |

Hai dòng cuối là phát hiện đáng ghi vào báo cáo: PySpark gọi `importlib.invalidate_caches()` ở đầu mỗi task, và từ Python 3.10 lệnh này quét lại mục lục của mọi file zip/jar trên `sys.path`. Với `spark.jars.packages`, Spark đưa cả 11 JAR của bộ kết nối Kafka (58 MB, 31.969 mục) vào `sys.path` của tiến trình Python, tốn khoảng 100 ms mỗi lần quét (đo riêng trong một tiến trình). JAR spark-core do Spark tự thêm tốn thêm 55–78 ms.

**Đã thử nhưng không có tác dụng**
- Tăng số partition trạng thái: 8 partition chậm hơn 4 (759 ms so với 600 ms mỗi batch).
- RocksDB state store: không nhanh hơn state store mặc định.
- Kích thước trạng thái: chạy với trạng thái rỗng cho cùng thời gian, nên đây không phải điểm nghẽn.
- Tùy chọn TCP (`TCP_NODELAY`, `TCP_QUICKACK`) trên kết nối Spark–Python: không đổi.

**Hạn chế cần ghi trong báo cáo**
- Mọi thứ chạy trên một máy, nên producer, Kafka và Spark tranh CPU với nhau. Mỗi tốc độ chỉ đo một lần 60 giây.
- Độ trễ còn khoảng 0,6 giây mỗi batch là chi phí cố định của mô hình micro-batch (lập kế hoạch, ghi checkpoint, hai lần ghi dữ liệu). Muốn dưới 100 ms phải dùng công nghệ xử lý từng sự kiện (ví dụ Flink) thay cho micro-batch.
- Dữ liệu chỉ có 999 thẻ nên mỗi batch chạm gần như mọi thẻ; hệ thống thật có hàng triệu thẻ và mỗi batch chỉ chạm một phần nhỏ.
- Gom thẻ theo ngăn là đánh đổi: giảm số lần gọi Python nhưng mỗi batch phải ghi lại toàn bộ trạng thái của ngăn. Số ngăn phải tăng theo số thẻ.
- Khoảng 10 giây đầu sau khi bật job chậm hơn hẳn (khởi động).

## Kết quả P1 (22/11/2026)

Lệnh chạy lại: `HUONG_DAN.md` mục 7, "Các thí nghiệm bổ sung". Mọi số dưới đây đã vào báo cáo (mục 1.5.5–1.5.10).

**Nhiều seed** (`src/train_seeds.py`; seed 42, 1, 2, 3, 4; kết quả `reports/seeds_summary.csv`, `reports/seeds.json`)

| Mô hình | Đặc trưng | PR-AUC (TB ± độ lệch chuẩn) | Precision | Recall | F1 |
|---|---|---|---|---|---|
| XGBoost | đầy đủ | **0,9756 ± 0,0005** | 0,964 | 0,913 | 0,938 |
| LightGBM | đầy đủ | 0,9686 ± 0,0036 | 0,968 | 0,910 | 0,938 |
| XGBoost | cơ bản | 0,8825 ± 0,0011 | 0,876 | 0,780 | 0,825 |
| LightGBM | cơ bản | 0,8686 ± 0,0054 | 0,873 | 0,771 | 0,819 |

- XGBoost có PR-AUC cao hơn LightGBM ở cả 5 seed, nhưng F1 tại ngưỡng đã chọn gần như bằng nhau.
- Mức tăng nhờ đặc trưng hành vi (0,09–0,10) lớn hơn nhiều lần độ lệch chuẩn (≤ 0,0054).

**Cách chia dữ liệu** (`src/split_protocol.py`; XGBoost 37 đặc trưng, cùng tham số; `reports/split_protocol.json`)

| Cách chia | PR-AUC | Precision | Recall | F1 |
|---|---|---|---|---|
| Theo thời gian (cách của đồ án) | 0,975 | 0,957 | 0,918 | 0,937 |
| Ngẫu nhiên, phân tầng 70/15/15 | 0,988 | 0,972 | 0,946 | 0,959 |
| SMOTE trên toàn bộ dữ liệu rồi mới chia | 1,000 | 0,999 | 0,998 | 0,998 |

Chia ngẫu nhiên và SMOTE trước khi chia làm kết quả cao hơn thực tế; giải thích được vì sao các bài đã công bố trên Sparkov đạt khoảng 0,99.

**Phân tích lỗi** (`src/analyze_errors.py`; `reports/error_analysis.json`, `figures/err_01_recall.png`, `err_02_monthly.png`)
- Chặn được 96,1% giá trị tiền gian lận (1.089.111 / 1.133.325 USD), cao hơn tỷ lệ theo số giao dịch (91,8%).
- Bỏ sót chủ yếu là giao dịch nhỏ: recall 60,2–83,0% ở các khoảng dưới 250 USD, 95,7–97,8% từ 250 USD trở lên.
- Ban đêm (22h–3h) recall 94,4%, ban ngày (4h–21h) 78,1%.
- Nhóm hàng khó nhất: `travel` 52,5%, `food_dining` 53,7%; dễ nhất `grocery_pos` 99,8%.
- Theo tháng: recall từ 86,4% (12/2020) đến 94,9% (11/2020); precision 94,9–96,9%. Tháng 6/2020 chỉ có 10 ngày cuối.

**Chịu lỗi** (`src/fault_test.py`; `reports/fault_test.json`, `reports/fault_verify.json`)
- Producer gửi 120.000 giao dịch ở 2.000/giây; giây thứ 35 job bị giết bằng SIGKILL (đã chấm 37.200 giao dịch); 10 giây sau bật lại, job chạy tiếp từ checkpoint.
- Kết quả: 0 giao dịch mất, 0 bản ghi trùng, 446 cảnh báo đều khác nhau trong topic `alerts`, đặc trưng và cảnh báo khớp offline. Giao dịch đến lúc job tắt phải chờ lâu nhất 32,9 giây.
- Không có bản trùng vì batch đang dở lúc bị giết chưa kịp ghi kết quả; về nguyên tắc vẫn có thể trùng (at-least-once), script có kiểm tra.

**Khả năng mở rộng** (`src/scale_test.py`, `src/plot_benchmark.py`; `reports/scaling/batch.jsonl`, `reports/scaling.csv`, `figures/bench_03_scaling.png`)

Máy: Intel Core i5-11400H, 6 nhân vật lý / 12 luồng; Docker 8 GB; Spark driver 4 GB. Cách đo cuối: tắt AQE gộp partition, 48 partition cho mỗi bản dữ liệu; một cấu hình đo nhiều lần thì lấy trung vị.

| Thí nghiệm | Cấu hình | Thời gian (giây) | Giao dịch/giây | Ghi tạm xuống đĩa |
|---|---|---|---|---|
| Kích thước, 12 luồng | ×1 (1,85 triệu; 3 lần đo: 19,3–33,0) | 19,5 | 94.995 | 0 |
| | ×2 (3 lần đo: 49,1–65,2) | 59,2 | 62.581 | 0 |
| | ×5 (2 lần đo: 204,7–224,6) | 214,6 | 43.149 | 1.760 MB |
| | ×10 (18,5 triệu) | 384,2 | 48.214 | 3.173 MB |
| Số luồng, dữ liệu gốc | 2 / 4 / 8 / 12 luồng | 29,9 / 21,7 / 18,3 / 19,5 | | 0 |
| Số luồng, dữ liệu ×5 | 2 / 4 / 8 / 12 luồng | 180,7 / 167,8 / 185,9 / 214,6 | | 0 / 739 / 1.654 / 1.760 MB |
| Streaming, năng lực tối đa | 2 / 4 / 8 / 12 luồng | | 20.847 / 26.516 / 29.550 / 29.445 | |

- Dữ liệu gấp 10 lần thì thời gian gấp 19,7 lần: từ ×5, Spark phải ghi tạm xuống đĩa; ở ×10, có tiến trình chờ đĩa 64% thời gian (dưới 5% ở dữ liệu gốc).
- Trên ×5, quá 4 luồng thì chậm đi: thêm tác vụ đồng thời → mỗi tác vụ ít bộ nhớ hơn → ghi tạm xuống đĩa nhiều hơn (thời gian chờ đĩa 32,5% → 68,5%).
- Streaming ngừng tăng sau 8 luồng: mỗi micro-batch chỉ có 6 tác vụ đọc Kafka và 4 tác vụ trạng thái/chấm điểm.
- Lần đo 12 luồng (29.445/giây) cao hơn số 27.328 đo ngày 16/11 cho cùng cấu hình → mức dao động giữa các lần đo.

Sự cố trong lúc đo (đã ghi vào báo cáo như một bài học):
- 48 partition cố định + AQE tự gộp: ×10 hết bộ nhớ (`SparkOutOfMemoryError` ở bước tính cửa sổ), 2 lần; log ở `reports/scaling/loi_x10_48partition.txt`.
- Tăng partition nhưng vẫn để AQE gộp (khối tới 64 MB): ×2 (96 partition) và ×5 (240 partition) cũng hết bộ nhớ. Tắt gộp thì mọi lần chạy hoàn thành.
- Lượt đo đầu (AQE gộp, 48 partition: ×1 24,8 s, ×2 37,4 s, ×5 90,9 s; dữ liệu gốc 2/4/8 luồng 29,2/22,1/21,0 s) giữ ở `reports/scaling/batch_lan1_aqe_gop.jsonl`, không dùng trong báo cáo.
- Hai lần đo bị chồng lên nhau (một chuỗi lệnh vẫn chạy sau khi đã dừng) đã bị bỏ khỏi `batch.jsonl`.
- Máy Windows chỉ còn khoảng 1,2 GB RAM trống trong lúc đo (Docker 8 GB, Zalo, Chrome, OneDrive...) nên ổ đĩa nghẽn và thời gian dao động mạnh. Lần sau muốn số đo ổn định: tắt bớt ứng dụng, khởi động lại container `app` trước khi đo.

## Báo cáo (bước 6)

Tệp: `BaoCao_RealTimeFraudDetection.docx` (để nộp và sửa) và `BaoCao_RealTimeFraudDetection.pdf` (bản xem trước), 58 trang (bản dựng 22/11/2026 lúc 17:19, sau nhóm P1). Bản 16/11 (47 trang) đã sao lưu trong thư mục scratchpad của phiên làm việc, không nằm trong dự án.

**Cách dựng**
- `baocao/build_report.py` mở `MauBaocaoBigData.docx`, giữ trang bìa, style, đầu trang, trang cam đoan, trang đánh giá và bảng tự đánh giá của mẫu, rồi sinh phần còn lại. Mọi con số trong bảng và trong câu chữ được **đọc trực tiếp** từ `reports/` (không chép tay).
- `baocao/finalize.ps1` mở file bằng Microsoft Word thật để cập nhật mục lục, danh mục hình/bảng, số trang, rồi xuất PDF. (Trên máy này ProgID `Word.Application` trỏ tới WPS Office, nên script tự chạy `WINWORD.EXE` rồi gắn vào.)
- `baocao/docx_helpers.py`: hàm dựng đoạn văn, bảng, hình, công thức (Equation của Word), sơ đồ bằng hình khối của Word, trích dẫn tự đánh số.

```bash
py baocao/build_report.py
powershell -ExecutionPolicy Bypass -File baocao/finalize.ps1 -Docx BaoCao_RealTimeFraudDetection.docx -Pdf BaoCao_RealTimeFraudDetection.pdf
```

**Cảnh báo:** chạy lại `build_report.py` sẽ **ghi đè** file Word, mất mọi chỉnh sửa tay. Chỉ chạy lại khi số liệu thay đổi; nếu đã sửa tay thì sao lưu trước.

**Nội dung**
- Phần mở đầu (số trang La Mã): Lời cảm ơn, Cam đoan, Đánh giá của giảng viên, Tóm tắt (1 trang, không hình/bảng).
- Mục lục, Danh mục ký hiệu và chữ viết tắt, Danh mục hình (15), Danh mục bảng (19).
- Chương 1 theo đúng khung mẫu 1.1–1.6; 11 công thức đánh số (1.1)–(1.11); hình 1.1 (mô hình tổng quát) **vẽ bằng hình khối của Word**, sửa được trong Word.
- 1.2.2 phân tích 6 công trình (tên bài, tác giả, năm, phương pháp, dữ liệu, kết quả, hạn chế) + bảng tóm tắt.
- Mục 1.5 có thêm (22/11): 1.5.5 độ ổn định qua 5 seed, 1.5.6 cách chia dữ liệu và so sánh với kết quả đã công bố, 1.5.7 phân tích lỗi, 1.5.8 thí nghiệm chịu lỗi, 1.5.9 khả năng mở rộng, 1.5.10 giải thích kết quả.
- Làm việc nhóm, Tài liệu tham khảo (21, đánh số theo thứ tự trích dẫn), Phụ lục (cấu trúc mã nguồn, cách chạy, số liệu hiệu năng đầy đủ), Tự đánh giá.

**Tài liệu tham khảo:** 21 tài liệu (15 ban đầu + 6 tài liệu 2020–2025 thêm ngày 22/11), đều đã kiểm tra tên, tác giả, nơi đăng, năm qua tìm kiếm trên mạng. Riêng bài SCARFF đã đọc toàn văn (bản arXiv) để lấy số liệu (8.356.811 giao dịch, 0,4% gian lận, cụm 10 máy, 200 giao dịch/giây, lô 240 giây). Các bài khác chỉ đọc được tóm tắt/mô tả, nên phần mô tả trong 1.2.2 chỉ nêu những gì tóm tắt xác nhận. Dữ liệu Kaggle được ghi theo tên tài khoản `kartik2112` vì không xác minh được họ tên người đăng.

**Chỗ còn để trống** (in trong ngoặc vuông): họ tên, MSSV (bìa chính, bìa phụ, chữ ký cam đoan), lớp, khóa; nội dung mục Làm việc nhóm; cột "Tự chấm". Ngày ký cam đoan và ngày đánh giá giữ nguyên như mẫu để điền tay.

## Rà soát 22/11/2026

> Ghi lại tình trạng **trước** khi làm nhóm P1; số liệu trong mục này là của lần huấn luyện trước khi sửa `unix_time`. Phần lớn điểm yếu về thực nghiệm (một seed, chưa phân tích lỗi, chưa so sánh với kết quả đã công bố, chưa kiểm chứng chịu lỗi, chưa thí nghiệm mở rộng, tài liệu cũ, lệch `unix_time`) đã được xử lý trong nhóm P1. Điểm "Tái lập" đã xử lý ở bản V2 (ghim phiên bản, `.dockerignore`, 22/11/2026).

**Điểm mạnh**
- Hệ thống chạy thật từ đầu đến cuối (Kafka → Spark Structured Streaming → XGBoost → cảnh báo → dashboard), dựng lại bằng Docker Compose.
- Đánh giá chặt: chia theo thời gian, đặc trưng chỉ nhìn quá khứ, không dùng nhãn quá khứ, ngưỡng chọn trên validation, PR-AUC làm độ đo chính, ablation 6 mô hình × 2 bộ đặc trưng. Xếp hạng mô hình trên validation trùng với test (XGBoost đứng đầu cả hai: 0,987 và 0,976).
- Đối chiếu từng giao dịch giữa luồng và bản offline trên 555.719 giao dịch: cảnh báo trùng khớp hoàn toàn.
- Tối ưu hiệu năng có đo đạc, tìm được nguyên nhân gốc, giảm độ trễ khoảng 4 lần; ghi cả những hướng đã thử không hiệu quả.
- Báo cáo bám đúng mẫu (1.1–1.6, công thức/hình/bảng đánh số theo chương, sơ đồ vẽ bằng Word); số liệu đọc thẳng từ kết quả chạy; tài liệu đã kiểm chứng.

**Điểm yếu**
- Sản phẩm: bài báo chưa có; báo cáo còn chỗ trống, Lời cảm ơn chưa phải lời của nhóm; code mới chạy trên một máy, `HUONG_DAN.md` chưa chạy thử lại.
- Tính "dữ liệu lớn": 1,85 triệu dòng (khoảng 500 MB), Spark chạy cục bộ một máy, chưa có thí nghiệm mở rộng; mô hình tốt nhất huấn luyện bằng pandas, không phân tán.
- Tài liệu tham khảo cũ: bài nghiên cứu mới nhất năm 2018 (mẫu yêu cầu chọn tài liệu mới); chỉ đọc toàn văn 1 bài (SCARFF).
- Thực nghiệm: một bộ dữ liệu giả lập; mỗi cấu hình chạy một lần; chưa tinh chỉnh tham số; so sánh Spark MLlib với XGBoost/LightGBM chưa công bằng; SMOTE áp lên cột one-hot; chưa có mô hình học sâu; chưa so sánh với kết quả đã công bố; chưa phân tích lỗi.
- Dữ liệu: lệch `unix_time` nói ở mục "Kết quả EDA", không phát hiện ở bước EDA.
- Hệ thống: chịu lỗi được nêu là yêu cầu nhưng chưa kiểm chứng; ghi kết quả at-least-once; giả định giao dịch của một thẻ đến đúng thứ tự.
- Tái lập: `requirements.txt` để mở phiên bản một số thư viện (Streamlit, Kaggle, Matplotlib, Seaborn, JupyterLab) và image gốc `python:3.11-slim-bookworm` không ghim; file nén V1 thiếu `.dockerignore`.
- Báo cáo: ảnh dashboard mờ; mã nguồn trong câu dùng chữ Courier; số hình/bảng nhắc trong câu là chữ tĩnh, chèn hình mới trong Word phải tự đánh số lại.
- Quan sát chưa đưa vào báo cáo: PR-AUC của mọi mô hình giảm từ validation sang test (XGBoost 0,987 → 0,976; GBT 0,939 → 0,900), dấu hiệu phân bố thay đổi theo thời gian.

## Cấu trúc thư mục

```
docker-compose.yml   Kafka + app + dashboard
Dockerfile           image fraud-app (image gốc ghim theo sha256)
.dockerignore        chỉ gửi requirements.txt và constraints.txt cho Docker khi build
requirements.txt     thư viện Python dùng trực tiếp (ghim ==)
constraints.txt      phiên bản mọi thư viện phụ thuộc (pip freeze của image)
src/                 mã nguồn
  common.py            hằng số, đường dẫn, hàm đánh giá, tạo phiên Spark
  download_data.py, prepare_data.py, eda.py            dữ liệu và EDA
  features.py, train_local.py, train_spark.py          đặc trưng và huấn luyện
  producer.py, streaming_job.py, stream_features.py    luồng real-time
  verify_stream.py, reset_stream.py, benchmark.py      đối chiếu, chạy lại, đo hiệu năng
  train_seeds.py, split_protocol.py, analyze_errors.py nhiều seed, cách chia dữ liệu, phân tích lỗi
  fault_test.py, scale_test.py                         chịu lỗi, khả năng mở rộng
  plotstyle.py, plot_results.py, plot_benchmark.py     biểu đồ (một kiểu chung, bảng màu đã kiểm tra)
  smoke_test.py                                        kiểm tra môi trường
dashboard/app.py     dashboard Streamlit
baocao/              script dựng báo cáo Word (build_report.py, docx_helpers.py, finalize.ps1, requirements.txt)
BTL_BigData_V2.zip   file nén gửi nhóm (bản V1 cũ còn để lại); dong_goi.py là script tạo file nén
BaoCao_RealTimeFraudDetection.docx / .pdf   báo cáo
notebooks/           (trống)
data/                dữ liệu gốc CSV (không đưa vào image)
models/              model đã huấn luyện
reports/             bảng CSV/JSON kết quả; figures/ chứa hình cho báo cáo và bài báo
*.pdf, *.docx        đề bài và mẫu của thầy
```

## Câu hỏi còn mở

- Họ tên, MSSV, lớp, khóa của các thành viên? (báo cáo đang để trống, nhóm tự điền trong Word)
- Hạn nộp?
- Báo cáo đã viết bằng tiếng Việt như mẫu; bài báo cũng viết tiếng Việt?
- Toàn đã đồng ý chốt Sparkov chưa?

## Nhật ký

- **11/11/2026** — Đọc 5 file trong folder và tin nhắn nhóm. Đề xuất ý tưởng + kế hoạch 7 bước.
- **15/11/2026** — Phân tích câu hỏi của Toàn về bộ Sparkov (dựa trên kiến thức sẵn có, chưa có file). Dựng xong Docker: Kafka + app, build image, smoke test gửi 100 bản tin qua Kafka và Spark Streaming đọc đủ 100/100.
- **15/11/2026 (tiếp)** — Người dùng tạo token Kaggle và tự lưu vào `~/.kaggle/access_token`. Tải Sparkov bằng Kaggle API (giấy phép CC0), chuyển sang Parquet trong volume `fraud-data`, chạy EDA bằng Spark: 1.852.394 giao dịch, 0,521% gian lận, 7 biểu đồ.
- **15/11/2026 (tiếp)** — Bước 3: tạo 22 + 15 đặc trưng bằng Spark, chia train/val/test theo thời gian, huấn luyện 6 mô hình × 2 bộ đặc trưng và 4 cách xử lý mất cân bằng. Tốt nhất: XGBoost đầy đủ, PR-AUC 0,976, F1 0,936 trên test.
- **15/11/2026 (tiếp)** — Bước 4: producer + Spark Structured Streaming có trạng thái theo thẻ. Phát lại toàn bộ 555.719 giao dịch test: đặc trưng, điểm và cảnh báo khớp bản offline (1.947 đúng / 68 sai / 198 sót). Độ trễ p50 4,2 giây, chưa tối ưu. Sau lần chạy đầy đủ có chạy thử lại 30.000 giao dịch, nên `/data/stream/scored` hiện chỉ chứa 30.000 dòng; số liệu đầy đủ nằm trong `reports/stream_verify.json`.
- **16/11/2026** — Bước 5: dashboard Streamlit (service `dashboard`), script đo hiệu năng, tối ưu streaming job. Độ trễ trung vị ở 2.000 giao dịch/giây giảm từ 2.980 ms xuống 767 ms; năng lực tối đa 27.328 giao dịch/giây. Tìm ra nguyên nhân gốc của chi phí cố định mỗi batch (PySpark quét lại các JAR trên đường dẫn import ở mỗi task). Bản tối ưu khớp bản offline trên toàn bộ tập test; `reports/stream_verify.json` và `/data/stream/scored` hiện là của lần chạy này (555.719 dòng, 3.000 giao dịch/giây). Vẽ lại toàn bộ biểu đồ EDA và mô hình theo một kiểu chung: bỏ biểu đồ hai trục tung, hợp lệ = xanh, gian lận = cam.
- **16/11/2026 (tiếp)** — Bước 6: dựng báo cáo 47 trang từ mẫu của thầy bằng script, mở bằng Word để cập nhật mục lục và xuất PDF. Tra cứu và kiểm chứng 15 tài liệu tham khảo. Để trống tên, MSSV, lớp, khóa, mục Làm việc nhóm và cột Tự chấm cho nhóm điền.
- **16/11/2026 (tiếp)** — Viết `HUONG_DAN.md`: kiến trúc, cách hoạt động từng phần, cài đặt từ máy mới, chạy demo, kiểm chứng, đo hiệu năng, dựng báo cáo, tham số dòng lệnh, xử lý sự cố. Lúc viết Docker Desktop đang tắt nên chưa chạy thử lại các lệnh; nội dung dựa trên các lần chạy trước và mã nguồn hiện tại.
- **16/11/2026 19:14** — Người dùng tự tạo file nén `BTL_BigData_V1.zip` để gửi nhóm (yêu cầu tạo file nén gửi Claude bị dừng giữa chừng).
- **22/11/2026** — Kiểm tra tiến độ: từ 16/11 không có thay đổi nào trong dự án ngoài file nén; file báo cáo vẫn là bản dựng ngày 16/11 (chưa điền tên, MSSV). Bước 7 chưa bắt đầu. Docker Desktop đang tắt.
- **22/11/2026 (tiếp)** — Rà soát toàn bộ điểm mạnh, yếu: kiểm tra xếp hạng mô hình trên validation (trùng với test), phiên bản thư viện, năm tài liệu tham khảo, các câu về chịu lỗi trong báo cáo; phát hiện lệch `unix_time` trong dữ liệu gốc. Viết lại "Việc tiếp theo" thành P0/P1/P2.
- **22/11/2026 (tiếp, đến 17:20)** — Làm xong nhóm P1: sửa `unix_time`, huấn luyện lại (XGBoost PR-AUC 0,975, F1 0,937), đối chiếu luồng lại trên toàn bộ tập test (khớp), 6 tài liệu mới, 5 script mới (`train_seeds.py`, `split_protocol.py`, `analyze_errors.py`, `fault_test.py`, `scale_test.py`), chạy đủ các thí nghiệm (xem "Kết quả P1"). Thí nghiệm mở rộng gặp `SparkOutOfMemoryError` ở ×10, phải tắt AQE gộp partition và chia 48 partition mỗi bản; máy thiếu RAM nên đo lặp và lấy trung vị. Dựng lại báo cáo: 58 trang, 15 hình, 19 bảng, 21 tài liệu; sửa `finalize.ps1` (đọc thuộc tính sau khi đóng tài liệu và để Word hỏi lưu khi thoát làm script treo).
- **22/11/2026 (tiếp, buổi tối)** — Làm phần Claude của P0 mục 2:
  - Ghim image gốc theo mã sha256. Lịch sử build của Docker cho thấy lần build 15/11 dùng đúng mã này, hiện là `python:3.11.18-slim-bookworm`.
  - `requirements.txt` ghim 15 thư viện bằng `==`, có thêm `altair` vì dashboard import trực tiếp. `constraints.txt` chứa 137 gói, đúng `pip freeze` của image; container đang chạy không có gói cài thêm.
  - `.dockerignore` chuyển sang cách chỉ cho phép `requirements.txt` và `constraints.txt` (build context còn 3,8 kB). Bản cũ chỉ loại `__pycache__` ở thư mục gốc.
  - Thêm `baocao/requirements.txt` (python-docx 1.2.0, lxml 6.1.3).
  - Đã kiểm tra: `pip install --dry-run` trong image không phải cài gói nào, `pip check` sạch, `docker build --check` không cảnh báo, thử build context chỉ thấy 2 file. Chưa build lại image từ đầu vì ổ C chỉ còn 11,9 GB trống; lần chạy trên máy Toàn sẽ là lần thử thật.
  - Tạo `BTL_BigData_V2.zip` (111 file) bằng script. Giải nén thử bằng `Expand-Archive`: cả 111 file trùng bản gốc (so SHA256), `docker compose config` hợp lệ, build context của bản giải nén chỉ có 2 file, `docker build --check` không cảnh báo.
