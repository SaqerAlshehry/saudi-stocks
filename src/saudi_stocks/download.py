import logging

import pandas as pd
import yfinance as yf

from saudi_stocks.config import RAW_DIR, START_DATE, TICKERS

log = logging.getLogger(__name__)

COLUMNS = ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]


def download_ticker(ticker: str, start: str = START_DATE) -> pd.DataFrame:
    df = yf.download(
        ticker,
        start=start,
        interval="1d",
        auto_adjust=False,
        progress=False,
        multi_level_index=False,
    )
    if df.empty:
        raise RuntimeError(f"Yahoo returned no data for {ticker}")

    df = df.reset_index()
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    df = df[COLUMNS]
    df.insert(0, "Ticker", ticker)
    return df


def download_all(tickers: list[str] | None = None) -> list[str]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for ticker in tickers or TICKERS:
        df = download_ticker(ticker)
        path = RAW_DIR / f"{ticker}.csv"
        df.to_csv(path, index=False)
        log.info("Saved %s (%d rows, %s → %s)", path.name, len(df), df.Date.min(), df.Date.max())
        saved.append(ticker)
    return saved
