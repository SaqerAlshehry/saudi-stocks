import logging
from pathlib import Path

import pandas as pd

from saudi_stocks import analytics as A
from saudi_stocks.clean import clean_prices, load_raw
from saudi_stocks.config import POWERBI_DIR, PROCESSED_DIR, RAW_DIR
from saudi_stocks.export import to_pandas, write_csvs, write_workbook
from saudi_stocks.spark import get_spark

log = logging.getLogger(__name__)


def run_analysis(raw_dir: Path = RAW_DIR, out_dir: Path = POWERBI_DIR) -> dict[str, pd.DataFrame]:
    if not any(raw_dir.glob("*.csv")):
        raise FileNotFoundError(f"No raw CSVs in {raw_dir}. Run `saudi-stocks download` first.")

    spark = get_spark()
    prices = clean_prices(load_raw(spark, raw_dir)).cache()

    start = A.common_start_date(prices)
    log.info("Comparison period starts %s", start)

    daily = A.add_growth_index(A.add_daily_metrics(prices), start).cache()
    daily.write.mode("overwrite").partitionBy("ticker").parquet(str(PROCESSED_DIR / "daily"))

    spark_tables = {
        "fact_daily_prices": daily,
        "monthly_stats": A.monthly_stats(daily),
        "yearly_stats": A.yearly_stats(daily),
        "extreme_days": A.extreme_days(daily),
        "company_summary": A.company_summary(daily, start),
        "return_correlations": A.return_correlations(daily, start),
        "dim_company": A.company_dim(spark),
        "dim_date": A.date_dim(daily),
    }
    tables = {name: to_pandas(df) for name, df in spark_tables.items()}

    write_csvs(tables, out_dir)
    write_workbook(tables, out_dir / "saudi_stocks.xlsx")
    return tables
