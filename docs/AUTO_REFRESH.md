# Automatic reference refresh (GitHub Actions)

The static website cannot update itself. This job runs **offline on GitHub's
runners**, refreshes only **public reference data**, builds the site, and
publishes it to a branch that GitHub Pages can serve. It never sees a CAS PDF,
a password or a user holding.

## What runs

`.github/workflows/refresh-reference.yml`:

1. every day at **03:23 UTC (08:53 IST)**, or manually with `workflow_dispatch`;
2. checks out the repo, installs Python (`uv sync --frozen`) and Node 24
   (`npm ci` in `web/`);
3. probes AMC/AMFI reachability and records it in
   `docs/runtime/reachability.txt`;
4. restores `data/raw/` from the Actions cache so disclosures are not
   downloaded again every day;
5. runs `scripts/refresh_reference.py --month <previous month> --scheduled`:
   - `uv run python -m fundface.cli run --month <month>` (idempotent),
   - refuses to publish if `quality_report.json` has any hard failure,
   - exports `web/public/reference/latest.json` + `index.json` with
     `nav_asof`, `generated_at` and `rules_version`,
   - appends a status line to `docs/runtime/reachability.txt`;
6. uploads run artifacts (reference bundle, curated month, reachability log);
7. builds a pure static site with `STATIC_EXPORT=1 npm run build`;
8. force-pushes `web/out` to the **`web-bundle`** branch as a single commit —
   no git history growth from the 7.8 MB bundle.

`scripts/refresh_reference.py` is also the local equivalent:

```powershell
uv run python scripts/refresh_reference.py --month 2026-10
```

Add `--skip-pipeline` to re-export an already curated month.

## What you have to do (one time)

1. **Create a GitHub repository** (it can be private if you only use Actions
   and Pages on a paid plan; for free Pages the repository must be public).
2. **Add the remote and push** the branches you care about:

   ```powershell
   git remote add origin https://github.com/<you>/<repo>.git
   git push -u origin main
   git push origin track-a/pipeline-data   # if that branch exists locally
   ```

3. In the repository: **Settings → Actions → General → Workflow permissions**,
   select **Read and write permissions**. The job needs `contents: write` to
   create `web-bundle`.
4. In the repository: **Settings → Pages → Build and deployment**:
   - Source: **Deploy from a branch**
   - Branch: **`web-bundle`**, folder **`/ (root)`**
   - Save.
5. If you use the CARD PNG / REPORT PDF buttons on the deployed site, set a
   repository variable `NEXT_PUBLIC_EXPORT_API_BASE` pointing at your export
   service. Without it those two buttons POST to `http://127.0.0.1:8000` and
   will fail from a hosted page. The card itself needs no backend.
6. Open **Actions → refresh-reference → Run workflow** and watch the first run.
   Check the uploaded artifact for `index.json` (`nav_asof`, `generated_at`)
   and confirm `web-bundle` was created. Your Pages URL should show the card.

After that the job is automatic. The site header shows `DATA <month> · NAV
<date>` and appends `· N DAYS OLD` when the NAV date is more than 45 days old.

## Caveats

- GitHub may delay scheduled runs when the platform is busy. The cron is a
  request, not a guarantee.
- Hosted-runner reachability to the AMC/AMFI hosts is still unverified. The
  probe writes HTTP codes to `docs/runtime/reachability.txt`; check it after
  the first run. If hosts are blocked, the pipeline records exact manual steps
  in `data/curated/<month>/manual_steps.txt` and the workflow refuses to
  publish a month with hard failures.
- `data/raw/` is gitignored; the Actions cache is a convenience, not a source
  of truth. A cache miss simply re-downloads public disclosures politely.
- Only the previous month is curated by default. If the AMCs have not
  published it yet, the pipeline's bad-month fallback keeps the previous good
  month and the freshness badge will say so.
- The static export cannot send custom response headers, so the same CSP is
  also emitted as a `<meta>` tag in `app/layout.tsx`.
