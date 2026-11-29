# Image goc ghim theo ma sha256: dung ban Python 3.11.18 / Debian 12 da dung de dung image ngay 15/11/2026.
# (Chi ghi "python:3.11-slim-bookworm" thi moi lan build co the lay mot ban Python khac.)
FROM python:3.11.18-slim-bookworm@sha256:a83ba18aef0f865b1a4a611c2cf460fe446f2795673bbb9fe43be570439e3b39

# Java 17 cho Spark, procps de Spark quan ly tien trinh, libgomp1 cho LightGBM.
# Goi apt lay ban va moi nhat cua Debian 12 luc build (image ngay 15/11/2026 co OpenJDK 17.0.21).
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps curl libgomp1 \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYSPARK_PYTHON=python \
    PIP_NO_CACHE_DIR=1

# requirements.txt: thu vien dung truc tiep; constraints.txt: ghim ca thu vien phu thuoc (xem dau hai file)
COPY requirements.txt constraints.txt /tmp/
RUN pip install -r /tmp/requirements.txt -c /tmp/constraints.txt

# Tai san connector Kafka cho Spark vao cache (~/.ivy2) de luc chay khong phai tai lai
ENV SPARK_KAFKA_PACKAGE=org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3
RUN python -c "from pyspark.sql import SparkSession; \
s = SparkSession.builder.master('local[1]').config('spark.jars.packages', '${SPARK_KAFKA_PACKAGE}').getOrCreate(); \
s.stop()"

WORKDIR /workspace
