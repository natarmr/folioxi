"""The benchmark fund now has an additive TER row in every curated month."""

from __future__ import annotations

import pytest

from fundface.contract import BENCHMARK, load_ter, validate_all
from fundface.engine.contract_adapter import ContractReference

MONTH = "2026-10"


def test_benchmark_ter_rows_exist_and_validate():
    assert validate_all(MONTH) == {}
    ter = load_ter(MONTH)
    bench = ter[ter["scheme_id"] == BENCHMARK["scheme_id"]]
    assert set(bench["plan"]) == {"direct", "regular"}
    direct = float(bench[bench["plan"] == "direct"].iloc[0]["total_ter_pct"])
    assert direct == pytest.approx(0.29)


def test_adapter_uses_benchmark_row_without_fallback():
    assert ContractReference(MONTH).benchmark_ter() == pytest.approx(0.0029)
