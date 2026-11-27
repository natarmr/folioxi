"""Regressions for the source-first audit fixes (no network, no real data)."""

from __future__ import annotations

import csv

from fundface.pipeline import io as pipeline_io
from fundface.pipeline.fetchers import _allowed_hosts, _is_allowed_href


def test_href_allowlist_rejects_off_host_and_non_http() -> None:
    allowed = _allowed_hosts("NIPPON", "https://amc.example.com/disclosures")
    assert "amc.example.com" in allowed
    assert _is_allowed_href("https://amc.example.com/files/portfolio.xlsx", allowed)
    assert _is_allowed_href("https://amc.example.com/files/portfolio.xlsx", allowed)

    assert not _is_allowed_href("https://169.254.169.254/latest/meta-data/cred.xls", allowed)
    assert not _is_allowed_href("https://attacker.test/portfolio.xlsx", allowed)
    assert not _is_allowed_href("javascript:alert(1)", allowed)
    assert not _is_allowed_href("ftp://amc.example.com/portfolio.xls", allowed)


def test_hdfc_allowlist_includes_its_file_cdn() -> None:
    allowed = _allowed_hosts("HDFC", "https://www.hdfcfund.com/statutory-disclosure")
    assert "files.hdfcfund.com" in allowed
    assert _is_allowed_href("https://files.hdfcfund.com/portfolio.xlsx", allowed)


def test_verified_raw_detects_tampered_cached_payload(tmp_path, monkeypatch) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    manifest = tmp_path / "MANIFEST.csv"
    monkeypatch.setattr(pipeline_io, "RAW", raw)
    monkeypatch.setattr(pipeline_io, "MANIFEST", manifest)

    cached = raw / "AMFI_AAUM.json"
    cached.write_bytes(b'{"clean": true}')

    # Operator-supplied files with no manifest row remain usable (manual workflow).
    assert pipeline_io.verified_raw("AMFI_AAUM.json") is True

    with manifest.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=pipeline_io.MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerow({
            "source": "AMFI Average AUM", "url": "https://amfi.test/aum",
            "fetched_at": "2026-11-27T00:00:00+05:30",
            "sha256": pipeline_io.sha256(b'{"clean": true}'),
            "size_bytes": len(b'{"clean": true}'),
            "local_path": "data/raw/AMFI_AAUM.json", "notes": "",
        })
    assert pipeline_io.verified_raw("AMFI_AAUM.json") is True

    cached.write_bytes(b'{"tampered": true}')
    assert pipeline_io.verified_raw("AMFI_AAUM.json") is False
