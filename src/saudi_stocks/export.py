import logging
from pathlib import Path

import pandas as pd
from openpyxl.utils import get_column_letter
from pyspark.sql import DataFrame

log = logging.getLogger(__name__)


def to_pandas(df: DataFrame, decimals: int = 4) -> pd.DataFrame:
    pdf = df.toPandas()
    for col in pdf.columns:
        if pd.api.types.is_float_dtype(pdf[col]):
            pdf[col] = pdf[col].round(decimals)
        elif col == "date" or col.endswith("_date") or col == "month_start":
            pdf[col] = pd.to_datetime(pdf[col])
    return pdf


def write_csvs(tables: dict[str, pd.DataFrame], out_dir: Path) -> None:
    # Spark's own CSV writer gives you a folder of part-0000 files with timezone-stamped
    # dates (that's what the old project had). These tables are small, so pandas it is.
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, pdf in tables.items():
        pdf.to_csv(out_dir / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        log.info("Wrote %-26s %6d rows", f"{name}.csv", len(pdf))


def write_workbook(tables: dict[str, pd.DataFrame], path: Path) -> None:
    """One workbook, one sheet per table.

    Power BI web turns every uploaded CSV into its own separate dataset, so you can't
    relate them. An Excel file with several sheets comes in as a single model instead.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        for name, pdf in tables.items():
            # Power BI web ignores Excel's date formatting and loads real date cells as
            # serial numbers (43810 instead of 2019-12-11). ISO text gets auto-detected
            # as a date, so that's what goes in the workbook.
            out = pdf.copy()
            for col in out.columns:
                if pd.api.types.is_datetime64_any_dtype(out[col]):
                    out[col] = out[col].dt.strftime("%Y-%m-%d")
            out.to_excel(xl, sheet_name=name, index=False)
            ws = xl.sheets[name]
            ws.freeze_panes = "A2"
            for i, col in enumerate(out.columns, start=1):
                ws.column_dimensions[get_column_letter(i)].width = max(12, len(col) + 2)
    log.info("Wrote %s", path.name)
