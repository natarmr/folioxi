"""Twelve synthetic portfolios that pressure-test the scoring formulas.

Every value here is invented. Expectations are *ranges*, not exact numbers: the
point is to catch formulas that give odd results, not to freeze one output.
"""

from __future__ import annotations

from datetime import date

from fundface.engine.models import ManualEntry, Portfolio
from fundface.engine.ingest import portfolio_from_manual

from synthetic import (
    AS_OF, FakeReference, PLAN_ISINS, monthly_sips, manual_portfolio,
)


def sips(scheme, n=12, amount=1000, start=date(2025, 11, 15), price=96, every=1):
    return monthly_sips(scheme, n, amount, start, nav=price, every_months=every)


def good_diversified() -> Portfolio:
    return manual_portfolio([
        ("FUND_A", None, sips("FUND_A", price=93), "Direct"),
        ("FUND_C", None, sips("FUND_C", price=93), "Direct"),
        ("FUND_D", None, sips("FUND_D", price=93), "Direct"),
        ("FUND_E", None, sips("FUND_E", price=93), "Direct"),
    ])


def bad_overlapper() -> Portfolio:
    large_caps = ["FUND_A", "FUND_B", "FUND_C", "FUND_F", "FUND_G",
                  "FUND_H", "FUND_I", "FUND_J"]
    return manual_portfolio([(s, None, sips(s), "Direct") for s in large_caps])


def brand_new_sip() -> Portfolio:
    return manual_portfolio([
        ("FUND_A", None, sips("FUND_A", n=1, start=date(2026, 11, 15), price=100), "Direct"),
    ])


def heavy_redemptions() -> Portfolio:
    buys = sips("FUND_A", n=24, amount=1000)
    sells = [
        {"date": date(2026, 9, 15), "amount": 15000, "kind": "redemption", "price": 110},
        {"date": date(2026, 10, 15), "amount": 5000, "kind": "redemption", "price": 110},
    ]
    return manual_portfolio([("FUND_A", 250.0, buys + sells, "Direct")])


def single_index() -> Portfolio:
    return manual_portfolio([("INDEX_1", None, sips("INDEX_1"), "Direct")])


def only_index_funds() -> Portfolio:
    return manual_portfolio([
        ("INDEX_1", None, sips("INDEX_1"), "Direct"),
        ("INDEX_2", None, sips("INDEX_2"), "Direct"),
    ])


def single_fund() -> Portfolio:
    return manual_portfolio([("FUND_A", None, sips("FUND_A"), "Direct")])


def concentrated() -> Portfolio:
    return manual_portfolio([("CONC_FUND", None, sips("CONC_FUND"), "Direct")])


def high_fee() -> Portfolio:
    return manual_portfolio([
        ("FUND_A", None, sips("FUND_A", price=95), "Regular"),
        ("FUND_B", None, sips("FUND_B", price=95), "Regular"),
    ])


def volatile() -> Portfolio:
    return manual_portfolio([("VOL_FUND", None, sips("VOL_FUND"), "Direct")])


def unmapped_scheme() -> Portfolio:
    entry = ManualEntry(
        scheme_name="Mystery Fund With No Mapping",
        isin="INF999Z99",
        plan="Direct",
        units=100.0,
        nav=100.0,
        purchases=sips("FUND_A", n=6),
    )
    return portfolio_from_manual([entry], FakeReference(), valuation_date=AS_OF)


def zero_value() -> Portfolio:
    buys = sips("FUND_A", n=6, amount=1000)
    sells = [{"date": date(2026, 10, 15), "amount": 8000, "kind": "redemption", "price": 100}]
    return manual_portfolio([("FUND_A", 0.0, buys + sells, "Direct")])


CASES = [
    ("good_diversified", good_diversified),
    ("bad_overlapper", bad_overlapper),
    ("brand_new_sip", brand_new_sip),
    ("heavy_redemptions", heavy_redemptions),
    ("single_index", single_index),
    ("only_index_funds", only_index_funds),
    ("single_fund", single_fund),
    ("concentrated", concentrated),
    ("high_fee", high_fee),
    ("volatile", volatile),
    ("unmapped_scheme", unmapped_scheme),
    ("zero_value", zero_value),
]
