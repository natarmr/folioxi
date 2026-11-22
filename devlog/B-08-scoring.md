# B-08 — Writing the formulas down where anyone can argue with them

I wrote SCORING.md before I was happy with the numbers, on purpose. The point of
this card is that every number can be reproduced from a documented formula. If I
keep the formula in my head, the card is a magic trick, not a fact.

The six stats are all 0–99, higher is healthier, and the formulas are simple
clamped linear maps. DIV starts from 99 and loses half its range to mean pairwise
overlap and half to duplicated money share. RET starts at 50 and moves about five
points per percentage point of excess return. CON starts at 99 and loses points
to top-10 and top-sector shares (60/40). RSK treats 10% annualised volatility as
calm and 30% as wild. Overall is a weighted average with RET and RSK weighted a
little more heavily, and missing stats cause the remaining weights to be
renormalised — with a warning that says how many of six were used.

The judgment calls matter more than the formulas:

- One fund gets DIV 60, not 99. Overlap is undefined with one fund; neutral is
  honest.
- Fees get a much steeper slope than returns. Returns are noisy; fees are
  certain and compound. One extra percentage point of TER costs 30 points.
- Foreign exposure is reported but not penalised.
- Two holdings of the same scheme are merged before overlap.
- A zero-value portfolio gets blank stats and "No Open Holdings", not a gold
  rating from leftover realised return.

The archetype list is first-match-wins. I initially had "SIP Machine" near the
top, and it swallowed almost every synthetic portfolio — a fund with regular
SIPs but terrible concentration still got the cheerful label. I moved it near
the end, behind the negative signals, so the archetype names the most important
thing about the portfolio.

There is one priority I am still torn about and have flagged for review: The
All-Rounder is checked before Index Hugger, so a healthy all-index portfolio is
labelled All-Rounder. That is defensible — overall health wins — but it means
the label does not tell you it is an index-only portfolio. Reviewers should
decide which signal they want the archetype to carry.
