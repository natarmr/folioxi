# B-10 — One function, one schema, and an API I kept optional

The public surface is one typed call: `analyze(portfolio) -> Result`. Everything
it needs comes in as an argument; everything it computes comes back out. There
is no module-level mutable state holding user data, no cache and no file write.

`Result` is a Pydantic model, which gives me two things for free: a typed
contract for callers, and a JSON Schema generated from `Result.model_json_schema()`.
I committed that schema as `docs/result.schema.json`. If a field changes, the
schema should change with it; the generated file is the check.

I also added a thin FastAPI app behind `create_app()`, but kept FastAPI an
*optional* extra. Two reasons. First, this run has no frontend, so a server is
not needed to prove the engine works. Second, the privacy premise says a CAS
file must never reach a server — so the endpoint accepts only an already-reduced
`Portfolio` payload, never a PDF. It scans the incoming JSON for PII-like
patterns, computes, scans the outgoing JSON again, and releases everything when
the handler returns. There is no auth and no database because there is nothing
to authenticate and nothing to store.

The seam to Track A stayed small. `get_reference()` lazily imports my adapter,
which calls `fundface.contract.load_fund_master/plan_isins/holdings/nav_history/ter/aliases`.
No engine module reads a parquet file or knows a path. When the contract's
column names or units change, the blast radius is one file — and because the
contract is frozen, that should only happen with a version bump.

One thing I would do differently: the adapter is a little too eager, loading all
six datasets when only two might be needed for a given portfolio. It is fine for
the committed fixtures (1,341 holding rows, 1,219 NAV rows) but I would make it
lazy if the reference bundle grew by an order of magnitude.
