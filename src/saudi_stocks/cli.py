import argparse
import logging
import sys

from saudi_stocks.config import TICKERS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="saudi-stocks", description="Download, analyze and export Saudi stock data."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    dl = sub.add_parser("download", help="fetch fresh daily prices from Yahoo Finance")
    dl.add_argument("--tickers", nargs="+", default=TICKERS, metavar="TICKER")

    sub.add_parser("analyze", help="run the PySpark analysis and write Power BI CSVs")

    run = sub.add_parser("run", help="download + analyze")
    run.add_argument("--tickers", nargs="+", default=TICKERS, metavar="TICKER")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("py4j").setLevel(logging.WARNING)

    # Imported here so `--help` stays instant instead of waiting on Spark/yfinance.
    if args.command in ("download", "run"):
        from saudi_stocks.download import download_all

        download_all(args.tickers)
    if args.command in ("analyze", "run"):
        from saudi_stocks.pipeline import run_analysis

        run_analysis()
    return 0


if __name__ == "__main__":
    sys.exit(main())
