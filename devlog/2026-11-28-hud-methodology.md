# 28 Nov 2026 — HUD methodology, paginated

Feedback on the first glossary page: the "HOW IT WORKS" button was hard to see,
the blocks looked wrong, and the single long page needed too much scrolling.

Changes:
- the header button and the password eye button are now gold-filled with a
  solid black outline and visible dark text;
- the methodology page is a client-side five-page HUD: STATS 01, STATS 02,
  RATING, TERMS A–M and TERMS N–Z, with clickable tabs and PREV/NEXT controls;
- panels use a cyan/blue Solo-Levelling HUD treatment: angular clipped corners,
  thin glowing borders, mono labels and a grid background.

A real-browser check caught a CSS collision: an existing `hud-row` rule from
the detail sheet was forcing a five-column grid on the explanation rows, so
text rendered in a narrow sliver and panels were 1670 px tall. I renamed the
methodology row classes to `hud-explain*`, and panels are now ~528 px with full-
width text; page height dropped from 2304 px to 1141 px.

`npm run build` and `npm run check:privacy` remain green.
