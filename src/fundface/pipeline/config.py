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
UNIVERSE_SIZE = 150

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
}
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) fundface-research/0.1"
MIN_REQUEST_INTERVAL = 1.2
MAX_RETRIES = 3
BACKOFF_BASE = 2.0
