# A-09 — Scheduling, with the honest bit

I prepared a GitHub Actions workflow that runs on the 3rd, 8th and 13th of each
month. AMCs publish within roughly 10 days of month end, and the pipeline is
idempotent, so the extra dates are just a retry window: the first successful run
commits the month, the others are no-ops. There is also a manual dispatch with an
optional month input.

The workflow probes four AMC/AMFI hosts on every hosted run and writes the HTTP
status codes to `docs/runtime/reachability.txt`. That is how I intend to answer the
datacenter-blocking question: not by guessing, but by recording what the actual
runner sees on its first run.

Here is the honest part: **this repo has no GitHub remote**, so I cannot trigger a
hosted run and I have no verified result for GitHub's datacenter IPs. My local
requests succeeded — the HDFC disclosure page returned HTTP 200 and all 112 file
downloads succeeded — but a local residential-style IP is not a datacenter IP. I
have not tried to fake a GitHub IP, use a proxy or rotate addresses, and I would
not: if a site blocks datacenter traffic, the right fallback is a self-hosted runner
or a local cron job, documented in `PIPELINE_STATUS.md`.

The workflow commits curated data back to `track-a/pipeline-data` and uploads the month
as an artifact. It never pushes to main.
