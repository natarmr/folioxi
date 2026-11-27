# 27 Nov 2026 — Automatic reference refresh on GitHub Actions

Set up the path that keeps the static card current without putting a server in
the request path.

- `scripts/refresh_reference.py` curates a month idempotently, refuses to
  publish a `quality_report.json` with hard failures, exports the browser
  bundle and appends a status line to `docs/runtime/reachability.txt`.
- `scripts/export_web_reference.py` now writes `nav_asof`, `generated_at`, and a
  `rules_version` into both the bundle and `index.json`.
- `.github/workflows/refresh-reference.yml` runs daily at 03:23 UTC, caches
  `data/raw/`, probes runner reachability, builds the static export
  (`STATIC_EXPORT=1`) and force-pushes `web/out` to a `web-bundle` branch as a
  single commit, so the 7.8 MB bundle does not grow git history.
- `next.config.ts` gained a conditional static export; `app/layout.tsx` adds the
  same CSP as a `<meta>` fallback because Pages ignores response headers.
- The header now shows `DATA <month> · NAV <date>` and warns when the NAV date
  is more than 45 days old.

`docs/AUTO_REFRESH.md` contains the one-time GitHub setup the user must do:
remote, Actions write permission, Pages source branch, optional export API
variable, then a manual first run.

Checks: `uv run pytest` 132 passed / 1 skipped, `npm run build` normal and
static export both pass, `npm run check:privacy` passes.
