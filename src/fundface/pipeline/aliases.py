"""Scheme-name drift resolution. Fuzzy suggestions are never auto-accepted."""

from __future__ import annotations

import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from fundface.eda.joins import normalize_name
from fundface.pipeline.config import ROOT

SEED_PATH = ROOT / "data" / "aliases_committed.csv"
FUZZY_CUTOFF = 0.84
ALIAS_COLUMNS = ["variant_name", "scheme_id", "match_score", "method"]
UNMATCHED_COLUMNS = ["amc", "variant_name", "suggested_scheme_id", "score", "reason"]


EXTRA_STOP = {"and", "the", "for", "with", "via", "of"}


def compact(name: str) -> str:
    """Order-independent token key. Splits `nifty50` into `nifty 50` and drops
    conjunctions, so `Exports & Services` and `Exports and Services` match exactly.
    """
    s = str(name).lower()
    # Disclosure names often carry category text in parentheses spanning newlines;
    # DOTALL is required or only the first line is removed.
    s = re.sub(r"\(.*?\)", " ", s, flags=re.S)
    s = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", s)
    s = normalize_name(s)
    tokens = [t for t in re.findall(r"[a-z0-9]+", s) if t not in EXTRA_STOP]
    return "".join(sorted(set(tokens)))


def load_committed(path: Path = SEED_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["scheme_key", "amc_key", "scheme_id", "notes", "reviewed_by"])
    return pd.read_csv(path, dtype=str).fillna("")


def resolve_aliases(
    discovery: Iterable[dict[str, Any]],
    candidates: pd.DataFrame,
    *,
    cutoff: float = FUZZY_CUTOFF,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[tuple[str, str], str]]:
    """Map (amc_key, raw disclosure label) -> portfolio scheme_id."""
    by_amc: dict[str, list[tuple[str, str]]] = defaultdict(list)
    hints: dict[str, str] = {}
    for r in candidates.itertuples(index=False):
        key = compact(str(r.disclosure_hint))
        by_amc[str(r.amc)].append((key, str(r.scheme_id)))
        hints[str(r.scheme_id)] = str(r.disclosure_hint)

    committed = load_committed()
    manual_map = {
        (str(r.amc_key).upper(), str(r.scheme_key)): str(r.scheme_id)
        for r in committed.itertuples(index=False)
    }

    accepted: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    mapping: dict[tuple[str, str], str] = {}
    seen: set[str] = set()
    for item in discovery:
        amc = str(item.get("amc_key") or "").upper()
        raw = str(item.get("scheme_key") or "").strip()
        name = str(item.get("scheme_name") or raw).strip()
        if not raw:
            continue
        key = compact(name) or compact(raw)
        exact = {sid for k, sid in by_amc.get(amc, []) if k and k == key}
        manual_id = manual_map.get((amc, raw)) or manual_map.get((amc, name))
        if manual_id:
            sid, score, method = manual_id, 1.0, "manual"
        elif len(exact) == 1:
            sid, score, method = next(iter(exact)), 1.0, "variant"
        else:
            ranked = sorted(((SequenceMatcher(None, key, k).ratio(), sid)
                             for k, sid in by_amc.get(amc, []) if k), reverse=True)
            top = ranked[0][0] if ranked else 0.0
            suggestion = ranked[0][1] if ranked else ""
            reason = "fuzzy candidate needs human review" if top >= cutoff else "no plausible same-AMC candidate"
            unmatched.append({"amc": amc, "variant_name": raw,
                              "suggested_scheme_id": suggestion, "score": round(top, 4),
                              "reason": reason})
            mapping[(amc, raw)] = ""
            continue
        mapping[(amc, raw)] = sid
        if raw not in seen:
            accepted.append({"variant_name": raw, "scheme_id": sid,
                             "match_score": score, "method": method})
            seen.add(raw)

    aliases = pd.DataFrame(accepted, columns=ALIAS_COLUMNS).drop_duplicates("variant_name", keep="last")
    unmatched_df = pd.DataFrame(unmatched, columns=UNMATCHED_COLUMNS)
    if not unmatched_df.empty:
        unmatched_df = unmatched_df.drop_duplicates(["amc", "variant_name"], keep="last")
    return aliases, unmatched_df, mapping


def match_rate(aliases: pd.DataFrame, unmatched: pd.DataFrame) -> dict[str, Any]:
    total = len(aliases) + len(unmatched)
    return {
        "disclosure_schemes": total,
        "matched": len(aliases),
        "unmatched": len(unmatched),
        "match_rate_pct": round(100 * len(aliases) / total, 1) if total else 0.0,
    }
