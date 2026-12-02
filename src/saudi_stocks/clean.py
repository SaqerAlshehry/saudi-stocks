from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql import types as T

RAW_SCHEMA = T.StructType(
    [
        T.StructField("Ticker", T.StringType()),
        T.StructField("Date", T.DateType()),
        T.StructField("Open", T.DoubleType()),
        T.StructField("High", T.DoubleType()),
        T.StructField("Low", T.DoubleType()),
        T.StructField("Close", T.DoubleType()),
        T.StructField("Adj Close", T.DoubleType()),
        T.StructField("Volume", T.LongType()),
    ]
)

# Yahoo's volume data for Tadawul is broken from March to mid-June 2023: Aramco shows
# days with ~500 shares traded, which never happened. Anything under 2% of a stock's
# normal (median) volume catches exactly that stretch and nothing else.
SUSPICIOUS_VOLUME_RATIO = 0.02

MAX_DAILY_MOVE = 0.105


def load_raw(spark: SparkSession, raw_dir: Path) -> DataFrame:
    return spark.read.csv(str(raw_dir / "*.csv"), header=True, schema=RAW_SCHEMA)


def clean_prices(raw: DataFrame) -> DataFrame:
    df = (
        raw.select(
            F.col("Ticker").alias("ticker"),
            F.col("Date").alias("date"),
            F.col("Open").alias("open"),
            F.col("High").alias("high"),
            F.col("Low").alias("low"),
            F.col("Close").alias("close"),
            F.col("Adj Close").alias("adj_close"),
            F.col("Volume").alias("volume"),
        )
        .dropna(subset=["ticker", "date", "close", "adj_close"])
        .dropDuplicates(["ticker", "date"])
    )

    # Yahoo pads holidays and halts with copies of the previous close and zero volume.
    # They aren't real trading days and would add fake 0% returns, so they go.
    df = df.filter(F.col("volume") > 0)

    # Tadawul caps daily moves at ±10%. A price that jumps past that and snaps right back
    # the next day is a bad print (Ma'aden on 8 Jun 2023 shows 65.78 between two ~43.5 days).
    w = Window.partitionBy("ticker").orderBy("date")
    move_in = F.col("close") / F.lag("close").over(w) - 1
    move_out = F.lead("close").over(w) / F.col("close") - 1
    is_spike = (
        (F.abs(move_in) > MAX_DAILY_MOVE)
        & (F.abs(move_out) > MAX_DAILY_MOVE * 0.9)
        & (F.signum(move_in) != F.signum(move_out))
    )
    df = (
        df.withColumn("is_spike", F.coalesce(is_spike, F.lit(False)))
        .filter(~F.col("is_spike"))
        .drop("is_spike")
    )

    # A rolling median doesn't work here: the glitch lasts months, so it drags the
    # median down with it. Each stock's median over its whole history is stable.
    medians = df.groupBy("ticker").agg(F.percentile_approx("volume", 0.5).alias("median_volume"))
    df = df.join(medians, "ticker").withColumn(
        "volume_suspicious", F.col("volume") < F.col("median_volume") * SUSPICIOUS_VOLUME_RATIO
    )
    df = df.withColumn(
        "volume",
        F.when(F.col("volume_suspicious"), F.lit(None).cast("long")).otherwise(F.col("volume")),
    )

    return df.drop("median_volume").orderBy("ticker", "date")
