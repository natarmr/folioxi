# B-01 — Turning a CAS into something I can compute with

When Track A was still building the data pipeline, I had no contract to read.
That was a useful constraint: it forced me to define the *smallest* interface my
engine needs and inject it, rather than reaching for a file path. I wrote a
`ReferenceData` protocol with eight methods (`plan_isins`, `holdings`,
`latest_nav`, `nav_history`, `total_ter`, and the benchmark equivalents) and made
`analyze(portfolio, reference=None)` accept any provider. When Track A's
`src/fundface/contract/` package landed with its `load_*` functions, the only
thing I had to change was one line in `get_reference()`.

The ingestion itself is deliberately boring. casparser gives me a nested pile of
folios and schemes; I walk it and keep four things: the public fund name, its
ISIN, the plan/option, and a dated transaction tape. Everything else — investor
name, PAN, email, phone, address, folio number, advisor code — is dropped at the
boundary. I wrote a test that puts all of those into a fake CAS and then asserts
none of them appear anywhere in the resulting model. That test is the privacy
story in one function.

Mapping a CAS scheme to a canonical `scheme_id` follows the contract: ISIN
first, then normalised name alias. In Track A's fixture there are 215 plan/isin
rows collapsed under 16 portfolios — exactly the case the contract warns about,
because Direct/Regular and Growth/IDCW share one portfolio. My first draft
matched only the growth ISIN, which would have silently failed for a CAS holding
the reinvestment plan. I changed it to index every ISIN in the row group.

One judgment call I want reviewed: two holdings of the *same* scheme (say, two
CAS folios) are merged into one `SchemeHolding` by summing units and value. I
initially left them separate, and the diversification stat fell off a cliff —
every stock became "held by two funds", which is nonsense for a single fund held
twice. Merging fixes that. Two genuinely different schemes with identical
holdings still register as full overlap, which is the signal we actually want.

Unmapped schemes are never dropped. They come back in `unmapped_schemes` with a
plain reason ("No matching ISIN or alias in plan_isins."), and the warnings say
how many were excluded from overlap. In my synthetic unmapped-portfolio case,
one unknown fund produced one reported entry and blank stats for anything that
needed holdings data.
