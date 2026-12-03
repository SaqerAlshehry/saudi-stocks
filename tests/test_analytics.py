import datetime as dt

import pytest

from saudi_stocks import analytics as A


def by_date(df, ticker="AAA"):
    return {r.date.isoformat(): r for r in df.filter(f"ticker = '{ticker}'").collect()}


def test_daily_return_and_drawdown(make_prices):
    daily = A.add_daily_metrics(
        make_prices(
            [
                ("AAA", "2024-01-01", 100.0),
                ("AAA", "2024-01-02", 110.0),
                ("AAA", "2024-01-03", 88.0),
            ]
        )
    )
    d = by_date(daily)
    assert d["2024-01-01"].daily_return_pct is None
    assert d["2024-01-02"].daily_return_pct == pytest.approx(10.0)
    assert d["2024-01-03"].daily_return_pct == pytest.approx(-20.0)
    # 88 is 20% below the 110 peak
    assert d["2024-01-03"].drawdown_pct == pytest.approx(-20.0)


def test_returns_do_not_leak_between_tickers(make_prices):
    daily = A.add_daily_metrics(
        make_prices(
            [
                ("AAA", "2024-01-01", 100.0),
                ("BBB", "2024-01-02", 50.0),
            ]
        )
    )
    assert by_date(daily, "BBB")["2024-01-02"].daily_return_pct is None


def test_yearly_return_runs_from_previous_year_end(make_prices):
    # Measuring first-close-to-last-close inside each year would skip the move between
    # New Year's Eve and the first trading day, so the base is last year's close.
    daily = A.add_daily_metrics(
        make_prices(
            [
                ("AAA", "2023-06-01", 80.0),
                ("AAA", "2023-12-31", 100.0),
                ("AAA", "2024-01-02", 90.0),
                ("AAA", "2024-12-30", 120.0),
            ]
        )
    )
    years = {r.year: r for r in A.yearly_stats(daily).collect()}
    assert years[2023].year_return_pct == pytest.approx(25.0)
    assert years[2024].year_return_pct == pytest.approx(20.0)


def test_cagr_for_a_doubling_over_two_years(make_prices):
    daily = A.add_daily_metrics(
        make_prices(
            [
                ("AAA", "2020-01-01", 100.0),
                ("AAA", "2021-01-01", 150.0),
                ("AAA", "2022-01-01", 200.0),
            ]
        )
    )
    s = A.company_summary(daily, dt.date(2020, 1, 1)).first()
    assert s.total_return_pct == pytest.approx(100.0)
    assert s.cagr_pct == pytest.approx(41.42, abs=0.05)


def test_growth_index_starts_at_100_on_common_date(make_prices):
    prices = make_prices(
        [
            ("AAA", "2024-01-01", 10.0),
            ("AAA", "2024-01-02", 20.0),
            ("AAA", "2024-01-03", 30.0),
            ("BBB", "2024-01-02", 5.0),
            ("BBB", "2024-01-03", 6.0),
        ]
    )
    start = A.common_start_date(prices)
    assert start == dt.date(2024, 1, 2)

    daily = A.add_growth_index(A.add_daily_metrics(prices), start)
    a = by_date(daily, "AAA")
    assert a["2024-01-01"].growth_of_100 is None
    assert a["2024-01-02"].growth_of_100 == pytest.approx(100.0)
    assert a["2024-01-03"].growth_of_100 == pytest.approx(150.0)
    assert by_date(daily, "BBB")["2024-01-03"].growth_of_100 == pytest.approx(120.0)


def test_monthly_return_uses_month_end_prices(make_prices):
    daily = A.add_daily_metrics(
        make_prices(
            [
                ("AAA", "2024-01-10", 100.0),
                ("AAA", "2024-01-31", 100.0),
                ("AAA", "2024-02-15", 130.0),
                ("AAA", "2024-02-29", 110.0),
            ]
        )
    )
    m = {r.month: r for r in A.monthly_stats(daily).collect()}
    assert m[1].monthly_return_pct is None
    assert m[2].monthly_return_pct == pytest.approx(10.0)
    assert m[2].max_close == 130.0


def test_extreme_days_ranks_best_and_worst(make_prices):
    daily = A.add_daily_metrics(
        make_prices(
            [
                ("AAA", "2024-01-01", 100.0),
                ("AAA", "2024-01-02", 105.0),
                ("AAA", "2024-01-03", 94.5),
                ("AAA", "2024-01-04", 95.0),
            ]
        )
    )
    rows = A.extreme_days(daily, top_n=1).collect()
    best = next(r for r in rows if r.kind == "Best")
    worst = next(r for r in rows if r.kind == "Worst")
    assert best.date == dt.date(2024, 1, 2)
    assert worst.date == dt.date(2024, 1, 3)


def test_identical_stocks_are_perfectly_correlated(make_prices):
    closes = [100.0, 102.0, 99.0, 101.0, 104.0]
    rows = [("AAA", f"2024-01-0{i + 1}", c) for i, c in enumerate(closes)]
    rows += [("BBB", f"2024-01-0{i + 1}", c * 2) for i, c in enumerate(closes)]
    daily = A.add_daily_metrics(make_prices(rows))

    corr = A.return_correlations(daily, dt.date(2024, 1, 1))
    pair = corr.filter("ticker_a = 'AAA' AND ticker_b = 'BBB'").first()
    assert pair.correlation == pytest.approx(1.0)
