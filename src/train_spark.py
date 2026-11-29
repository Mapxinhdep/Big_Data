"""Huan luyen Logistic Regression, Random Forest, GBT bang Spark MLlib.

    docker compose exec app python src/train_spark.py

Can chay src/features.py truoc. Ket qua: reports/results/*.json, model tai /data/models.
"""
import time

from pyspark.ml import Pipeline
from pyspark.ml.classification import GBTClassifier, LogisticRegression, RandomForestClassifier
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

from common import FEATURE_SETS, FEATURES, SPARK_MODELS, evaluate, save_result, spark_session

SEED = 42


def main() -> None:
    spark = spark_session("train-spark")
    df = spark.read.parquet(FEATURES)
    pos = df.filter("part = 'train' AND is_fraud = 1").count()
    neg = df.filter("part = 'train' AND is_fraud = 0").count()
    ratio = neg / pos
    df = df.withColumn("weight", F.when(F.col("is_fraud") == 1, F.lit(ratio)).otherwise(F.lit(1.0))).withColumn("label", F.col("is_fraud").cast("double"))
    print(f"train: {pos:,} gian lan / {neg:,} hop le; trong so lop duong = {ratio:.1f}", flush=True)

    for fs, cols in FEATURE_SETS.items():
        assembler = VectorAssembler(inputCols=cols, outputCol="raw")
        scaler = StandardScaler(inputCol="raw", outputCol="features", withMean=True, withStd=True)
        prep = Pipeline(stages=[assembler, scaler]).fit(df.filter("part = 'train'"))
        data = prep.transform(df).select("part", "label", "weight", "features")
        train = data.filter("part = 'train'").repartition(12).cache()
        evalset = data.filter("part IN ('val', 'test')").cache()
        train.count(), evalset.count()

        models = {
            "Logistic Regression": LogisticRegression(weightCol="weight", maxIter=100, regParam=0.001),
            "Random Forest": RandomForestClassifier(weightCol="weight", numTrees=60, maxDepth=12, subsamplingRate=0.5, seed=SEED),
            "GBT": GBTClassifier(weightCol="weight", maxIter=80, maxDepth=5, stepSize=0.1, subsamplingRate=0.8, seed=SEED),
        }
        for name, est in models.items():
            t = time.time()
            model = est.fit(train)
            sec = time.time() - t
            pdf = model.transform(evalset).select("part", "label", vector_to_array("probability")[1].alias("p")).toPandas()
            va, te = pdf[pdf.part == "val"], pdf[pdf.part == "test"]
            met = evaluate(va.label.to_numpy().astype(int), va.p.to_numpy(), te.label.to_numpy().astype(int), te.p.to_numpy())
            save_result("models", f"{name} (Spark)", fs, met, te.label.to_numpy().astype(int), te.p.to_numpy(), {"train_seconds": sec})
            model.write().overwrite().save(f"{SPARK_MODELS}/{name.lower().replace(' ', '_')}_{fs}")
        prep.write().overwrite().save(f"{SPARK_MODELS}/prep_{fs}")
        train.unpersist()
        evalset.unpersist()
    spark.stop()


if __name__ == "__main__":
    main()
