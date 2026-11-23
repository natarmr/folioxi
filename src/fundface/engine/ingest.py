"""CAS / manual entry -> internal Portfolio model.

This module only *reduces* already-parsed casparser output. It never opens a PDF,
never touches the filesystem, and never keeps investor/folio/advisor fields. The
CAS parser is called by the local script (with casparser's DEFAULT backend); here
we accept either its dict form or a pydantic-like object with ``model_dump()``.

Rule from CONTRACT.md: stock identity is ISIN, and a CAS scheme maps to a
canonical ``scheme_id`` via ``plan_isins`` -- ISIN first, then name aliases.
Unmapped schemes are returned explicitly, never dropped silently.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

from .models import (
    ManualEntry,
    PlanIsinEntry,
    Portfolio,
    SchemeHolding,
    Transaction,
    TxnKind,
    UnmappedScheme,
)
from .reference import ReferenceData


def _as_dict(obj: Any) -> dict[str, Any]:
    if isinstance(obj, Mapping):
        return dict(obj)
    for attr in ("model_dump", "dict"):
        fn = getattr(obj, attr, None)
        if callable(fn):
            return dict(fn())
    raise TypeError(f"Unsupported CAS object of type {type(obj).__name__}")


def _parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%d-%b-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d %b %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognised transaction date: {text!r}")


def _norm(text: str | None) -> str:
    """Normalise a fund name for alias matching (punctuation/case/space only)."""
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


_TXN_RULES: tuple[tuple[str, TxnKind], ...] = (
    ("dividend", TxnKind.DIVIDEND_PAYOUT),  # refined below by reinvest check
    ("sip", TxnKind.SIP),
    ("systematic", TxnKind.SIP),
    ("switch in", TxnKind.SWITCH_IN),
    ("switch-out", TxnKind.SWITCH_OUT),
    ("switch out", TxnKind.SWITCH_OUT),
    ("redemption", TxnKind.REDEMPTION),
    ("repurchase", TxnKind.REDEMPTION),
    ("purchase", TxnKind.PURCHASE),
)


_NON_INVESTMENT_TOKENS = (
    "tax", "tds", "stt", "stamp", "segregation", "reversal", "misc", "unknown",
)


def _is_investment_txn(raw: Any) -> bool:
    """casparser emits tax/segregation/reversal rows; they are not cash flows we model."""
    text = str(raw or "").lower().replace("_", " ").replace("-", " ")
    return not any(token in text for token in _NON_INVESTMENT_TOKENS)


def _txn_kind(raw: Any) -> TxnKind:
    # casparser's enum values look like "PURCHASE_SIP" / "SWITCH_OUT_MERGER".
    text = str(raw or "").lower().replace("_", " ").replace("-", " ").strip()
    if "dividend" in text:
        if "reinvest" in text or "re-invest" in text or "re investment" in text:
            return TxnKind.DIVIDEND_REINVEST
        return TxnKind.DIVIDEND_PAYOUT
    if "bonus" in text:
        return TxnKind.DIVIDEND_REINVEST
    for needle, kind in _TXN_RULES:
        if needle in text:
            return kind
    return TxnKind.PURCHASE  # safe default; callers can override via manual entries


def _txn_label(raw: Any) -> str:
    d = raw if isinstance(raw, Mapping) else _as_dict(raw)
    return str(d.get("type") or d.get("description") or d.get("narration") or "")


def _to_transaction(raw: Any) -> Transaction:
    d = _as_dict(raw)
    date_value = d.get("date") or d.get("transaction_date") or d.get("txn_date")
    kind = _txn_kind(d.get("type") or d.get("description") or d.get("narration"))
    units = float(d.get("units") or d.get("unit") or 0.0)
    price = d.get("price") or d.get("nav")
    price = float(price) if price not in (None, "") else None
    amount = d.get("amount")
    if amount in (None, ""):
        amount = units * (price or 0.0)
    balance = d.get("unit_balance") or d.get("balance") or d.get("closing_balance")
    return Transaction(
        date=_parse_date(date_value),
        kind=kind,
        units=abs(units),
        amount=abs(float(amount)),
        price=price,
        unit_balance=float(balance) if balance not in (None, "") else None,
    )


def _iter_schemes(cas_data: Any):
    root = _as_dict(cas_data)
    data = _as_dict(root.get("data", root))
    folios = data.get("folios") or data.get("folio") or []
    if isinstance(folios, Mapping):
        folios = [folios]
    for folio in folios:
        fdict = _as_dict(folio)
        # Deliberately ignore fdict["folio"], advisor and any investor block.
        schemes = fdict.get("schemes") or []
        if isinstance(schemes, Mapping):
            schemes = [schemes]
        for scheme in schemes:
            yield _as_dict(scheme)


def _merge_duplicates(schemes: list[SchemeHolding]) -> list[SchemeHolding]:
    """Collapse repeated holdings of the same scheme (e.g. two CAS folios).

    Economically this is one fund, so merging keeps value-weighted exposure and
    overlap honest. Two *different* scheme_ids with identical holdings still show
    as full overlap -- that is a real duplication the DIV stat should catch.
    """
    merged: dict[str, SchemeHolding] = {}
    for s in schemes:
        key = s.scheme_id or s.scheme_name
        if key in merged:
            cur = merged[key]
            merged[key] = cur.model_copy(
                update={
                    "transactions": cur.transactions + s.transactions,
                    "closing_units": cur.closing_units + s.closing_units,
                    "value": cur.value + s.value,
                }
            )
        else:
            merged[key] = s
    return list(merged.values())


class _SchemeMapper:
    """Index the contract's plan_isins for ISIN-first, alias-second lookup."""

    def __init__(self, entries: Sequence[PlanIsinEntry]):
        self.entries = list(entries)
        self._by_isin: dict[str, PlanIsinEntry] = {}
        self._by_amfi: dict[str, PlanIsinEntry] = {}
        self._by_alias: dict[str, PlanIsinEntry] = {}
        for entry in self.entries:
            for isin in entry.isins:
                self._by_isin.setdefault(isin.strip().upper(), entry)
            for code in entry.amfi_codes:
                self._by_amfi.setdefault(str(code).strip(), entry)
            for alias in entry.aliases:
                self._by_alias.setdefault(_norm(alias), entry)

    def match(
        self, isin: str | None, name: str | None, amfi: str | None = None
    ) -> PlanIsinEntry | None:
        if amfi:
            hit = self._by_amfi.get(str(amfi).strip())
            if hit is not None:
                return hit
        if isin:
            hit = self._by_isin.get(isin.strip().upper())
            if hit is not None:
                return hit
        key = _norm(name)
        if key and key in self._by_alias:
            return self._by_alias[key]
        return None


def _closing_units(raw: Mapping[str, Any], txns: Sequence[Transaction]) -> float:
    for key in ("closing_balance", "close", "closing_units", "unit_balance"):
        value = raw.get(key)
        if value not in (None, ""):
            return abs(float(value))
    balances = [t.unit_balance for t in txns if t.unit_balance is not None]
    if balances:
        return abs(balances[-1])
    signed = 0.0
    for t in txns:
        signed += -t.units if t.kind not in {TxnKind.REDEMPTION, TxnKind.SWITCH_OUT, TxnKind.DIVIDEND_PAYOUT} else t.units
    return abs(signed)


def _build_scheme(
    *,
    raw_name: str,
    raw_isin: str | None,
    plan: str | None,
    option: str | None,
    transactions: Sequence[Transaction],
    closing_units: float,
    mapper: _SchemeMapper,
    nav_by_id: Mapping[str, float],
    warnings: list[str],
) -> tuple[SchemeHolding | None, UnmappedScheme | None]:
    entry = mapper.match(raw_isin, raw_name)
    if entry is None:
        return None, UnmappedScheme(
            scheme_name=raw_name,
            isin=raw_isin,
            plan=plan,
            reason="No matching ISIN or alias in plan_isins.",
        )
    nav = nav_by_id.get(entry.scheme_id)
    if nav is None:
        warnings.append(f"No latest NAV for mapped scheme {entry.scheme_id}; value set to zero.")
    scheme = SchemeHolding(
        scheme_id=entry.scheme_id,
        scheme_name=raw_name,
        isin=raw_isin or (entry.isins[0] if entry.isins else None),
        plan=plan or entry.plan,
        option=option or entry.option,
        is_index=entry.is_index,
        transactions=list(transactions),
        closing_units=closing_units,
        nav=nav,
        value=closing_units * (nav or 0.0),
    )
    return scheme, None


def portfolio_from_cas(
    cas_data: Any,
    reference: ReferenceData,
    valuation_date: date | None = None,
) -> Portfolio:
    """Reduce casparser output to a Portfolio using the shared contract layer."""
    mapper = _SchemeMapper(reference.plan_isins())
    raw_schemes = list(_iter_schemes(cas_data))

    # First pass: map everything so we can ask the contract for NAV once.
    prepared: list[tuple[Mapping[str, Any], list[Transaction], float, PlanIsinEntry | None]] = []
    for raw in raw_schemes:
        name = str(raw.get("scheme") or raw.get("scheme_name") or raw.get("name") or "Unknown scheme")
        isin = raw.get("isin") or raw.get("scheme_isin")
        plan = raw.get("plan") or raw.get("plan_type")
        option = raw.get("option")
        txns = [_to_transaction(t) for t in (raw.get("transactions") or []) if _is_investment_txn(_txn_label(t))]
        txns.sort(key=lambda t: t.date)
        units = _closing_units(raw, txns)
        prepared.append((raw, txns, units, mapper.match(isin, name)))

    mapped_ids = [e.scheme_id for _, _, _, e in prepared if e is not None]
    nav_by_id = reference.latest_nav(mapped_ids)
    if valuation_date is None:
        dates = [t.date for _, txns, _, _ in prepared for t in txns]
        valuation_date = max(dates) if dates else date.today()

    warnings: list[str] = []
    schemes: list[SchemeHolding] = []
    unmapped: list[UnmappedScheme] = []
    for raw, txns, units, entry in prepared:
        name = str(raw.get("scheme") or raw.get("scheme_name") or raw.get("name") or "Unknown scheme")
        isin = raw.get("isin") or raw.get("scheme_isin")
        plan = raw.get("plan") or raw.get("plan_type")
        if entry is None:
            unmapped.append(
                UnmappedScheme(
                    scheme_name=name,
                    isin=isin,
                    plan=plan,
                    reason="No matching ISIN or alias in plan_isins.",
                )
            )
            continue
        scheme, missed = _build_scheme(
            raw_name=name,
            raw_isin=isin,
            plan=plan,
            option=raw.get("option"),
            transactions=txns,
            closing_units=units,
            mapper=mapper,
            nav_by_id=nav_by_id,
            warnings=warnings,
        )
        if scheme is not None:
            schemes.append(scheme)
        if missed is not None:
            unmapped.append(missed)

    return Portfolio(
        schemes=_merge_duplicates(schemes),
        unmapped_schemes=unmapped,
        valuation_date=valuation_date,
        source="cas",
        warnings=warnings,
    )


def portfolio_from_cdsl_cas(
    cas_data: Any,
    reference: ReferenceData,
    valuation_date: date | None = None,
) -> Portfolio:
    """Reduce a CDSL/NSDL holdings CAS to the same internal Portfolio model.

    This is an *additive* extension for holdings-only statements. Unlike CAMS,
    a CDSL CAS has no dated transaction tape, so RET and DSC cannot be computed;
    the engine reports them as unavailable with the smallest data addition named.
    Demat equity and bond rows are out of v1 scope and are counted in warnings,
    never silently mixed into mutual-fund holdings.
    """
    root = _as_dict(cas_data)
    data = _as_dict(root.get("data", root))
    accounts = data.get("accounts") or []
    if isinstance(accounts, Mapping):
        accounts = [accounts]

    funds: list[dict[str, Any]] = []
    ignored_equities = 0
    ignored_bonds = 0
    for account in accounts:
        acc = _as_dict(account)
        ignored_equities += len(acc.get("equities") or [])
        ignored_bonds += len(acc.get("bonds") or [])
        for raw in acc.get("mutual_funds") or []:
            funds.append(_as_dict(raw))

    mapper = _SchemeMapper(reference.plan_isins())
    prepared: list[tuple[dict[str, Any], float, float | None, PlanIsinEntry | None]] = []
    for raw in funds:
        isin = raw.get("isin")
        amfi = raw.get("amfi")
        name = str(raw.get("name") or "Unknown scheme")
        entry = mapper.match(str(isin) if isin else None, name,
                             str(amfi) if amfi else None)
        try:
            units = abs(float(raw.get("balance") or 0.0))
        except (TypeError, ValueError):
            units = 0.0
        try:
            cas_nav = float(raw.get("nav")) if raw.get("nav") not in (None, "") else None
        except (TypeError, ValueError):
            cas_nav = None
        prepared.append((raw, units, cas_nav, entry))

    mapped_ids = [e.scheme_id for _, _, _, e in prepared if e is not None]
    nav_by_id = reference.latest_nav(mapped_ids)
    if valuation_date is None:
        valuation_date = date.today()

    warnings: list[str] = []
    if ignored_equities:
        warnings.append(
            f"{ignored_equities} demat equity position(s) ignored: out of v1 scope."
        )
    if ignored_bonds:
        warnings.append(f"{ignored_bonds} bond position(s) ignored: out of v1 scope.")
    if funds:
        warnings.append(
            "CDSL/NSDL holdings CAS has no transaction tape: RET and DSC are "
            "unavailable. Smallest data addition: a CAMS/KFintech CAS with "
            "dated transactions."
        )

    schemes: list[SchemeHolding] = []
    unmapped: list[UnmappedScheme] = []
    for raw, units, cas_nav, entry in prepared:
        name = str(raw.get("name") or "Unknown scheme")
        isin = raw.get("isin")
        amfi = raw.get("amfi")
        if entry is None:
            unmapped.append(UnmappedScheme(
                scheme_name=name,
                isin=str(isin) if isin else None,
                plan=None,
                reason="No matching AMFI code, ISIN or alias in plan_isins.",
            ))
            continue
        nav = nav_by_id.get(entry.scheme_id) or cas_nav
        if nav is None:
            warnings.append(f"No NAV for mapped scheme {entry.scheme_id}; value set to zero.")
        schemes.append(SchemeHolding(
            scheme_id=entry.scheme_id,
            scheme_name=name,
            isin=str(isin) if isin else (entry.isins[0] if entry.isins else None),
            plan=entry.plan,
            option=entry.option,
            is_index=entry.is_index,
            transactions=[],
            closing_units=units,
            nav=nav,
            value=units * (nav or 0.0),
        ))

    return Portfolio(
        schemes=_merge_duplicates(schemes),
        unmapped_schemes=unmapped,
        valuation_date=valuation_date,
        source="cdsl",
        warnings=warnings,
    )


def portfolio_from_manual(
    entries: Sequence[ManualEntry],
    reference: ReferenceData,
    valuation_date: date | None = None,
) -> Portfolio:
    """Build the same model from a 2-3 fund manual entry (no PDF)."""
    entries = list(entries)
    mapper = _SchemeMapper(reference.plan_isins())
    prelim = [(e, mapper.match(e.isin, e.scheme_name)) for e in entries]
    nav_by_id = reference.latest_nav([m.scheme_id for _, m in prelim if m is not None])
    if valuation_date is None:
        valuation_date = date.today()

    warnings: list[str] = []
    schemes: list[SchemeHolding] = []
    unmapped: list[UnmappedScheme] = []
    for entry, match in prelim:
        nav = entry.nav if entry.nav is not None else (
            nav_by_id.get(match.scheme_id) if match is not None else None
        )
        if nav is None:
            warnings.append(f"No NAV available for {entry.scheme_name}; value set to zero.")
        txns: list[Transaction] = []
        for p in entry.purchases:
            amount = abs(float(p.get("amount", 0.0)))
            units = float(p.get("units", 0.0))
            price = p.get("price")
            if price not in (None, ""):
                units = amount / float(price)
            txns.append(
                Transaction(
                    date=_parse_date(p["date"]),
                    kind=_txn_kind(p.get("kind", "purchase")),
                    units=units,
                    amount=amount,
                    price=float(price) if price not in (None, "") else None,
                )
            )
        txns.sort(key=lambda t: t.date)
        if match is None:
            unmapped.append(
                UnmappedScheme(
                    scheme_name=entry.scheme_name,
                    isin=entry.isin,
                    plan=entry.plan,
                    reason="No matching ISIN or alias in plan_isins.",
                )
            )
            continue
        value = entry.units * (nav or 0.0)
        schemes.append(
            SchemeHolding(
                scheme_id=match.scheme_id,
                scheme_name=entry.scheme_name,
                isin=entry.isin or (match.isins[0] if match.isins else None),
                plan=entry.plan or match.plan,
                option=entry.option or match.option,
                is_index=match.is_index,
                transactions=txns,
                closing_units=entry.units,
                nav=nav,
                value=value,
            )
        )
    return Portfolio(
        schemes=_merge_duplicates(schemes),
        unmapped_schemes=unmapped,
        valuation_date=valuation_date,
        source="manual",
        warnings=warnings,
    )
