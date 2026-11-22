# B-11 — The tests that let me sleep, and the gap I cannot close alone

There are 61 tests now. They fall into a few groups.

The XIRR group has golden values (a year from −1,000 to +1,100 must be exactly
10%), edge cases (all-negative, all-positive, one flow, no flows, same-day,
nine-day period) and a cross-check against an independent Newton solver on 100
random flow sets. The overlap group checks symmetry, the 0–1 bound with
properly normalised weights, and the awkward "same fund twice" case. The fee
group pins a weighted TER of 0.016, ₹3,200 annual cost and the 0%-return
projection. The ingestion group feeds a fake CAS containing a PAN, email, phone
and folio and asserts none of them survive. The end-to-end group goes from a
casparser-shaped dict all the way to a Result that round-trips through its JSON
Schema, then scans the serialised output for PII patterns.

The PII scanner is a last line of defence, not the primary control. The primary
control is that ingestion never copies those fields in the first place. I learned
to make the scanner careful: my first Aadhaar-like regex matched any twelve
consecutive digits, so it fired on a decimal like `0.123456789012` in a JSON
number. It now requires 4-4-4 digit groups and refuses matches adjacent to a
decimal point.

The local script is the one place a real CAS is touched. It calls `casparser.read_cas_pdf`
with the default backend, installs nothing extra, opens no output file, prints
only the final derived Result, and catches parser exceptions with a generic
message because those exceptions can echo document content. There is a `--manual`
flag so it can be demonstrated with synthetic data.

What I could not close: the v1.0 fixture has no benchmark TER row, so FEE is
unavailable against real contract data. That is a Track A data addition — one
row — not an engine problem, and I have left it as a visible `data_needs` entry
rather than filling it with a plausible-looking guess. Everything else in this
run is verified against either a golden value, an independent implementation or
the shared fixture.
