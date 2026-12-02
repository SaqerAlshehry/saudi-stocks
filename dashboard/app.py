from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).resolve().parents[1] / "data" / "powerbi"
GREEN, RED, NAVY, GOLD = "#00843D", "#C0392B", "#1F4E79", "#C9A227"

st.set_page_config(page_title="Saudi Stocks Dashboard", page_icon="📈", layout="wide")


@st.cache_data
def load():
    def read(name, dates=()):
        return pd.read_csv(DATA / f"{name}.csv", parse_dates=list(dates))

    companies = read("dim_company")
    names = dict(zip(companies.ticker, companies.company, strict=True))
    tables = {
        "daily": read("fact_daily_prices", ["date"]),
        "monthly": read("monthly_stats", ["month_start"]),
        "yearly": read("yearly_stats"),
        "extremes": read("extreme_days", ["date"]),
        "summary": read("company_summary", ["start_date", "end_date"]),
        "corr": read("return_correlations"),
    }
    for df in tables.values():
        for col in ("ticker", "ticker_a", "ticker_b"):
            if col in df:
                df[col.replace("ticker", "company")] = df[col].map(names)
    tables["companies"] = companies
    return tables


if not (DATA / "fact_daily_prices.csv").exists():
    st.error("No data yet. Run `uv run saudi-stocks run` from the project folder first.")
    st.stop()

t = load()
companies = t["companies"]

st.title("Saudi Stocks Dashboard")
st.caption(
    f"10 Tadawul stocks · daily prices from Yahoo Finance · "
    f"data as of {t['daily'].date.max():%d %b %Y}"
)

overview, comparison, notes = st.tabs(["Stock overview", "Market comparison", "About the data"])

# ---------------------------------------------------------------- overview
with overview:
    left, right = st.columns([1, 2])
    company = left.selectbox("Company", companies.company, index=0)
    ticker = companies.set_index("company").ticker[company]

    d = t["daily"][t["daily"].ticker == ticker]
    lo, hi = d.date.min().date(), d.date.max().date()
    start, end = right.slider(
        "Period", min_value=lo, max_value=hi, value=(lo, hi), format="MMM YYYY"
    )
    d = d[(d.date.dt.date >= start) & (d.date.dt.date <= end)]

    period_return = d.adj_close.iloc[-1] / d.adj_close.iloc[0] - 1
    vol = d.daily_return_pct.std() * (250**0.5)
    # Drawdown inside the chosen window, from the window's own peak.
    window_dd = (d.adj_close / d.adj_close.cummax() - 1).min()

    c = st.columns(6)
    c[0].metric(
        "Latest close (SAR)", f"{d.close.iloc[-1]:.2f}", f"{d.daily_return_pct.iloc[-1]:+.2f}%"
    )
    c[1].metric("Period return", f"{period_return:+.1%}")
    c[2].metric("Highest close", f"{d.close.max():.2f}")
    c[3].metric("Lowest close", f"{d.close.min():.2f}")
    c[4].metric("Volatility (yr)", f"{vol:.1f}%")
    c[5].metric("Worst drawdown", f"{window_dd:.1%}")

    fig = go.Figure()
    fig.add_scatter(x=d.date, y=d.close, name="Close", line=dict(color=NAVY, width=1.6))
    fig.add_scatter(x=d.date, y=d.ma_50, name="50-day avg", line=dict(color=GOLD, width=1.2))
    fig.add_scatter(x=d.date, y=d.ma_200, name="200-day avg", line=dict(color=GREEN, width=1.2))
    fig.update_layout(
        title="Price (SAR)",
        height=380,
        hovermode="x unified",
        legend=dict(orientation="h", y=1.1),
        margin=dict(t=60, b=10),
    )
    st.plotly_chart(fig, use_container_width=True)

    a, b = st.columns(2)
    dd = px.area(d, x="date", y="drawdown_pct", title="Distance from all-time peak (%)")
    dd.update_traces(line_color=RED, fillcolor="rgba(192,57,43,0.25)")
    dd.update_layout(height=300, yaxis_title=None, xaxis_title=None, margin=dict(t=50, b=10))
    a.plotly_chart(dd, use_container_width=True)

    y = t["yearly"][t["yearly"].ticker == ticker].copy()
    y["label"] = y.year.astype(str) + y.is_partial_year.map({True: "*", False: ""})
    yr = px.bar(
        y,
        x="label",
        y="year_return_pct",
        title="Return by year (%)  ·  * partial year",
        color=y.year_return_pct > 0,
        color_discrete_map={True: GREEN, False: RED},
        category_orders={"label": list(y.label)},
    )
    yr.update_layout(
        height=300,
        showlegend=False,
        xaxis_title=None,
        yaxis_title=None,
        xaxis_type="category",
        margin=dict(t=50, b=10),
    )
    b.plotly_chart(yr, use_container_width=True)

    a, b = st.columns(2)
    vy = px.bar(
        y,
        x="label",
        y="total_volume",
        title="Shares traded by year",
        color_discrete_sequence=[NAVY],
    )
    vy.update_layout(
        height=300,
        xaxis_title=None,
        yaxis_title=None,
        xaxis_type="category",
        margin=dict(t=50, b=10),
    )
    a.plotly_chart(vy, use_container_width=True)

    m = t["monthly"][t["monthly"].ticker == ticker]
    pick_year = b.selectbox("Monthly average close for", sorted(m.year.unique(), reverse=True))
    mm = m[m.year == pick_year]
    ml = px.line(
        mm,
        x=mm.month_start.dt.strftime("%b"),
        y="avg_close",
        markers=True,
        title=f"Average close by month, {pick_year}",
        color_discrete_sequence=[GREEN],
    )
    ml.update_layout(height=260, xaxis_title=None, yaxis_title=None, margin=dict(t=50, b=10))
    b.plotly_chart(ml, use_container_width=True)

    st.subheader("Biggest single-day moves")
    e = t["extremes"][t["extremes"].ticker == ticker]
    best, worst = st.columns(2)
    moves = e.assign(
        Date=e.date.dt.strftime("%d %b %Y"),
        Close=e.close.map("{:.2f}".format),
        Change=e.daily_return_pct.map("{:+.2f}%".format),
        Volume=e.volume.map(lambda v: "n/a" if pd.isna(v) else f"{v:,.0f}"),
    )
    cols = ["Date", "Close", "Change", "Volume"]
    best.caption("Best days")
    best.dataframe(moves[moves.kind == "Best"][cols], hide_index=True, use_container_width=True)
    worst.caption("Worst days")
    worst.dataframe(moves[moves.kind == "Worst"][cols], hide_index=True, use_container_width=True)

# ---------------------------------------------------------------- comparison
with comparison:
    s = t["summary"]
    st.caption(
        f"All stocks measured over the same period: "
        f"{s.start_date.min():%d %b %Y} → {s.end_date.max():%d %b %Y}"
    )

    g = t["daily"].dropna(subset=["growth_of_100"])
    growth = px.line(
        g,
        x="date",
        y="growth_of_100",
        color="company",
        title="What 100 SAR invested became (dividends reinvested)",
    )
    growth.add_hline(y=100, line_dash="dot", line_color="gray")
    growth.update_layout(
        height=420, yaxis_title="SAR", xaxis_title=None, legend_title=None, margin=dict(t=50, b=10)
    )
    st.plotly_chart(growth, use_container_width=True)

    a, b = st.columns(2)
    ranked = s.sort_values("cagr_pct")
    cagr = px.bar(
        ranked,
        x="cagr_pct",
        y="company",
        orientation="h",
        title="Average yearly return, CAGR (%)",
        color=ranked.cagr_pct > 0,
        color_discrete_map={True: GREEN, False: RED},
    )
    cagr.update_layout(
        height=400, showlegend=False, xaxis_title=None, yaxis_title=None, margin=dict(t=50, b=10)
    )
    a.plotly_chart(cagr, use_container_width=True)

    risk = px.scatter(
        s,
        x="volatility_pct",
        y="cagr_pct",
        text="company",
        size="avg_daily_volume",
        title="Risk vs return",
        size_max=40,
        color_discrete_sequence=[NAVY],
    )
    risk.update_traces(textposition="top center")
    risk.add_hline(y=0, line_dash="dot", line_color="gray")
    risk.update_layout(
        height=400,
        xaxis_title="Volatility per year (%)",
        yaxis_title="CAGR (%)",
        margin=dict(t=50, b=10),
    )
    b.plotly_chart(risk, use_container_width=True)

    corr = t["corr"].pivot(index="company_a", columns="company_b", values="correlation")
    heat = px.imshow(
        corr,
        text_auto=".2f",
        color_continuous_scale=["#FFFFFF", GREEN],
        zmin=0,
        zmax=1,
        title="How closely daily returns move together",
    )
    heat.update_layout(height=520, xaxis_title=None, yaxis_title=None, margin=dict(t=50, b=10))
    st.plotly_chart(heat, use_container_width=True)

    st.subheader("Scorecard")
    scorecard = pd.DataFrame(
        {
            "Company": s.company,
            "Sector": s.ticker.map(companies.set_index("ticker").sector),
            "Latest close": s.latest_close.map("{:.2f}".format),
            "Total return": s.total_return_pct.map("{:+.1f}%".format),
            "CAGR": s.cagr_pct.map("{:+.1f}%".format),
            "Volatility": s.volatility_pct.map("{:.1f}%".format),
            "Max drawdown": s.max_drawdown_pct.map("-{:.1f}%".format),
            "Return / risk": s.return_to_risk.map("{:.2f}".format),
            "All-time high": s.all_time_high.map("{:.2f}".format)
            + " ("
            + pd.to_datetime(s.all_time_high_date).dt.strftime("%b %Y")
            + ")",
        }
    )
    st.dataframe(scorecard, hide_index=True, use_container_width=True)

# ---------------------------------------------------------------- notes
with notes:
    st.markdown(
        """
**Source.** Daily prices for 10 Tadawul stocks, downloaded from Yahoo Finance with
`yfinance`, then cleaned and analyzed with PySpark. The same tables feed the Power BI report.

**How the numbers are calculated**
- *Returns, CAGR, volatility and drawdown* use the **adjusted close**, so dividends and
  Aramco's bonus shares count as returns instead of looking like price drops.
- *Prices on charts and cards* are the regular close, as you'd see on any trading app.
- *Volatility* is the standard deviation of daily returns × √250 (≈ trading days a year).
- *Comparisons* all start on Aramco's first trading day, so every stock covers the same period.

**Data issues fixed in cleaning**
- Yahoo adds filler rows on holidays (same price as the day before, zero volume). Those are
  dropped, about 60 per stock.
- Volume from **1 Mar to 18 Jun 2023** is broken for 9 of the 10 stocks (Aramco shows days
  with ~500 shares traded). Prices on those days are fine, so they're kept, but the volume is
  left blank instead of shown wrong.

*For learning and portfolio purposes. Not investment advice.*
"""
    )
