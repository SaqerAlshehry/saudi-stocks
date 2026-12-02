import datetime as dt

import pytest

from saudi_stocks.spark import get_spark


@pytest.fixture(scope="session")
def spark():
    session = get_spark("saudi-stocks-tests")
    yield session
    session.stop()


@pytest.fixture
def make_prices(spark):
    """Build a tiny cleaned-prices DataFrame from (ticker, date, close) rows.

    adj_close equals close and volume is constant unless given, which keeps the
    expected numbers easy to work out by hand.
    """

    def build(rows):
        full = []
        for row in rows:
            ticker, date, close, *rest = row
            volume = rest[0] if rest else 1000
            full.append(
                (
                    ticker,
                    dt.date.fromisoformat(date),
                    close,
                    close,
                    close,
                    close,
                    close,
                    volume,
                    False,
                )
            )
        cols = [
            "ticker",
            "date",
            "open",
            "high",
            "low",
            "close",
            "adj_close",
            "volume",
            "volume_suspicious",
        ]
        return spark.createDataFrame(full, cols)

    return build
