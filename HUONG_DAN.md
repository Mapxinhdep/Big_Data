# Hướng dẫn: Hệ thống phát hiện gian lận giao dịch thẻ theo thời gian thực

Đồ án cuối kỳ môn Giới thiệu về Dữ liệu lớn (IUH), đề tài #12 *Real-time fraud detection*.

Tài liệu này giải thích **hệ thống hoạt động như thế nào** và **chạy nó ra sao**, từ một máy mới đến lúc demo trước thầy.
Tiến độ và nhật ký làm việc nằm ở [TIEN_DO.md](TIEN_DO.md); báo cáo nằm ở `BaoCao_RealTimeFraudDetection.docx`.

---

## Mục lục

1. [Hệ thống làm gì](#1-hệ-thống-làm-gì)
2. [Kiến trúc](#2-kiến-trúc)
3. [Cách hoạt động chi tiết](#3-cách-hoạt-động-chi-tiết)
4. [Yêu cầu](#4-yêu-cầu)
5. [Cài đặt lần đầu](#5-cài-đặt-lần-đầu)
6. [Chạy demo thời gian thực](#6-chạy-demo-thời-gian-thực)
7. [Kiểm chứng và đo hiệu năng](#7-kiểm-chứng-và-đo-hiệu-năng)
8. [Dựng lại báo cáo](#8-dựng-lại-báo-cáo)
9. [Hằng ngày: bật, tắt, chạy lại](#9-hằng-ngày-bật-tắt-chạy-lại)
10. [Tham số dòng lệnh](#10-tham-số-dòng-lệnh)
11. [Cấu trúc thư mục](#11-cấu-trúc-thư-mục)
12. [Xử lý sự cố](#12-xử-lý-sự-cố)

---

## 1. Hệ thống làm gì

Mỗi giao dịch thẻ vừa phát sinh được đưa vào hàng đợi **Apache Kafka**. **Spark Structured Streaming** đọc giao dịch,
tra lịch sử 30 ngày của chính thẻ đó để tính đặc trưng hành vi, rồi cho mô hình **XGBoost** chấm điểm rủi ro. Giao dịch có
điểm vượt ngưỡng trở thành **cảnh báo**, hiện ngay trên **bảng theo dõi** (dashboard) trong khoảng 1 giây.

Kết quả chính (tập kiểm tra 555.719 giao dịch, trong đó 2.145 gian lận):

| Nội dung | Kết quả |
|---|---|
| Chất lượng mô hình (XGBoost, 37 đặc trưng) | PR-AUC 0,975; Precision 0,957; Recall 0,918; F1 0,937 (qua 5 lần chạy: PR-AUC 0,9756 ± 0,0005) |
| Số gian lận bắt được / cảnh báo sai / bỏ sót | 1.969 / 89 / 176; chặn được 96,1% giá trị tiền gian lận |
| Luồng thời gian thực so với mô hình chạy ngoại tuyến | Cảnh báo trùng khớp 100%, không trùng, không mất giao dịch |
| Độ trễ từ lúc gửi đến lúc chấm điểm xong (500–4.000 giao dịch/giây) | Trung vị 689–851 ms; p95 966–1.215 ms |
| Năng lực xử lý tối đa trên một máy | Khoảng 27.300 giao dịch/giây (lần đo 22/11: 29.445); không tăng thêm sau 8 luồng CPU |
| Chịu lỗi (giết job giữa chừng, chạy lại từ checkpoint) | 0 giao dịch mất, 0 bản ghi trùng |
| Tạo đặc trưng trên dữ liệu nhân bản 10 lần (18,5 triệu giao dịch) | 384 giây với 12 luồng; từ ×5 trở lên bị nghẽn ở bộ nhớ và ổ đĩa |

---

## 2. Kiến trúc

```
                         LUỒNG THỜI GIAN THỰC
 ┌──────────────┐   ┌──────────────────┐   ┌──────────────────────────────────────┐   ┌───────────────────┐
 │  producer.py │──►│  Kafka           │──►│  Spark Structured Streaming          │──►│ Kafka topic       │
 │ (phát lại    │   │  topic           │   │  (streaming_job.py, mỗi micro-batch) │   │ "alerts"          │
 │  tập kiểm    │   │  "transactions"  │   │   1. trạng thái theo thẻ             │   ├───────────────────┤
 │  tra)        │   │  6 partition     │   │      → 15 đặc trưng hành vi          │──►│ Parquet           │
 └──────────────┘   └──────────────────┘   │   2. 22 đặc trưng cơ bản             │   │ /data/stream/     │
                                           │   3. XGBoost chấm điểm, so ngưỡng    │   │ scored            │
                                           └──────────────────▲───────────────────┘   └─────────┬─────────┘
                                                              │ mô hình + ngưỡng                │
                         LUỒNG HUẤN LUYỆN (ngoại tuyến)       │                                 ▼
 ┌──────────────┐   ┌──────────────────┐   ┌──────────────────┴───┐                   ┌───────────────────┐
 │ Dữ liệu lịch │──►│ features.py      │──►│ train_local.py       │                   │ Dashboard         │
 │ sử (Parquet) │   │ Spark tạo 37     │   │ train_spark.py       │                   │ (Streamlit)       │
 │              │   │ đặc trưng        │   │ so sánh 6 mô hình    │                   │ localhost:8501    │
 └──────────────┘   └──────────────────┘   └──────────────────────┘                   └───────────────────┘
```

Toàn bộ chạy bằng **Docker Compose** với 3 container:

| Container | Vai trò | Cổng trên máy |
|---|---|---|
| `fraud-kafka` | Kafka 3.8, một broker (chế độ KRaft, không cần ZooKeeper) | `localhost:29092` |
| `fraud-app` | Python 3.11 + Java 17 + PySpark 3.5.3 + thư viện ML; mọi script trong `src/` chạy ở đây | JupyterLab `8888`, Spark UI `4040` |
| `fraud-dashboard` | Bảng theo dõi Streamlit, chỉ đọc kết quả | `8501` |

Thư mục dự án được gắn vào `/workspace` trong container: sửa file trên Windows là container thấy ngay.
Dữ liệu lớn (Parquet, trạng thái, checkpoint, model Spark) nằm trong **volume Docker** `fraud-data`, gắn vào `/data`.

---

## 3. Cách hoạt động chi tiết

### 3.1 Dữ liệu

- Bộ **Credit Card Transactions Fraud Detection Dataset** trên Kaggle (tài khoản `kartik2112`), sinh bằng công cụ giả lập Sparkov.
- 1.852.394 giao dịch của 999 thẻ, từ 01/01/2019 đến 31/12/2020; chỉ **0,52% là gian lận** (cứ 191 giao dịch hợp lệ có 1 gian lận).
- Được chọn vì có **thời điểm giao dịch** và **số thẻ**, hai thứ bắt buộc để phát lại theo thứ tự thời gian và tính đặc trưng theo thẻ.

`prepare_data.py` chép CSV từ `data/sparkov/` (thư mục Windows) vào volume rồi chuyển sang Parquet tại `/data/parquet/sparkov`.
Spark không đọc thẳng CSV trên thư mục Windows vì kiểu gắn thư mục của Docker trên Windows báo lỗi `Cannot allocate memory` khi đọc song song.

**Lỗi trong dữ liệu gốc đã được sửa:** cột `unix_time` của file CSV không khớp hoàn toàn với cột thời gian giao dịch. Khoảng 924 nghìn
giao dịch từ 28/02/2019 đến 28/02/2020 lệch thêm đúng 1 ngày so với phần còn lại (có vẻ bộ sinh dữ liệu lùi 7 năm theo lịch và vướng năm
nhuận). Vì vậy `prepare_data.py` tính lại `unix_time` từ `trans_date_trans_time` (giờ UTC) và giữ giá trị gốc ở cột `unix_time_goc`.
Khi chạy, script in bảng hai mức lệch này để đối chiếu.

### 3.2 Chia dữ liệu theo thời gian

| Tập | Khoảng thời gian | Số giao dịch | Dùng để |
|---|---|---|---|
| Huấn luyện | 01/01/2019 – 20/03/2020 | 1.070.966 | học mô hình |
| Validation | 21/03/2020 – 21/06/2020 | 225.709 | dừng sớm, chọn ngưỡng cảnh báo |
| Kiểm tra | 21/06/2020 – 31/12/2020 | 555.719 | đánh giá; cũng là dữ liệu được phát vào luồng |

Chia theo thời gian (không chia ngẫu nhiên) để mô hình không bao giờ được "nhìn thấy tương lai", giống điều kiện vận hành thật.

### 3.3 Đặc trưng (37 cột, khai báo trong `src/common.py`)

- **22 đặc trưng cơ bản**, chỉ từ chính giao dịch: log số tiền, giờ, thứ, cờ ban đêm (22h–3h), tuổi, giới tính,
  log dân số thành phố, khoảng cách chủ thẻ – cửa hàng, và 14 cột one-hot nhóm hàng.
- **15 đặc trưng hành vi**, từ các giao dịch **trước đó** của cùng thẻ trong 1 giờ / 24 giờ / 7 ngày / 30 ngày:
  số giao dịch, tổng tiền 24 giờ, trung bình / độ lệch chuẩn / giá trị lớn nhất của số tiền 30 ngày, số tiền hiện tại so với
  trung bình và so với giá trị lớn nhất, z-score, thời gian từ giao dịch liền trước, tỷ lệ giao dịch đêm, số lần cùng nhóm hàng
  và cùng cửa hàng.

Hai nguyên tắc chống "rò rỉ" thông tin:

1. Cửa sổ kết thúc ở **thời điểm giao dịch trừ 1 giây**, nên giao dịch chỉ thấy quá khứ.
2. **Không dùng nhãn gian lận của quá khứ** làm đặc trưng (thực tế nhãn chỉ có sau khi điều tra, trễ nhiều ngày).

### 3.4 Huấn luyện và chọn mô hình

`train_local.py` (XGBoost, LightGBM, Isolation Forest) và `train_spark.py` (Logistic Regression, Random Forest, GBT của Spark MLlib)
huấn luyện 6 mô hình, mỗi mô hình 2 lần: chỉ đặc trưng cơ bản, và đủ 37 đặc trưng. Kết quả lưu ở `reports/results/` và `reports/results_*.csv`.

- Mất cân bằng được xử lý bằng **trọng số lớp**: giao dịch gian lận có trọng số 170,4.
- **Ngưỡng cảnh báo** được chọn trên tập validation sao cho F1 lớn nhất (với XGBoost là 0,7135), ghi trong `models/model_meta.json`.
- XGBoost với đủ đặc trưng là mô hình tốt nhất và được dùng trong luồng thời gian thực (`models/xgboost_full.json`).
- Đặc trưng hành vi tăng PR-AUC của mọi mô hình (XGBoost từ 0,883 lên 0,975). XGBoost cũng đứng đầu trên tập validation.

### 3.5 Luồng thời gian thực

**Nguồn giao dịch** (`producer.py`): đọc tập kiểm tra, sắp theo thời gian, gửi từng giao dịch dạng JSON vào topic `transactions`
ở tốc độ chọn được. **Khóa của bản tin là số thẻ**, nên mọi giao dịch của một thẻ nằm trên cùng partition và giữ đúng thứ tự.
Mỗi bản tin mang thêm `sent_ms` (thời điểm gửi) để đo độ trễ.

**Job xử lý** (`streaming_job.py`), mỗi micro-batch đi qua 5 bước:

1. Đọc các bản tin JSON mới từ Kafka.
2. **Bước có trạng thái** (`applyInPandasWithState`): giữ lịch sử 30 ngày của từng thẻ (mỗi giao dịch 25 byte), nối giao dịch mới
   vào, tính 15 đặc trưng hành vi (`stream_features.py`), cắt bỏ phần cũ hơn 30 ngày.
3. Tính 22 đặc trưng cơ bản bằng **đúng hàm Spark đã dùng khi huấn luyện** (`features.add_base_features`).
4. Chấm điểm cả lô bằng XGBoost (`mapInPandas`) và so với ngưỡng.
5. Gửi giao dịch bị cảnh báo vào topic `alerts` **trước**, rồi ghi toàn bộ kết quả ra Parquet `/data/stream/scored`.

Vài điểm thiết kế quan trọng:

- **Khởi tạo lịch sử:** khi luồng bắt đầu, lịch sử mỗi thẻ được nạp từ 30 ngày cuối của dữ liệu lịch sử
  (`/data/bootstrap/history_30d.pkl`, tự tạo ở lần chạy đầu), để giao dịch đầu tiên cũng có đủ ngữ cảnh.
- **Gom thẻ vào 64 ngăn:** Spark gọi hàm Python một lần cho mỗi khóa trạng thái trong mỗi batch và mỗi lần gọi tốn chi phí cố định.
  Khóa trạng thái là *ngăn* (theo mã băm số thẻ) thay vì từng thẻ, nên mỗi batch chỉ gọi 64 lần thay vì gần 1.000 lần.
- **Chịu lỗi:** vị trí đã đọc trong Kafka và trạng thái các thẻ được ghi vào checkpoint `/data/checkpoints/stream`.
  Dừng rồi chạy lại, job tiếp tục từ đúng chỗ đã dừng.
- **Mô hình khi chạy:** job tự tạo `/data/models/xgboost_full.ubj`, bản nhị phân của `models/xgboost_full.json`, cho dự đoán giống hệt
  nhưng nạp nhanh hơn khoảng 10 lần.
- Nhãn `is_fraud` đi kèm bản tin **chỉ để đánh giá**, không dùng khi chấm điểm.

### 3.6 Bảng theo dõi

`dashboard/app.py` đọc các file Parquet mới trong `/data/stream/scored` mỗi 2 giây và hiển thị: số giao dịch đã xử lý, số cảnh báo,
thông lượng, độ trễ trung vị và p95 (60 giây gần nhất), Precision/Recall, biểu đồ theo thời gian, cảnh báo theo nhóm hàng,
50 cảnh báo mới nhất. Khi luồng được xóa để chạy lại, bảng tự quay về trạng thái "Chưa có dữ liệu".

### 3.7 Kiểm chứng và đo đạc

- `verify_stream.py` so kết quả của luồng với kết quả ngoại tuyến **theo từng mã giao dịch**: số giao dịch vào/ra, từng đặc trưng
  hành vi, điểm, quyết định cảnh báo, số bản tin trong topic `alerts`. Kết quả ghi vào `reports/stream_verify.json`.
- `benchmark.py` chạy luồng ở nhiều tốc độ gửi, đo độ trễ và thông lượng, ghi vào `reports/benchmark/`.
- `fault_test.py` giết đột ngột job xử lý giữa chừng (SIGKILL), chạy lại từ checkpoint rồi đối chiếu: kiểm chứng không mất giao dịch.
- `train_seeds.py` chạy lại XGBoost, LightGBM với 5 seed để biết kết quả dao động bao nhiêu giữa các lần chạy.
- `split_protocol.py` so sánh ba cách chia dữ liệu (theo thời gian, ngẫu nhiên, SMOTE trước khi chia) để thấy vì sao một số kết quả
  công bố trên cùng bộ dữ liệu cao hơn nhiều.
- `analyze_errors.py` phân tích các giao dịch gian lận bị bỏ sót và cảnh báo sai, giá trị tiền chặn được, hiệu năng theo từng tháng.
- `scale_test.py` đo khả năng mở rộng: thời gian tạo đặc trưng theo kích thước dữ liệu và theo số luồng CPU, năng lực của luồng
  streaming theo số luồng CPU.

---

## 4. Yêu cầu

- **Docker Desktop** (Windows/macOS) hoặc Docker Engine (Linux), cấp cho Docker **ít nhất 6 GB RAM** (máy làm đồ án cấp 8 GB).
- Khoảng 5 GB ổ đĩa trống cho image Docker (image `fraud-app` khoảng 4 GB: Python, Java, Spark, thư viện ML) và khoảng 1 GB cho dữ liệu (CSV gốc 500 MB, bản chép và Parquet trong volume).
- **Không cần cài Python, Java hay Spark trên máy**: mọi thứ chạy trong container.
- Tài khoản Kaggle (miễn phí) nếu muốn tải dữ liệu tự động.
- Microsoft Word (chỉ cần nếu muốn dựng lại báo cáo, mục 8).

Mọi lệnh trong tài liệu chạy trong **thư mục gốc của dự án**, bằng PowerShell, Command Prompt hay Git Bash đều được.

---

## 5. Cài đặt lần đầu

### Bước 1: Dựng và bật các container (khoảng 5–10 phút lần đầu)

```bash
docker compose up -d --build
```

Image dựng ra giống image đã dùng để làm đồ án (dựng ngày 15/11/2026):

- `Dockerfile` ghim image gốc theo mã sha256 (`python:3.11.18-slim-bookworm`, tức Python 3.11.18 trên Debian 12).
- `requirements.txt` ghim các thư viện dùng trực tiếp; `constraints.txt` ghim thêm mọi thư viện phụ thuộc (137 gói, lấy từ `pip freeze` của image đó).
- Chỉ Java 17 lấy bản vá mới nhất của Debian lúc dựng (image 15/11 có OpenJDK 17.0.21).
- `.dockerignore` chỉ gửi cho Docker hai file `requirements.txt` và `constraints.txt`, nên lệnh build vẫn nhanh khi `data/` đã có 500 MB CSV.

Kiểm tra môi trường: lệnh dưới gửi 100 bản tin vào Kafka rồi đọc lại bằng Spark, phải in `KET QUA: THANH CONG`.

```bash
docker compose exec app python src/smoke_test.py
```

### Bước 2: Lấy dữ liệu

**Cách A, tự động bằng Kaggle API:**

1. Đăng nhập kaggle.com → **Settings** → mục **API** → **Create New Token**, copy token.
2. Tạo file `access_token` (không có đuôi) trong thư mục `.kaggle` của người dùng và dán token vào:
   - Windows: `C:\Users\<tên>\.kaggle\access_token`
   - macOS/Linux: `~/.kaggle/access_token`
3. Tải (khoảng 200 MB, giải nén thành khoảng 500 MB vào `data/sparkov/`):

```bash
docker compose exec app python src/download_data.py
```

Token được gắn vào container ở chế độ chỉ đọc; không chép vào thư mục dự án và không đưa token cho người khác.

**Cách B, tải tay:** tải `fraudTrain.csv` và `fraudTest.csv` từ https://www.kaggle.com/datasets/kartik2112/fraud-detection
và đặt vào thư mục `data/sparkov/`.

### Bước 3: Chuẩn bị dữ liệu, tạo đặc trưng, huấn luyện

```bash
docker compose exec app python src/prepare_data.py    # CSV -> Parquet trong /data (khoảng 1 phút)
docker compose exec app python src/eda.py             # thống kê + 7 biểu đồ EDA (khoảng 1 phút)
docker compose exec app python src/features.py        # 37 đặc trưng + chia train/val/test (khoảng 35 giây)
docker compose exec app python src/train_local.py     # XGBoost, LightGBM, Isolation Forest, 4 cách xử lý mất cân bằng (khoảng 7 phút)
docker compose exec app python src/train_spark.py     # Logistic Regression, Random Forest, GBT của Spark MLlib (khoảng 5 phút)
docker compose exec app python src/plot_results.py    # bảng CSV + 6 biểu đồ so sánh mô hình
```

Sau bước này: model ở `models/`, bảng kết quả ở `reports/`, biểu đồ ở `reports/figures/`.

> Thư mục dự án hiện đã có sẵn model và kết quả. Nếu chỉ muốn demo luồng thời gian thực trên máy đã có dữ liệu,
> có thể bỏ qua `eda.py`, `train_local.py`, `train_spark.py`, `plot_results.py`; nhưng **`prepare_data.py` và `features.py` vẫn cần**
> trên máy mới, vì dữ liệu trong volume `/data` không nằm trong thư mục dự án.

---

## 6. Chạy demo thời gian thực

Cần **hai cửa sổ terminal** mở ở thư mục dự án, và một trình duyệt.

**Cửa sổ 1: xóa kết quả cũ rồi bật job xử lý.** Đợi đến khi thấy dòng `Dang chay. Model=xgboost_full ...` (khoảng 20–30 giây).

```bash
docker compose exec app python src/reset_stream.py
docker compose exec app python src/streaming_job.py
```

**Trình duyệt:** mở http://localhost:8501 (bảng theo dõi tự chạy cùng `docker compose up -d`).

**Cửa sổ 2: bắt đầu phát giao dịch.** Ở 500 giao dịch/giây, cả tập kiểm tra chạy khoảng 18 phút, đủ thời gian trình bày.

```bash
docker compose exec app python src/producer.py --rate 500
```

Muốn demo ngắn thì giới hạn số giao dịch, ví dụ 60.000 giao dịch ở 1.000 giao dịch/giây (khoảng 1 phút):

```bash
docker compose exec app python src/producer.py --rate 1000 --limit 60000
```

Trong lúc chạy, cửa sổ 1 in tóm tắt mỗi 5 giây (số batch, số giao dịch, thời gian trung bình mỗi batch);
bảng theo dõi cập nhật mỗi 2 giây. **Dừng job:** nhấn `Ctrl+C` ở cửa sổ 1.

> **Quan trọng:** producer luôn phát lại **từ đầu** tập kiểm tra. Trước mỗi lần phát lại phải chạy `reset_stream.py`,
> nếu không các giao dịch sẽ bị xử lý trùng và trạng thái các thẻ bị sai.

Xem cảnh báo thô trong Kafka (tùy chọn):

```bash
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic alerts --from-beginning --max-messages 5
```

---

## 7. Kiểm chứng và đo hiệu năng

### Đối chiếu luồng với mô hình ngoại tuyến

Chạy **sau khi producer gửi xong** và job đã xử lý hết. Phải in `KET QUA: KHOP`.

```bash
docker compose exec app python src/verify_stream.py
```

Nếu producer chỉ gửi một phần tập kiểm tra (`--limit`), script đối chiếu đúng phần đã gửi.
Có thể thấy khoảng 18 dòng lệch ở đặc trưng `log_secs_since_prev`: đó là các thẻ có 2 giao dịch trong cùng một giây,
thứ tự giữa chúng không xác định; không ảnh hưởng quyết định cảnh báo nào.

### Đo hiệu năng (khoảng 11 phút mỗi lần)

Script tự xóa trạng thái, bật job, gửi ở các tốc độ 500 / 1.000 / 2.000 / 4.000 / tối đa, mỗi tốc độ 70 giây (bỏ 10 giây đầu),
rồi đo năng lực tối đa trên dữ liệu nạp sẵn. **Không chạy job hay producer khác cùng lúc**, và hạn chế dùng máy cho việc nặng.

```bash
docker compose exec app python src/benchmark.py --tag optimized --drain
docker compose exec app python src/plot_benchmark.py
```

Kết quả: `reports/benchmark/<tag>__<tốc độ>.json`, bảng `reports/benchmark.csv`, biểu đồ `reports/figures/bench_*.png`.
Kết quả "trước tối ưu" đã lưu với tag `baseline`; nếu chạy lại với tag `optimized`, file cũ cùng tag bị ghi đè.

### Các thí nghiệm bổ sung

Mỗi lệnh chạy độc lập; **không chạy hai lệnh cùng lúc**, và không chạy khi đang demo (`fault_test.py`, `scale_test.py` tự xóa kết quả
luồng cũ). Cần chạy `features.py` và huấn luyện (mục 5, bước 3) trước.

| Lệnh | Thời gian | Kết quả |
|---|---|---|
| `docker compose exec app python src/fault_test.py` | khoảng 3 phút | `reports/fault_test.json`, `reports/fault_verify.json` |
| `docker compose exec app python src/train_seeds.py` | khoảng 15–20 phút | `reports/seeds.json`, `reports/seeds_summary.csv` |
| `docker compose exec app python src/split_protocol.py` | khoảng 6 phút | `reports/split_protocol.json` |
| `docker compose exec app python src/analyze_errors.py` | khoảng 1 phút | `reports/error_analysis.json`, `reports/figures/err_*.png` |
| `docker compose exec app python src/scale_test.py plan` rồi `plot_benchmark.py` | khoảng 30–40 phút | `reports/scaling/batch.jsonl`, `reports/benchmark/cores*__drain.json`, `reports/scaling.csv`, `reports/figures/bench_03_scaling.png` |

Thời gian của `scale_test.py` phụ thuộc nhiều vào RAM còn trống của máy: lúc đo cho báo cáo, cùng một cấu hình có lần 19,3 giây,
có lần 33,0 giây. Trước khi đo nên tắt bớt ứng dụng nặng và chạy `docker compose restart app`; mỗi lần chạy lại `batch` sẽ
**thêm** một dòng vào `batch.jsonl`, và `plot_benchmark.py` lấy trung vị của các lần đo cùng cấu hình.

`fault_test.py` mô phỏng máy hỏng: producer gửi 120.000 giao dịch, sau 25 giây job bị giết bằng SIGKILL, 10 giây sau được bật lại và chạy
tiếp từ checkpoint. Spark bảo đảm **ít nhất một lần** (at-least-once): batch đang dở lúc bị giết được xử lý lại, nên có thể có bản ghi trùng
trong Parquet và bản tin cảnh báo trùng trong topic `alerts`. Script kiểm tra không giao dịch nào bị mất và các bản trùng giống hệt nhau.

---

## 8. Dựng lại báo cáo

Báo cáo được sinh từ file mẫu `MauBaocaoBigData.docx` của thầy; mọi số liệu đọc thẳng từ `reports/`.
Bước 2 mở file bằng Microsoft Word để cập nhật mục lục, danh mục hình/bảng và số trang, rồi xuất PDF.

```bash
py baocao/build_report.py
powershell -ExecutionPolicy Bypass -File baocao/finalize.ps1 -Docx BaoCao_RealTimeFraudDetection.docx -Pdf BaoCao_RealTimeFraudDetection.pdf
```

> **Cảnh báo:** `build_report.py` **ghi đè** `BaoCao_RealTimeFraudDetection.docx`, mất mọi chỉnh sửa tay (tên, MSSV, lời cảm ơn...).
> Chỉ chạy lại khi số liệu thay đổi, và sao lưu file đã sửa trước.

Script này chạy bằng Python trên Windows (không phải trong container) và cần thư viện `python-docx`, `lxml`
(`py -m pip install -r baocao/requirements.txt`, đã ghim đúng bản dùng để dựng báo cáo). Cần có file mẫu `MauBaocaoBigData.docx`
ở thư mục gốc dự án.

---

## 9. Hằng ngày: bật, tắt, chạy lại

```bash
docker compose up -d       # bật (Kafka, app, dashboard)
docker compose ps          # xem trạng thái; fraud-kafka phải là "healthy"
docker compose down        # tắt khi xong việc
```

> **Không dùng `docker compose down -v`**: tham số `-v` xóa luôn volume `fraud-data` (Parquet, đặc trưng, model Spark, trạng thái).
> Nếu lỡ xóa, chạy lại `prepare_data.py`, `features.py` (và `train_spark.py` nếu cần model Spark).

Các lệnh tiện dụng khác:

| Việc | Lệnh |
|---|---|
| Chạy một script bất kỳ | `docker compose exec app python <đường dẫn file>` |
| Mở shell trong container | `docker compose exec app bash` |
| Xem log của dashboard | `docker compose logs dashboard --tail 50` |
| Sau khi sửa `requirements.txt` hoặc `Dockerfile` | `docker compose build app` rồi `docker compose up -d` |
| Đổi phiên bản một thư viện | Sửa ở **cả** `requirements.txt` và `constraints.txt` (chỉ sửa một file thì pip báo xung đột), build lại, rồi tạo lại `constraints.txt` bằng lệnh ghi ở đầu file đó |
| JupyterLab (không cần mật khẩu, chỉ truy cập từ máy này) | http://localhost:8888 |
| Spark UI khi có job đang chạy | http://localhost:4040 |

---

## 10. Tham số dòng lệnh

### `src/producer.py`

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--rate` | 1000 | Số giao dịch mỗi giây; `0` là nhanh nhất có thể (khoảng 10.000/giây) |
| `--limit` | 0 | Số giao dịch gửi; `0` là cả tập kiểm tra (555.719) |
| `--skip` | 0 | Bỏ qua N giao dịch đầu (để gửi tiếp phần còn lại) |
| `--partitions` | 6 | Số partition khi tạo topic `transactions` lần đầu |

### `src/streaming_job.py`

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--idle-stop` | 0 | Tự dừng sau N giây không có dữ liệu mới; `0` là chạy mãi |
| `--trigger-ms` | 0 | Chu kỳ micro-batch; `0` là batch sau chạy ngay khi batch trước xong |
| `--max-offsets` | 0 | Số bản tin tối đa mỗi batch; `0` là không giới hạn |
| `--buckets` | 64 | Số ngăn trạng thái* |
| `--shuffle-partitions` | 4 | Số partition của bước có trạng thái* |
| `--state-store` | `hdfs` | Kho trạng thái: `hdfs` (mặc định của Spark) hoặc `rocksdb`* |
| `--cores` | 0 | Số luồng CPU Spark được dùng (`local[N]`); `0` là tất cả (dùng cho thí nghiệm mở rộng) |

\* Đổi các tham số có dấu sao thì **phải chạy `reset_stream.py` trước**, vì trạng thái cũ không còn dùng được.

### `src/verify_stream.py`

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--out` | `reports/stream_verify.json` | Nơi ghi kết quả đối chiếu |
| `--allow-duplicates` | tắt | Chấp nhận bản ghi trùng (sau thí nghiệm chịu lỗi), chỉ đòi hỏi không mất giao dịch và các bản trùng giống hệt nhau |

### `src/scale_test.py`

| Cách gọi | Ý nghĩa |
|---|---|
| `batch --copies K --cores N --partitions P` | Một lần đo: nhân bản dữ liệu K lần (mỗi bản là một tập thẻ mới), tạo đặc trưng bằng N luồng CPU, bước trộn dữ liệu (shuffle) chia P partition (mặc định 48) |
| `plan` | Cả bộ thí nghiệm: dữ liệu ×1, ×2, ×5, ×10 với 12 luồng, số partition = 48 × K; 2, 4, 8 luồng với dữ liệu ×1 và ×5; luồng streaming với 2, 4, 8, 12 luồng CPU |

`batch` tự tắt việc gộp partition của AQE (`spark.sql.adaptive.coalescePartitions.enabled=false`) để số partition đúng như đặt.
Hai cách đã thử và thất bại vì `SparkOutOfMemoryError` ở bước tính cửa sổ (driver 4 GB, 12 tác vụ chạy cùng lúc):
48 partition cố định cho mọi kích thước (×10: mỗi tác vụ giữ khoảng 386 nghìn dòng; log ở `reports/scaling/loi_x10_48partition.txt`),
và tăng số partition nhưng vẫn để AQE tự gộp thành khối tới 64 MB (×2, ×5 đều hết bộ nhớ).
Lượt đo đầu (AQE gộp partition, 48 partition) được giữ ở `reports/scaling/batch_lan1_aqe_gop.jsonl` để tham khảo; `plot_benchmark.py`
chỉ đọc `reports/scaling/batch.jsonl` và lấy trung vị khi một cấu hình được đo nhiều lần.

### `src/train_seeds.py`

`--seeds 42 1 2 3 4` (mặc định): các seed cần chạy cho XGBoost và LightGBM, với cả hai bộ đặc trưng.

### `src/benchmark.py`

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--tag` | (bắt buộc) | Tên lần đo, dùng làm tiền tố tên file kết quả |
| `--rates` | `500 1000 2000 4000 0` | Các tốc độ cần đo; `0` là gửi nhanh nhất có thể |
| `--seconds` | 60 | Thời gian đo mỗi tốc độ, không kể 10 giây khởi động |
| `--drain` | tắt | Đo thêm năng lực tối đa trên dữ liệu nạp sẵn |
| `--job-args` | (trống) | Tham số truyền thêm cho `streaming_job.py`, ví dụ `--job-args="--buckets 128"` |

### `src/download_data.py`

Không tham số: tải bộ Sparkov. Thêm `paysim` để tải bộ PaySim (khoảng 6,3 triệu dòng; chưa dùng trong đồ án).

---

## 11. Cấu trúc thư mục

```
docker-compose.yml          3 container: kafka, app, dashboard
Dockerfile                  image fraud-app (Python 3.11, Java 17, PySpark, thư viện ML)
.dockerignore               chỉ cho Docker nhận requirements.txt và constraints.txt khi build
requirements.txt            thư viện Python dùng trực tiếp (đã ghim phiên bản)
constraints.txt             phiên bản của mọi thư viện phụ thuộc (pip freeze của image đã dùng)
src/
  common.py                 hằng số, đường dẫn, danh sách đặc trưng, hàm đánh giá, tạo phiên Spark
  smoke_test.py             kiểm tra Kafka -> Spark
  download_data.py          tải dữ liệu từ Kaggle
  prepare_data.py           CSV -> Parquet
  eda.py                    phân tích khám phá dữ liệu
  features.py               tạo đặc trưng (bản xử lý theo lô) và chia train/val/test
  train_local.py            XGBoost, LightGBM, Isolation Forest, so sánh cách xử lý mất cân bằng
  train_spark.py            Logistic Regression, Random Forest, GBT (Spark MLlib)
  producer.py               giả lập nguồn giao dịch
  streaming_job.py          luồng Spark Structured Streaming
  stream_features.py        đặc trưng hành vi từ trạng thái (bản thời gian thực)
  verify_stream.py          đối chiếu luồng với kết quả ngoại tuyến
  reset_stream.py           xóa topic, checkpoint, kết quả để chạy lại
  benchmark.py              đo độ trễ, thông lượng
  fault_test.py             thí nghiệm chịu lỗi (giết job giữa chừng rồi chạy lại)
  train_seeds.py            chạy lại mô hình chính với nhiều seed
  split_protocol.py         so sánh các cách chia dữ liệu
  analyze_errors.py         phân tích lỗi của mô hình chính trên tập kiểm tra
  scale_test.py             thí nghiệm khả năng mở rộng
  plotstyle.py              kiểu biểu đồ chung
  plot_results.py           bảng + biểu đồ so sánh mô hình
  plot_benchmark.py         bảng + biểu đồ hiệu năng và khả năng mở rộng
dashboard/app.py            bảng theo dõi Streamlit
models/                     model XGBoost/LightGBM + model_meta.json (đặc trưng, ngưỡng)
reports/                    kết quả: *.csv, *.json; figures/ chứa 18 biểu đồ và 2 ảnh dashboard
baocao/                     script dựng báo cáo Word; requirements.txt là thư viện cho script này
data/sparkov/               CSV gốc (không đưa vào image)
BaoCao_RealTimeFraudDetection.docx / .pdf    báo cáo
MauBaocaoBigData.docx       mẫu báo cáo của thầy (build_report.py dựng báo cáo từ file này)
TIEN_DO.md                  tiến độ, quyết định, nhật ký
```

Trong volume Docker `/data` (không thấy trên Windows, xem bằng `docker compose exec app bash`):

```
/data/raw/sparkov           bản chép CSV
/data/parquet/sparkov       dữ liệu gốc dạng Parquet
/data/features/sparkov      37 đặc trưng, chia theo part=train/val/test
/data/models                model Spark MLlib, xgboost_full.ubj
/data/results/scores        điểm dự đoán của các mô hình trên tập kiểm tra
/data/bootstrap             lịch sử 30 ngày ban đầu của các thẻ
/data/checkpoints/stream    checkpoint của luồng
/data/stream/scored         kết quả chấm điểm của luồng (dashboard đọc ở đây)
/data/stream/progress.jsonl thời gian xử lý từng micro-batch
```

---

## 12. Xử lý sự cố

| Hiện tượng | Nguyên nhân và cách xử lý |
|---|---|
| `docker compose exec` báo container không chạy | Docker Desktop chưa bật, hoặc chưa `docker compose up -d`. Kiểm tra bằng `docker compose ps`. |
| Build báo `ResolutionImpossible` hoặc `conflicting dependencies` | Đã đổi phiên bản trong `requirements.txt` mà chưa đổi trong `constraints.txt` (hoặc ngược lại). Sửa cho hai file khớp nhau. |
| `streaming_job.py` đứng rất lâu ở lần chạy đầu | Lần đầu job tạo lịch sử 30 ngày ban đầu và bản model nhị phân, mất thêm khoảng 30 giây. Bình thường. |
| Dashboard báo "Chưa có dữ liệu" | Job chưa xử lý batch nào: kiểm tra cửa sổ 1 đã in `Dang chay`, và producer đã chạy. |
| Số liệu trên dashboard hoặc `verify_stream.py` báo trùng | Đã phát lại mà quên `reset_stream.py`. Dừng job, chạy `reset_stream.py`, chạy lại từ đầu. |
| `verify_stream.py` báo thiếu giao dịch | Chạy khi job chưa xử lý xong. Đợi cửa sổ 1 hết in tiến độ rồi chạy lại. |
| Lỗi `Cannot allocate memory` khi Spark đọc dữ liệu | Spark đang đọc thẳng từ thư mục Windows. Dùng dữ liệu trong `/data` (chạy `prepare_data.py`). |
| `download_data.py` báo lỗi xác thực | Chưa có hoặc sai file `~/.kaggle/access_token` (phải là một dòng token, không có đuôi `.txt`). Sau khi tạo file, chạy `docker compose up -d` để container nhận thư mục. |
| Độ trễ cao hơn số trong báo cáo | Máy đang bận việc khác, hoặc đang chạy nhiều job/producer cùng lúc. Khoảng 10 giây đầu sau khi bật job luôn chậm hơn. |
| Git Bash đổi đường dẫn `/data/...` thành `C:/Program Files/Git/data/...` | Thêm `MSYS_NO_PATHCONV=1` trước lệnh, ví dụ `MSYS_NO_PATHCONV=1 docker compose exec app ls /data`. |
| `finalize.ps1` không mở được Word | Cần Microsoft Word bản cài trên máy. Trên máy này `Word.Application` trỏ tới WPS Office, nên script tự chạy `WINWORD.EXE`; nếu Word cài ở chỗ khác, sửa đường dẫn trong script. |
| Muốn thử lại từ đầu hoàn toàn | `docker compose down -v` (xóa volume), rồi làm lại mục 5 từ bước 1. |
