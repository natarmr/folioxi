# B-06 — Concentration, industries and the foreign question

Concentration asks a plain question: how much of your money is riding on a few
companies or one sector? I reuse the value-weighted stock exposure from the
overlap work, so CON and DIV are guaranteed to be looking at the same basket.

Two measures drive the stat: the share in the ten largest stocks, and the share
in the largest `industry` bucket from the disclosures. I report the full sector
breakdown, a Herfindahl index (sum of squared shares — higher means more lumpy),
and the foreign share separately.

The foreign decision needed care. The project says foreign holdings are included,
so I include them in the stock basket and in their industry bucket. I *also*
report `foreign_share` explicitly, because hiding international exposure inside
an industry label would be exactly the kind of quiet omission this card should
not make. In the real PPFCF fixture, foreign exposure is about 11.3% of the
stock basket. It is reported, not penalised: owning foreign companies is not
itself unhealthy.

A small data-cleaning surprise: the parquet fixture contains a literal industry
string `"nan"` for a handful of rows. My first version passed it straight
through and the sector breakdown had a bucket called `nan`, which looks like a
bug to any reader. The adapter now treats `"nan"`, `"none"` and empty strings as
missing and buckets them as `Unclassified`. That is mapping, not guessing.

A single-fund portfolio in my pressure set has a top-10 share of about 52% and a
largest sector of 21.5%, which gives CON 59 — a plausible middling score. The
deliberately concentrated fund has a top-10 share near 100% and scores CON 29.
The formulas behave the way the names suggest, which is all I ask of them.
