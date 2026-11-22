# B-07 — DSC and RSK, and being honest about missing data

Two of the six stats are about behaviour and risk rather than holdings.

**DSC (SIP discipline)** is deliberately narrow: regularity and continuity of
recurring purchases, and nothing else. Continuity is the fraction of calendar
months, from the first SIP to today, that contain at least one SIP. Regularity
is built from the gaps between consecutive SIP dates: the coefficient of
variation (standard deviation ÷ mean) divided by 0.5, subtracted from 1. A
perfect monthly SIP has tiny variation and scores near 1; an erratic one scores
0. I combine them 60/40.

Two things I refused to do. First, I do not count every purchase as an SIP just
to make the number look better — CAS descriptions do not always say "SIP", and
guessing would inflate the stat. If there are no tagged SIPs, DSC is 0 and I say
the smallest data addition is an explicit `is_sip` flag on parsed transactions.
Second, with only one or two SIPs I cannot assess regularity, so it is 0 and the
Result says so. A brand-new SIP therefore scores 59, not a flattering 90. That
is intentional: "new" is not the same as "disciplined".

**RSK (volatility)** was harder, because the account-level unit history simply
is not in the reference data. I cannot reconstruct what your portfolio was worth
on every past day, because past SIPs, switches and redemptions changed the units.
What I *can* do is hold today's units constant and value them with each scheme's
daily NAV over the trailing 365 days, then annualise the standard deviation of
daily returns by √252. I say loudly that this is a "current basket at constant
weights" volatility, not your historical risk. The smallest data addition that
would fix it properly is a dated unit-balance history per scheme.

With the real fixture, PPFCF has 61 usable daily observations in the window and
an annualised volatility of about 8.2%, which scores RSK 99. The synthetic
"volatile" fund has 38% configured volatility and scores RSK 1. When a scheme
has no NAV history we exclude it, report the covered share of invested value,
and set RSK to `null` if nothing is usable. No proxy, no invented number.
