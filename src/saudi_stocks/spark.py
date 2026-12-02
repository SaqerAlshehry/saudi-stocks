import os
import sys
from pathlib import Path

from pyspark.sql import SparkSession

LOG_CONFIG = Path(__file__).with_name("log4j2.properties")


def get_spark(app_name: str = "saudi-stocks") -> SparkSession:
    # Make Spark's Python workers use the same interpreter as the project venv.
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
    spark = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        # Riyadh time, so dates never shift by a day on the way out.
        .config("spark.sql.session.timeZone", "Asia/Riyadh")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.execution.arrow.pyspark.enabled", "true")
        .config("spark.driver.extraJavaOptions", f"-Dlog4j2.configurationFile={LOG_CONFIG}")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark
