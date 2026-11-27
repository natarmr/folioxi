# Card / report export endpoints (backend contract)

The engine API exposes two stateless export routes. They are registered by
`fundface.engine.api.create_app()` from `fundface.engine.export_api`.

| Method | Path | Accepts | Returns |
| --- | --- | --- | --- |
| `POST` | `/export/card` | PII-scanned `Result` JSON | `image/png`, 540×820 rating card |
| `POST` | `/export/report` | PII-scanned `Result` JSON | `application/pdf`, multi-page A4 breakdown |

Both responses are attachments with a sanitised `as_of` in the filename, e.g.
`foliox-card-2026-11-22.png` and `foliox-report-2026-11-22.pdf`.

## Request body

The full engine `Result` JSON (the response of `POST /analyze`, or a saved
`*_result.json` from `scripts/analyze_cas_reports.py`). No CAS PDF, password,
folio or investor field is accepted. Use `Content-Type: application/json`.

```powershell
$result = Get-Content 'cas_inbox/reports/example_result.json' -Raw
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/export/card' `
  -ContentType 'application/json' -Body $result -OutFile 'card.png'
```

```powershell
curl.exe -X POST http://127.0.0.1:8000/export/report `
  -H "Content-Type: application/json" --data-binary @result.json -o report.pdf
```

## Behaviour

- The payload and the serialised `Result` are both scanned with `find_pii()`;
  a hit returns `400`, an invalid `Result` returns `422`.
- Nothing is cached, logged, written to disk or persisted. Each call renders
  bytes in memory and returns them.
- Pillow and reportlab are optional. Without the `api` extra the routes are
  still registered but return `503` with an actionable message.
- The PNG is a server-side rendering of `web/components/PlayerCard.tsx`'s
  six-stat geometry; it is an approximation of the browser card, not a pixel
  copy. The PDF mirrors `web/components/DetailSheet.tsx`: big stats, funds,
  top holdings, sector spread, notes/data needs/unmapped schemes, and the RSK
  caveat.

## Running the API

```powershell
uv sync --extra api
uv run --extra api uvicorn fundface.engine.api:create_app --factory --port 8000
```

Tests: `uv run --extra api python -m pytest -q tests/test_export_api.py`.

## Scope note

These routes are an output path only. They do not receive CAS files and do not
store anything, consistent with the no-persistence decision in
`docs/DECISIONS.md`. The v2 website plan still targets in-browser generation;
if that path is chosen instead, these endpoints can be left unused without
affecting the browser app.
