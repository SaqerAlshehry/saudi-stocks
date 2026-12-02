import datetime as dt

from saudi_stocks.clean import RAW_SCHEMA, clean_prices


def raw(spark, rows):
    data = [("AAA", dt.date.fromisoformat(d), c, c, c, c, c, v) for d, c, v in rows]
    return spark.createDataFrame(data, RAW_SCHEMA)


def as_dict(df):
    return {r.date.isoformat(): r for r in df.collect()}


def test_drops_zero_volume_filler_days(spark):
    df = clean_prices(
        raw(
            spark,
            [
                ("2024-01-01", 10.0, 500),
                ("2024-01-02", 10.0, 0),
                ("2024-01-03", 10.2, 600),
            ],
        )
    )
    assert sorted(as_dict(df)) == ["2024-01-01", "2024-01-03"]


def test_drops_duplicate_dates(spark):
    df = clean_prices(
        raw(
            spark,
            [
                ("2024-01-01", 10.0, 500),
                ("2024-01-01", 10.0, 500),
                ("2024-01-02", 10.1, 500),
            ],
        )
    )
    assert df.count() == 2


def test_drops_one_day_price_spike_but_keeps_real_moves(spark):
    df = clean_prices(
        raw(
            spark,
            [
                ("2024-01-01", 43.5, 500),
                ("2024-01-02", 65.8, 500),  # bad print, snaps back next day
                ("2024-01-03", 43.3, 500),
                ("2024-01-04", 39.0, 500),  # a real -10% day that doesn't reverse
                ("2024-01-05", 39.2, 500),
            ],
        )
    )
    days = as_dict(df)
    assert "2024-01-02" not in days
    assert "2024-01-04" in days


def test_blanks_out_impossibly_low_volume(spark):
    rows = [(f"2024-01-{d:02d}", 10.0 + d / 100, 1_000_000) for d in range(1, 21)]
    rows.append(("2024-01-21", 10.3, 550))
    days = as_dict(clean_prices(raw(spark, rows)))

    assert days["2024-01-21"].volume is None
    assert days["2024-01-21"].volume_suspicious
    assert days["2024-01-20"].volume == 1_000_000
