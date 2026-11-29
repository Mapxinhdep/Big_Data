# Real-time Fraud Detection

Đồ án cuối kỳ môn Introduction to Big Data (IUH) — đề tài #12.

Kafka → Spark Structured Streaming → mô hình ML → cảnh báo gian lận thời gian thực.

**Hướng dẫn đầy đủ (cách hoạt động, cách chạy, tham số, xử lý sự cố): [HUONG_DAN.md](HUONG_DAN.md).**
Dưới đây là các lệnh tóm tắt.

## Yêu cầu

- Docker Desktop (cấp ít nhất 6 GB RAM), còn trống khoảng 5 GB ổ đĩa cho image
- Phiên bản image gốc và thư viện Python đã được ghim (`Dockerfile`, `requirements.txt`, `constraints.txt`), nên image dựng ở máy nào cũng giống image đã dùng khi làm đồ án

## Chạy

```bash
docker compose up -d --build
docker compose exec app python src/smoke_test.py
```
<!--  -->

Lệnh thứ hai gửi 100 bản tin vào Kafka và đọc lại bằng Spark; phải in `KET QUA: THANH CONG`.

## Dữ liệu

Tạo API token trên Kaggle (Settings → API) và lưu vào `~/.kaggle/access_token` (Windows: `C:\Users\<tên>\.kaggle\access_token`), rồi:

```bash
docker compose exec app python src/download_data.py
docker compose exec app python src/prepare_data.py
docker compose exec app python src/eda.py
```

Không dùng Kaggle API thì tải tay `fraudTrain.csv` và `fraudTest.csv` từ https://www.kaggle.com/datasets/kartik2112/fraud-detection vào `data/sparkov/`, rồi chạy hai lệnh sau.

## Huấn luyện mô hình

```bash
docker compose exec app python src/features.py
docker compose exec app python src/train_local.py
docker compose exec app python src/train_spark.py
docker compose exec app python src/plot_results.py
```

## Chạy luồng real-time

Mở hai cửa sổ terminal trong thư mục dự án.

Cửa sổ 1, job Spark Structured Streaming (đợi dòng `Dang chay`):

```bash
docker compose exec app python src/reset_stream.py
docker compose exec app python src/streaming_job.py
```

Cửa sổ 2, giả lập nguồn giao dịch (500 giao dịch/giây, phát từ đầu tập test):

```bash
docker compose exec app python src/producer.py --rate 500
```

Dashboard theo dõi trực tiếp: http://localhost:8501 (tự chạy cùng `docker compose up -d`).

Đối chiếu kết quả streaming với bản offline, và đo hiệu năng:

```bash
docker compose exec app python src/verify_stream.py
docker compose exec app python src/benchmark.py --tag optimized --drain
docker compose exec app python src/plot_benchmark.py
```

Producer luôn phát từ đầu tập test, nên chạy `reset_stream.py` trước mỗi lần phát lại.

- JupyterLab: http://localhost:8888
- Dừng: `docker compose down`

Tiến độ và hướng dẫn chi tiết: xem [TIEN_DO.md](TIEN_DO.md).
