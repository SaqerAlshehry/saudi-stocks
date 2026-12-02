# Building the Power BI report

This walks you through building the report in **Power BI web** (app.powerbi.com), which is
what you'll use on a Mac. If you're on Windows with Power BI Desktop, the steps are the same
except for step 1. There you use *Get data → Excel workbook*.

Run the pipeline first so `data/powerbi/saudi_stocks.xlsx` exists and is up to date.

---

## 1. Load the data

1. Go to **app.powerbi.com** → **My workspace**.
2. **New item → Semantic model** (or **Upload → Browse**), pick
   `data/powerbi/saudi_stocks.xlsx`.
   - Upload the **Excel file**, not the CSVs. Each CSV would become its own separate
     dataset and you couldn't link them. The workbook comes in as one model with 8 tables.
   - Tip: put the workbook in **OneDrive** and upload it from there. Then when you rerun the
     pipeline, Power BI picks up the new numbers on its own.
3. Open the new semantic model → **Open data model** (top bar). This is where you set up
   relationships and measures in the browser.

### Things to check before moving on

These all came up on the first real build, so they're worth a quick look in
**Transform data** (Power Query) and the model view:

- **Dates.** Every `date`, `*_date` and `month_start` column should show a calendar icon.
  If any show numbers like `43810`, set the column type to **Date**.
- **`year` and `month` stay as whole numbers.** Don't let them become dates, or 2019 turns
  into 1905. `year_month` should be **Text** (`2019-01`).
- **`dim_company` headers.** If it shows `Column1, Column2…`, use **Transform → Use first
  row as headers**. All-text tables sometimes miss header detection.
- **`ma_200` should be a decimal number.** Its first 199 rows per stock are empty, so type
  detection can guess wrong. If it lacks the Σ icon, set it to **Decimal number**.
- **Set `year` columns to "Don't summarize"** (model view → column → Advanced). That way
  ticking `year` puts it on a chart's X-axis instead of adding it up.
- **Delete the auto-detected relationships** (Manage relationships). Power BI tends to
  route everything through `company_summary` and even links unrelated columns like
  `min_close`. Use the table below instead.

## 2. Relationships

In the model view, drag between these columns. All are *one-to-many*, single direction.

| From (one side)     | To (many side)                  |
|---------------------|---------------------------------|
| `dim_company[ticker]` | `fact_daily_prices[ticker]`   |
| `dim_company[ticker]` | `monthly_stats[ticker]`       |
| `dim_company[ticker]` | `yearly_stats[ticker]`        |
| `dim_company[ticker]` | `extreme_days[ticker]`        |
| `dim_company[ticker]` | `company_summary[ticker]`     |
| `dim_company[ticker]` | `return_correlations[ticker_a]` |
| `dim_date[date]`      | `fact_daily_prices[date]`     |

Then select `dim_date` → **Mark as date table** → column `date`.

Power BI sometimes auto-creates relationships on upload. Delete any that don't match the table.

## 3. Measures

Open [`measures.dax`](measures.dax). For each measure: select the table it belongs to,
click **New measure**, paste it, and set the format:

- `% ` measures (Period Return %, Volatility, Worst Drawdown %, Up Days %, Year Return %,
  CAGR %) → **Percentage**, 1 decimal.
- Prices → **Decimal**, 2 decimals.
- Volume → **Whole number** with thousands separator.

## 4. Theme

**View → Themes → Browse for themes** → pick [`theme.json`](theme.json). It sets the
green/navy/gold palette used below.

## 5. Report pages

### Page 1 — Stock overview (focus: Aramco)

| Visual | Fields | Notes |
|---|---|---|
| Slicer (dropdown) | `dim_company[company]` | Single select, default *Saudi Aramco* |
| Slicer (between) | `dim_date[date]` | Date range |
| 6 × Card | Latest Close, Period Return %, Highest Close, Lowest Close, Volatility (annualized), Worst Drawdown % | Top row |
| Line chart | X: `fact_daily_prices[date]`, Y: `close`, `ma_50`, `ma_200` | Price with 50/200-day averages |
| Area chart | X: `date`, Y: `drawdown_pct` | How far below its peak the stock was |
| Clustered column | X: `yearly_stats[year]`, Y: Year Return % | Conditional colors: green > 0, red < 0 |
| Clustered column | X: `dim_date[year]`, Y: Total Volume | Trading activity by year |
| Line chart | X: `dim_date[month_name]`, Y: Average Close | Add a year slicer next to it (same as the old dashboard) |
| Table | `extreme_days`: kind, rank, date, close, daily_return_pct | Biggest up and down days |
| Card | Data As Of | Small, in a corner |

### Page 2 — Market comparison (all 10 stocks)

| Visual | Fields | Notes |
|---|---|---|
| Line chart | X: `fact_daily_prices[date]`, Y: `growth_of_100` (Average), Legend: `dim_company[company]` | "What 100 SAR became" since Dec 2019 |
| Bar chart | Y: `dim_company[company]`, X: CAGR % | Sort descending |
| Scatter | X: `company_summary[volatility_pct]`, Y: `company_summary[cagr_pct]`, Values/Details: `dim_company[company]`, Size: `avg_daily_volume` | Risk vs return. Top-left is the sweet spot |
| Matrix | Rows: `return_correlations[ticker_a]`, Columns: `return_correlations[ticker_b]`, Values: Avg Correlation | Background color scale, white → green. This is the heatmap |
| Table | `company_summary`: company, latest_close, total_return_pct, cagr_pct, volatility_pct, max_drawdown_pct, return_to_risk | Use data bars on cagr_pct |
| Slicer | `dim_company[sector]` | |

## 6. Screenshot for your CV / GitHub

Once it looks right: **File → Export → PDF**, or take a screenshot of each page. Save them as
`docs/powerbi_overview.png` and `docs/powerbi_comparison.png`, which the main README already
points to.

## Notes on the numbers

- Comparisons on page 2 all start on **11 Dec 2019** (Aramco's first trading day), so every
  stock is measured over the same period.
- Returns use the **adjusted close**, so dividends and Aramco's bonus shares are counted.
  Prices on charts and cards use the regular close.
- Volume is blank from **1 Mar to 18 Jun 2023**. Yahoo's numbers for that stretch are
  broken (hundreds of shares a day for Aramco), so they're left out instead of shown wrong.
