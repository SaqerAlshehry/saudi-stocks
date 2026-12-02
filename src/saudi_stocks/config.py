from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
POWERBI_DIR = DATA_DIR / "powerbi"

START_DATE = "2019-01-01"

# Tadawul has roughly 250 trading days a year (Sun–Thu, minus holidays).
TRADING_DAYS_PER_YEAR = 250


@dataclass(frozen=True)
class Company:
    ticker: str
    name: str
    sector: str


COMPANIES = [
    Company("2222.SR", "Saudi Aramco", "Energy"),
    Company("2010.SR", "SABIC", "Materials"),
    Company("1211.SR", "Ma'aden", "Materials"),
    Company("1120.SR", "Al Rajhi Bank", "Banks"),
    Company("1180.SR", "Saudi National Bank", "Banks"),
    Company("7010.SR", "stc", "Telecom"),
    Company("5110.SR", "Saudi Electricity", "Utilities"),
    Company("2050.SR", "Savola", "Food & Staples"),
    Company("4003.SR", "Extra", "Retail"),
    Company("1810.SR", "Seera", "Consumer Services"),
]

TICKERS = [c.ticker for c in COMPANIES]
DEFAULT_FOCUS = "2222.SR"
