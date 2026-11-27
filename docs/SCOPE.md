# Scope

Working project name: **fundface** (recorded 2026-11-22).

## v1 — in

- Upload a CAS PDF (CAMS or KFintech) and parse it **in memory in the browser**; no
  uploaded file or parsed holding is stored on our servers or persisted anywhere.
- **Equity funds only**: large-cap, mid-cap, small-cap, flexi-cap, multi-cap, ELSS and
  index funds. Roughly the top 100–150 funds by AUM.
- Six stats on a 0–99 card: DIV (diversification / inverse of holdings overlap), RET
  (XIRR vs a Nifty 50 index fund on the same cash flows), FEE (expense-ratio drag),
  CON (concentration — top stocks and sectors), DSC (SIP discipline), RSK (volatility of
  holdings).
- An archetype label derived from the six stats (e.g. "The Overlapper") and a shareable
  card image. Original art only.
- A **manual 2–3 fund entry mode** (no PDF) as a friction-free demo / viral on-ramp.
- Facts and math only. No buy/sell advice anywhere.

## v1 — out

- Debt and hybrid funds; demat stocks; percentiles or "accounts" features.
- SEO pages; browser extension.
- Any server-side storage of user data; any server that sees a CAS file.

## Success criteria (whole project, not just this run)

1. **Privacy:** verified that a CAS upload never leaves the browser and nothing is
   stored — demonstrated by network inspection and by architecture (no persistence).
2. **Correctness:** each stat reproduces from documented inputs and a fixed formula;
   overlap and XIRR are unit-testable against disclosed holdings and known cash flows.
3. **Coverage:** ≥90% of CAS equity schemes from the target AMCs map to a holdings
   sheet (or are explicitly flagged "unmapped"), measured during EDA and re-checked
   each monthly refresh.
4. **Viral loop:** a card can be generated and shared without an account; the manual
   entry mode produces a card in under a minute.
5. **Scale:** 1000+ real users, with card shares as the primary acquisition signal.
6. **Honesty:** every screen states that numbers are descriptive, not advice.

## This run's definition of done

Scaffold + docs + first commit; raw data for 5 AMCs, NAVAll and TER (or an explicit
list of what is missing and why); EDA on every fetched file; two joins with numbers;
smoke-test overlap; `docs/EDA_REPORT.md`; devlogs per phase; all committed. No product
code beyond EDA utilities.

## v2 — in (locked 2026-11-26)

See `docs/V2_PLAN.md` for the phases and gates.

- A **static website**: pick a CAS PDF, enter its password in the page, get a
  six-stat card and a report. Parsing and scoring happen **in the browser**;
  nothing is uploaded and nothing is stored.
- **No accounts, no auth, no login, no persistence** — no server-side or
  browser-side storage, no saved cards or history. A user-triggered card image
  / report download is an output, not app state.
- Same six stats, archetypes and honesty rules as v1; percentiles computed
  against a shipped static cohort distribution, never live user data.
- **Additive 1.x contract changes only**, proposed in
  `docs/V2_CONTRACT_PROPOSALS.md` and applied by the contract owner: wider AMC
  coverage ranked by real-CAS frequency, plus debt/hybrid and demat data in
  new datasets (the `holdings` equity-only rule is unchanged).
- Shareable card image and static methodology / SEO pages from public data.

## v2 — out

- Any server-side CAS handling, any POST of a PDF, a local installed companion,
  a repo checkout requirement, or a Python backend behind the site — in-browser
  parsing is a hard requirement, not a preference.
- Accounts, authentication, cloud storage, browser storage of any user data,
  telemetry.
- Buy/sell advice; fuzzy auto-accepted scheme matches; synthetic holdings for
  NAV-only products; proxy/IP evasion; the GPL/AGPL `mupdf` extra.
- Contract 2.0: no column removal/rename, unit or key change.

## v2 success criteria

1. **Privacy:** a browser network harness proves zero POSTs and zero requests
   carrying PDF bytes, a password or holding data; no storage APIs are used.
2. **Correctness:** one real CAMS and one CDSL/NSDL statement parse in the
   browser and every `Result` field matches the Python oracle.
3. **Coverage:** ≥90% of schemes in the target CAS set join to reference data,
   measured on real statements and rechecked each month.
4. **Shape:** card + report generated without an account, without a server and
   without anything leaving the device.
