"""Paths, constants and validation thresholds for Track A's monthly pipeline."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
CURATED = DATA / "curated"
MANIFEST = DATA / "MANIFEST.csv"

CONTRACT_VERSION = "1.0"
PIPELINE_VERSION = "0.2.0"
DEFAULT_MONTH = "2026-10"

# The universe is AAUM-ranked within the five AMCs whose disclosures Track A
# fetches. A global top-150 spans ~25 AMCs and would make 90% coverage impossible.
TARGET_AMCS: dict[str, str] = {
    "HDFC": "HDFC Mutual Fund",
    "ICICI": "ICICI Prudential Mutual Fund",
    "NIPPON": "Nippon India Mutual Fund",
    "PPFAS": "PPFAS Mutual Fund",
    "SBI": "SBI Mutual Fund",
}
AMC_BY_NAME = {v: k for k, v in TARGET_AMCS.items()}
# Additional AMCs seen in real CAS statements. They are not in TARGET_AMCS
# (which drives the top-150 ranking) but are valid string values in fund_master.
for _name, _code in {
    "Bandhan Mutual Fund": "BANDHAN",
    "Motilal Oswal Mutual Fund": "MOTILAL",
    "Mirae Asset Mutual Fund": "MIRAE",
    "Tata Mutual Fund": "TATA",
}.items():
    AMC_BY_NAME.setdefault(_name, _code)

UNIVERSE_SIZE = 150

# CAS-driven watchlist: public scheme ISINs that must be included even when
# their AMC or category is outside the top-150 five-AMC screen. "holdings"
# schemes need a disclosure parser; "nav_only" schemes are ETF/gold products
# with no equity disclosure — they contribute value, fees and NAV-based risk
# but no stock exposure.
WATCHLIST: dict[str, str] = {
    "INF194KB1AL4": "holdings",       # Bandhan Small Cap Fund
    "INF247L01999": "holdings",       # Motilal Oswal Large and Midcap Fund
    "INF247L01CW5": "holdings",       # Motilal Oswal Nifty India Defence Index
    "INF769K01HP3": "nav_only",       # Mirae Asset S&P 500 Top 50 ETF
    "INF179KC1965": "nav_only",       # HDFC Nifty 50 ETF
    "INF732E01045": "nav_only",       # Nippon India ETF Nifty Next 50
    "INF277KA1976": "nav_only",       # Tata Gold ETF
    "INF200K01RP8": "nav_only",       # SBI Gold Fund
}
WATCHLIST_HOLDINGS_AMCS = {"BANDHAN", "MOTILAL"}

# These AMCs render their disclosure files client-side (Bandhan) or expose them
# only through a JS-built link (Motilal). Static scraping cannot find them, so a
# missing cached file produces an exact manual step instead of silent omission.
WATCHLIST_MANUAL_STEPS: dict[str, str] = {
    "BANDHAN": (
        "Open https://www.bandhanmutual.com/statutory-disclosures/"
        "scheme-portfolios/monthly-half-yearly, choose 'Monthly and Half Yearly', "
        "the year and month, then the scheme; click the XLSX row and save it as "
        "data/raw/BANDHAN_<scheme>_<YYYY-MM>.xlsx"
    ),
    "MOTILAL": (
        "Open https://www.motilaloswalmf.com/downloads/scheme-portfolio-details, "
        "click 'Scheme Portfolio Details <Month> <Year> xlsx', and save it as "
        "data/raw/MOTILAL_monthly_portfolio_<YYYY-MM>.xlsx"
    ),
}

EQUITY_CATEGORY = r"Equity Scheme|Index Fund"  # NAVAll names index funds separately
SEGREGATED_RE = r"segregat|illiquid"

# Levels: hard failures replace a scheme's new holdings with last month's rows;
# warnings are kept and explained in the quality report.
WEIGHT_SUM_PCT = (80.0, 105.0)   # hard, equity-like share of NAV; residual is cash/debt
ROW_DRIFT = 0.30                 # warn, vs previous month
ISIN_LENGTH = 12                 # hard

DISCLOSURE_PAGES = {
    "NIPPON": "https://mf.nipponindiaim.com/investor-service/downloads/factsheet-portfolio-and-other-disclosures",
    "HDFC": "https://www.hdfcfund.com/statutory-disclosure/portfolio/monthly-portfolio",
    "SBI": "https://www.sbimf.com/portfolios",
    "ICICI": "https://www.advisorkhoj.com/form-download-centre/Mutual/ICICI-Prudential-Mutual-Fund/Monthly-Portfolio-Disclosures",
    "PPFAS": "https://amc.ppfas.com/downloads/factsheet/",
    "BANDHAN": "https://www.bandhanmutual.com/statutory-disclosures/scheme-portfolios/monthly-half-yearly",
    "MOTILAL": "https://www.motilaloswalmf.com/downloads/scheme-portfolio-details",
}
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) fundface-research/0.1"
MIN_REQUEST_INTERVAL = 1.2
MAX_RETRIES = 3
BACKOFF_BASE = 2.0
