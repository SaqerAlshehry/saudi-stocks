# Saudi Stocks Analytics: PySpark → Power BI

An end-to-end analytics project on **10 of the largest Saudi (Tadawul) stocks**.
Daily prices go through a tested **PySpark** pipeline that
cleans the data, computes performance and risk metrics, and exports a model that's ready to
load into **Power BI**. A **Streamlit** dashboard shows the same results straight from Python.

[![Open the live dashboard](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://saudi-stocks.streamlit.app)
![CI](https://github.com/SaqerAlshehry/saudi-stocks/actions/workflows/ci.yml/badge.svg)

**Live demo:** [saudi-stocks.streamlit.app](https://saudi-stocks.streamlit.app). It may take
~30 seconds to wake up if nobody has opened it recently.

### Power BI report: stock overview
![Power BI stock overview page](docs/powerbi_overview.png)

### Power BI report: market comparison
![Power BI market comparison page](docs/powerbi_comparison.png)

---

## What it answers

- How has each stock performed since Aramco listed (Dec 2019)? What would 100 SAR have become?
- Which stocks gave the best return **for the risk taken**?
- How deep were the worst falls, and when did they happen?
- Which years were good or bad, and what were the biggest single-day moves?
- Which stocks move together? (Useful if you're thinking about diversification.)

## Results at a glance

Same period for every stock: **11 Dec 2019 → 2 Dec 2026**, dividends included.

| Company | Total return | CAGR | Volatility / yr | Worst drawdown |
|---|---:|---:|---:|---:|
| Ma'aden | +322.2% | +22.9% | 35.4% | −39.6% |
| Al Rajhi Bank | +175.8% | +15.7% | 22.8% | −42.8% |
| Extra | +114.7% | +11.6% | 27.0% | −40.5% |
| stc | +50.3% | +6.0% | 18.9% | −34.5% |
| Savola | +48.4% | +5.8% | 31.3% | −47.6% |
| Saudi National Bank | +38.6% | +4.8% | 25.3% | −47.9% |
| Saudi Aramco | +26.4% | +3.4% | 16.6% | −28.5% |
| Saudi Electricity | −0.7% | −0.1% | 24.8% | −50.6% |
| Seera | −14.2% | −2.2% | 30.9% | −60.3% |
| SABIC | −28.2% | −4.6% | 23.0% | −61.3% |

A few things that stand out:
- **Aramco is the calmest stock in the group.** It has the lowest volatility and the
  shallowest drawdown, but also one of the lowest returns. It behaves more like a
  dividend stock than a growth stock.
- **Ma'aden returned the most but swung the hardest**, with volatility more than twice Aramco's.
- **Al Rajhi** had the best return for the risk taken of the ten.
- Aramco's **biggest daily moves (+9.9% and −9.1%) were both in March 2020**, during the
  oil price war. That's close to Tadawul's ±10% daily limit.
- Daily returns are only loosely linked (most correlations are 0.2–0.5). The banks move
  together the most: Al Rajhi and SNB at 0.58.

*(These figures are from the last pipeline run. Rerun it and they update.)*

---

## How it works

```text
Yahoo Finance ──► download.py ──► data/raw/*.csv
                                       │
                                       ▼
                        clean.py   (PySpark)  drop filler days, bad prints,
                                       │      blank out broken volume
                                       ▼
                     analytics.py  (PySpark)  returns, drawdowns, volatility,
                                       │      yearly/monthly stats, correlations
                                       ▼
                        export.py ──► data/powerbi/*.csv + saudi_stocks.xlsx
                                       │
                         ┌─────────────┴─────────────┐
                         ▼                           ▼
                    Power BI report          Streamlit dashboard
```

### Output tables (star schema)

| Table | Grain | What's in it |
|---|---|---|
| `fact_daily_prices` | stock × day | OHLC, volume, daily return, drawdown, 50/200-day averages, 30-day volatility, growth of 100 SAR |
| `monthly_stats` | stock × month | min/max/avg close, volume, monthly return |
| `yearly_stats` | stock × year | yearly return, volatility, max drawdown, volume |
| `company_summary` | stock | total return, CAGR, volatility, max drawdown, all-time and 52-week high/low |
| `extreme_days` | stock × top 5 | best and worst trading days |
| `return_correlations` | stock × stock | correlation of daily returns |
| `dim_company`, `dim_date` | — | company names and sectors, calendar table |

### Data cleaning

The raw Yahoo data has real problems, and the pipeline fixes them instead of hiding them:

- **Filler rows.** On holidays Yahoo repeats the previous close with zero volume, about 60
  days per stock. They aren't trading days and would add fake 0% returns, so they're dropped.
- **Broken volume, Mar–Jun 2023.** For 9 of the 10 stocks Yahoo reports a few hundred shares
  a day (Aramco: 550 shares on 15 Mar 2023). Prices on those days are fine, so they're kept,
  but volume is set to blank and flagged in `volume_suspicious`.
- **Bad price prints.** Ma'aden shows 65.78 SAR on 8 Jun 2023, between two days at around 43.5.
  Tadawul caps daily moves at ±10%, so a jump past that which reverses the next day is
  removed.

### Calculation choices

- Returns use the **adjusted close**, so dividends and Aramco's bonus shares count as
  return. Price levels (highs, lows, charts) use the regular close.
- **Yearly return** runs from the previous year's last close to this year's last close.
  The original notebook used the first and last close *within* the year, which misses the
  move into the first trading day.
- **Volatility** = standard deviation of daily returns × √250 (Tadawul trades about 250 days a year).
- **Comparisons** all start on Aramco's first trading day, so every stock covers the same period.

---

## Getting started

You need **Python 3.10–3.13**, **Java 17+** (for Spark) and [**uv**](https://docs.astral.sh/uv/).

```bash
uv sync --extra dashboard        # creates .venv and installs everything
uv run saudi-stocks run          # download fresh prices + run the analysis (~20s)
uv run streamlit run dashboard/app.py
uv run pytest                    # 14 tests
```

Other commands:

```bash
uv run saudi-stocks download --tickers 2222.SR 1120.SR   # just some stocks
uv run saudi-stocks analyze                              # rerun analysis on existing data
```

### In VS Code

Open the folder and install the recommended extensions when prompted. Then:
- **Run and Debug** (⇧⌘D) has ready-made configs: *Pipeline*, *Dashboard*, *Tests*.
- **⇧⌘B** runs the full pipeline. **Terminal → Run Task** lists everything else.
- Tests show up in the Testing sidebar.

### Power BI

See **[powerbi/POWERBI_GUIDE.md](powerbi/POWERBI_GUIDE.md)** for the step-by-step guide:
loading the workbook, relationships, the [DAX measures](powerbi/measures.dax), the
[theme](powerbi/theme.json) and the layout of each page. It works in Power BI web, so a Mac is fine.

---

## Project structure

```text
saudi-stocks-analytics/
├─ src/saudi_stocks/
│  ├─ config.py        tickers, paths, constants
│  ├─ download.py      Yahoo Finance → data/raw
│  ├─ spark.py         Spark session setup
│  ├─ clean.py         cleaning rules
│  ├─ analytics.py     all metrics (PySpark)
│  ├─ export.py        CSV + Excel output for Power BI
│  ├─ pipeline.py      wires it all together
│  └─ cli.py           `saudi-stocks` command
├─ dashboard/app.py    Streamlit dashboard
├─ powerbi/            guide, DAX measures, theme
├─ tests/              pytest suite
├─ data/
│  ├─ raw/             downloaded prices (committed)
│  └─ powerbi/         analysis output (committed)
├─ .vscode/            interpreter, debug configs, tasks
└─ .github/workflows/  CI: lint + tests on every push
```

## Built with

PySpark · pandas · yfinance · Power BI · Streamlit · Plotly · pytest · Ruff · uv · GitHub Actions
