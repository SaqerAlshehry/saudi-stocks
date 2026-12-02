"""All the metrics behind the dashboards.

Price levels (highs, lows, averages) use `close`, which is what you'd see on a chart.
Anything about returns uses `adj_close`, so dividends and Aramco's bonus shares
don't show up as fake price drops.
"""

import math

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from saudi_stocks.config import COMPANIES, TRADING_DAYS_PER_YEAR

ANNUALIZE = math.sqrt(TRADING_DAYS_PER_YEAR)


def _by_ticker():
    return Window.partitionBy("ticker").orderBy("date")


def add_daily_metrics(prices: DataFrame) -> DataFrame:
    w = _by_ticker()
    running = w.rowsBetween(Window.unboundedPreceding, Window.currentRow)

    df = (
        prices.withColumn("prev_adj_close", F.lag("adj_close").over(w))
        .withColumn("daily_return_pct", (F.col("adj_close") / F.col("prev_adj_close") - 1) * 100)
        .withColumn("peak_adj_close", F.max("adj_close").over(running))
        .withColumn("drawdown_pct", (F.col("adj_close") / F.col("peak_adj_close") - 1) * 100)
        .withColumn("ma_50", F.avg("close").over(w.rowsBetween(-49, 0)))
        .withColumn("ma_200", F.avg("close").over(w.rowsBetween(-199, 0)))
        .withColumn(
            "volatility_30d_pct",
            F.stddev("daily_return_pct").over(w.rowsBetween(-29, 0)) * F.lit(ANNUALIZE),
        )
        .withColumn("row_num", F.row_number().over(w))
    )

    # Moving averages aren't meaningful until the window is full.
    df = df.withColumn("ma_50", F.when(F.col("row_num") >= 50, F.col("ma_50")))
    df = df.withColumn("ma_200", F.when(F.col("row_num") >= 200, F.col("ma_200")))
    df = df.withColumn(
        "volatility_30d_pct", F.when(F.col("row_num") >= 31, F.col("volatility_30d_pct"))
    )
    return df.drop("prev_adj_close", "peak_adj_close", "row_num")


def common_start_date(prices: DataFrame):
    """Latest first-trading-day across all tickers, so comparisons cover the same period.

    In practice that's Aramco's IPO (2019-12-11), since it listed last.
    """
    return prices.groupBy("ticker").agg(F.min("date").alias("d")).agg(F.max("d")).first()[0]


def add_growth_index(daily: DataFrame, start) -> DataFrame:
    """Value of 100 SAR invested on the common start date, dividends reinvested."""
    base = daily.filter(F.col("date") == F.lit(start)).select(
        "ticker", F.col("adj_close").alias("base_adj_close")
    )
    return (
        daily.join(base, "ticker", "left")
        .withColumn(
            "growth_of_100",
            F.when(
                F.col("date") >= F.lit(start), F.col("adj_close") / F.col("base_adj_close") * 100
            ),
        )
        .drop("base_adj_close")
    )


def monthly_stats(daily: DataFrame) -> DataFrame:
    m = daily.withColumn("month_start", F.trunc("date", "month"))
    last_in_month = Window.partitionBy("ticker", "month_start").orderBy(F.col("date").desc())

    month_end = (
        m.withColumn("rn", F.row_number().over(last_in_month))
        .filter("rn = 1")
        .select("ticker", "month_start", F.col("adj_close").alias("month_end_adj_close"))
    )

    stats = m.groupBy("ticker", "month_start").agg(
        F.min("close").alias("min_close"),
        F.max("close").alias("max_close"),
        F.avg("close").alias("avg_close"),
        F.sum("volume").alias("total_volume"),
        F.count("*").alias("trading_days"),
    )

    prev = Window.partitionBy("ticker").orderBy("month_start")
    return (
        stats.join(month_end, ["ticker", "month_start"])
        .withColumn(
            "monthly_return_pct",
            (F.col("month_end_adj_close") / F.lag("month_end_adj_close").over(prev) - 1) * 100,
        )
        .withColumn("year", F.year("month_start"))
        .withColumn("month", F.month("month_start"))
        .drop("month_end_adj_close")
        .orderBy("ticker", "month_start")
    )


def yearly_stats(daily: DataFrame) -> DataFrame:
    y = daily.withColumn("year", F.year("date"))
    w_year = Window.partitionBy("ticker", "year")
    in_year = w_year.orderBy("date").rowsBetween(Window.unboundedPreceding, Window.currentRow)

    # Drawdown inside each year, measured from that year's own peak.
    y = y.withColumn(
        "year_drawdown_pct",
        (F.col("adj_close") / F.max("adj_close").over(in_year) - 1) * 100,
    )

    stats = y.groupBy("ticker", "year").agg(
        F.min_by("close", "date").alias("first_close"),
        F.max_by("close", "date").alias("last_close"),
        F.min_by("adj_close", "date").alias("first_adj_close"),
        F.max_by("adj_close", "date").alias("last_adj_close"),
        F.avg("close").alias("avg_close"),
        F.min("close").alias("min_close"),
        F.max("close").alias("max_close"),
        F.avg("volume").alias("avg_daily_volume"),
        F.sum("volume").alias("total_volume"),
        (F.stddev("daily_return_pct") * F.lit(ANNUALIZE)).alias("volatility_pct"),
        (-F.min("year_drawdown_pct")).alias("max_drawdown_pct"),
        F.count("*").alias("trading_days"),
        F.min("date").alias("first_date"),
        F.max("date").alias("last_date"),
    )

    # A calendar-year return runs from the previous year's last close to this year's.
    # For the very first year we only have the first close of that year to go on.
    prev = Window.partitionBy("ticker").orderBy("year")
    base = F.coalesce(F.lag("last_adj_close").over(prev), F.col("first_adj_close"))
    return (
        stats.withColumn("year_return_pct", (F.col("last_adj_close") / base - 1) * 100)
        .withColumn(
            "is_partial_year",
            (F.month("first_date") > 1)
            | (F.month("last_date") < 12)
            | ((F.month("last_date") == 12) & (F.dayofmonth("last_date") < 20)),
        )
        .drop("first_adj_close", "last_adj_close", "first_date", "last_date")
        .orderBy("ticker", "year")
    )


def extreme_days(daily: DataFrame, top_n: int = 5) -> DataFrame:
    valid = daily.filter(F.col("daily_return_pct").isNotNull())
    best = Window.partitionBy("ticker").orderBy(F.col("daily_return_pct").desc())
    worst = Window.partitionBy("ticker").orderBy(F.col("daily_return_pct").asc())
    cols = ["ticker", "date", "close", "volume", "daily_return_pct"]

    top = (
        valid.withColumn("rank", F.row_number().over(best))
        .filter(F.col("rank") <= top_n)
        .select(*cols, F.lit("Best").alias("kind"), "rank")
    )
    bottom = (
        valid.withColumn("rank", F.row_number().over(worst))
        .filter(F.col("rank") <= top_n)
        .select(*cols, F.lit("Worst").alias("kind"), "rank")
    )
    return top.unionByName(bottom).orderBy("ticker", "kind", "rank")


def company_summary(daily: DataFrame, start) -> DataFrame:
    """One row per stock, all measured over the same period so they're comparable."""
    period = daily.filter(F.col("date") >= F.lit(start))
    w = _by_ticker()
    running = w.rowsBetween(Window.unboundedPreceding, Window.currentRow)
    period = period.withColumn(
        "period_drawdown_pct",
        (F.col("adj_close") / F.max("adj_close").over(running) - 1) * 100,
    )

    one_year_ago = F.date_sub(F.max("date").over(Window.partitionBy("ticker")), 365)
    period = period.withColumn("in_last_year", F.col("date") > one_year_ago)

    s = period.groupBy("ticker").agg(
        F.min("date").alias("start_date"),
        F.max("date").alias("end_date"),
        F.min_by("close", "date").alias("start_close"),
        F.max_by("close", "date").alias("latest_close"),
        F.min_by("adj_close", "date").alias("start_adj"),
        F.max_by("adj_close", "date").alias("end_adj"),
        F.max("close").alias("all_time_high"),
        F.max_by("date", "close").alias("all_time_high_date"),
        F.min("close").alias("all_time_low"),
        F.min_by("date", "close").alias("all_time_low_date"),
        F.max(F.when(F.col("in_last_year"), F.col("close"))).alias("high_52w"),
        F.min(F.when(F.col("in_last_year"), F.col("close"))).alias("low_52w"),
        F.avg("close").alias("avg_close"),
        F.avg("volume").alias("avg_daily_volume"),
        (F.stddev("daily_return_pct") * F.lit(ANNUALIZE)).alias("volatility_pct"),
        (-F.min("period_drawdown_pct")).alias("max_drawdown_pct"),
        F.min_by("date", "period_drawdown_pct").alias("max_drawdown_date"),
        F.count("*").alias("trading_days"),
    )

    years = F.datediff("end_date", "start_date") / F.lit(365.25)
    s = (
        s.withColumn("years", years)
        .withColumn("total_return_pct", (F.col("end_adj") / F.col("start_adj") - 1) * 100)
        .withColumn(
            "cagr_pct", (F.pow(F.col("end_adj") / F.col("start_adj"), 1 / F.col("years")) - 1) * 100
        )
        # Return per unit of risk, with no risk-free rate. Rough, but good for ranking.
        .withColumn("return_to_risk", F.col("cagr_pct") / F.col("volatility_pct"))
        .drop("start_adj", "end_adj")
    )
    return s.orderBy(F.col("cagr_pct").desc())


def return_correlations(daily: DataFrame, start) -> DataFrame:
    r = daily.filter((F.col("date") >= F.lit(start)) & F.col("daily_return_pct").isNotNull())
    a = r.select("date", F.col("ticker").alias("ticker_a"), F.col("daily_return_pct").alias("ra"))
    b = r.select("date", F.col("ticker").alias("ticker_b"), F.col("daily_return_pct").alias("rb"))
    return (
        a.join(b, "date")
        .groupBy("ticker_a", "ticker_b")
        .agg(F.corr("ra", "rb").alias("correlation"), F.count("*").alias("shared_days"))
        .orderBy("ticker_a", "ticker_b")
    )


def company_dim(spark: SparkSession) -> DataFrame:
    return spark.createDataFrame(
        [(c.ticker, c.name, c.sector) for c in COMPANIES], ["ticker", "company", "sector"]
    )


def date_dim(daily: DataFrame) -> DataFrame:
    bounds = daily.agg(F.min("date").alias("lo"), F.max("date").alias("hi"))
    return (
        bounds.select(F.explode(F.sequence("lo", "hi")).alias("date"))
        .withColumn("year", F.year("date"))
        .withColumn("quarter", F.concat(F.lit("Q"), F.quarter("date")))
        .withColumn("month", F.month("date"))
        .withColumn("month_name", F.date_format("date", "MMM"))
        .withColumn("year_month", F.date_format("date", "yyyy-MM"))
        .withColumn("weekday", F.date_format("date", "EEEE"))
        .orderBy("date")
    )
