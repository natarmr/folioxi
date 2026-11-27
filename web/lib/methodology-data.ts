// Static explanatory content for /methodology. No user data, no network.

export interface StatExplainer {
  code: string;
  name: string;
  plain: string;
  input: string;
  formula: string;
  caveat: string;
}

export const stats: StatExplainer[] = [
  {
    code: "DIV",
    name: "Diversification",
    plain: "How much of your stock money is sitting in companies that several of your funds already own.",
    input: "Per fund: the weight of each stock in its disclosed portfolio. Per stock: your value-weighted exposure across all funds.",
    formula: "Pairwise overlap of two funds = Σ min(weight in A, weight in B). A stock is duplicated when 2+ funds hold it. Duplicated share = duplicated exposure ÷ total equity exposure. Score = clamp(99 × (1 − (0.5 × mean pairwise overlap + 0.5 × duplicated share))). A single fund scores 60 by design.",
    caveat: "Cash, debt and derivatives are excluded from disclosures, so the exposure denominator is the equity portion, not your whole portfolio.",
  },
  {
    code: "RET",
    name: "Return vs benchmark",
    plain: "Your money-weighted return compared with putting the same money, on the same dates, into a Nifty 50 index fund.",
    input: "Every dated purchase, SIP, switch and redemption, plus today's holding value as the final flow.",
    formula: "XIRR finds the annual rate that makes all dated cash flows net to zero. We replay your exact cash flows into the benchmark's daily NAV, then excess return = your XIRR − benchmark XIRR. Score = clamp(50 + 490 × excess return).",
    caveat: "A holdings-only statement (CDSL/NSDL) has no dated transactions, so RET is blank. +10 pp of excess is about 49 points; a noisy tape can hit the 99 clamp.",
  },
  {
    code: "FEE",
    name: "Annual fee drag",
    plain: "The weighted average yearly cost of the funds you actually hold, including all components of the expense ratio.",
    input: "Total TER of the held plan (Direct or Regular) for each scheme, weighted by the value of that holding.",
    formula: "weighted TER = Σ(value × TER) ÷ Σ(value). Score = clamp(99 − 4000 × max(weighted TER − 0.005, 0)). So 0.5% → 99, 3.0% → 1. The rupee cost is Σ(value × TER), and the 10/20-year figures assume 0% gross return and no further investment — they are arithmetic, not a forecast.",
    caveat: "The score uses absolute TER, not the difference from the benchmark. The benchmark comparison is shown separately as analytics.",
  },
  {
    code: "CON",
    name: "Concentration",
    plain: "How much of your stock money is concentrated in the ten biggest companies or in one industry.",
    input: "The same aggregate stock exposure used by DIV, plus each stock's published industry label.",
    formula: "top10 share = ten largest exposures ÷ total exposure. top sector share = largest industry bucket ÷ total. Score = clamp(99 × (1 − (0.6 × top10 share + 0.4 × top sector share))). The Herfindahl index (Σ share²) is reported underneath.",
    caveat: "Foreign holdings are included and flagged, and are also kept in their industry bucket, so international exposure is never hidden.",
  },
  {
    code: "DSC",
    name: "SIP discipline",
    plain: "How regularly you have been investing through an automatic recurring purchase.",
    input: "Transactions the statement identifies as a SIP, and the months between the first SIP and the valuation date.",
    formula: "continuity = distinct active months ÷ months in the span. regularity = clamp(1 − (standard deviation ÷ mean of gaps)/0.5, 0, 1). Score = clamp(99 × (0.6 × continuity + 0.4 × regularity)).",
    caveat: "No SIPs means DSC = 0, not a guess. A brand-new SIP scores low on continuity by design. Some CAS descriptions do not say 'SIP', which is a known data need.",
  },
  {
    code: "RSK",
    name: "Risk / volatility",
    plain: "How much today's basket of holdings would have bounced around over the last year.",
    input: "Today's units held constant, valued with each scheme's daily NAV over the trailing 365 days.",
    formula: "Align on common trading dates, compute daily portfolio returns, then annualised volatility = standard deviation × √252. Score = clamp(99 − 490 × max(0, volatility − 0.10)). 10% volatility scores 99; 30% scores 1.",
    caveat: "This is a constant-weights current basket, not the volatility of your real historical account. Past SIPs, switches and redemptions changed your units over time and that history is not in the reference data.",
  },
];

export const glossary: Array<[string, string]> = [
  ["AMFI", "The Association of Mutual Funds in India. Its scheme code and daily NAV files are the public reference data we use."],
  ["Archetype", "A label from the pattern of your six scores (for example The Overlapper). First matching rule wins; it is a description, not a recommendation."],
  ["As-of date", "The valuation date used for the card. Holdings are valued with the latest NAV on or before that date."],
  ["Benchmark", "A yardstick. We use an actual Nifty 50 index fund, not the bare index, and replay your cash flows into its NAV history. An index fund charges a fee and has small tracking error."],
  ["CAS", "Consolidated Account Statement — the statement your registrar emails you. CAMS/KFintech statements carry dated transactions; CDSL/NSDL statements carry holdings only."],
  ["CAMS / KFintech", "The two main mutual-fund registrars in India. Their statements list schemes, transactions and unit balances."],
  ["CDSL / NSDL", "The two depositories. Their CAS files show holdings in demat form, usually without a dated transaction tape."],
  ["Direct vs Regular", "Two plans of the same fund. Direct is bought without an intermediary and is usually cheaper; Regular includes distribution costs. We use the TER of the plan you actually hold."],
  ["Dividend / IDCW", "A payout from a fund. IDCW means income distribution cum capital withdrawal. Reinvested payouts buy more units; payouts send money to you."],
  ["Excess return", "Your XIRR minus the benchmark XIRR on identical cash flows, in percentage points."],
  ["Exposure", "The share of your total money that ends up in one company after looking through all your funds."],
  ["Folio", "An account identifier used by a registrar. We use it only while parsing and never show or store it."],
  ["Foreign holding", "A stock whose ISIN does not start with INE. We include it and flag it instead of dropping it."],
  ["Growth option", "A plan that reinvests gains instead of paying them out, so units grow rather than cash flowing to you."],
  ["HHI", "Herfindahl-Hirschman Index: the sum of squared exposure shares. Higher means more concentrated."],
  ["Holdings", "The equity-like stocks disclosed by a fund. We key them by ISIN, never by name, because the same company is spelled many ways."],
  ["ISIN", "International Securities Identification Number — a 12-character security identifier. The stable key for both schemes and stocks."],
  ["Index fund", "A fund that tracks an index. We report whether your holdings are index-only, index-majority or mixed because it changes what the scores mean."],
  ["NAV", "Net Asset Value: the price of one unit of a fund, published daily. Closing units × latest NAV = holding value."],
  ["Overlap", "Two funds owning the same stock. Measured as the sum of the smaller of the two weights for each shared stock."],
  ["PII", "Personally identifiable information: name, PAN, email, phone, address, folio. Our output is scanned for these patterns and refused if any appear."],
  ["Portfolio value", "Sum over mapped schemes of closing units × latest NAV."],
  ["Residual", "The part of a fund that is not equity (cash, debt, derivatives, net current assets). We keep it as a single remainder, never as a made-up stock row."],
  ["SIP", "Systematic Investment Plan — an automatic recurring purchase, such as ₹1,000 on the 15th of each month."],
  ["TER", "Total Expense Ratio: the yearly percentage of assets paid for management and running costs. Since 2026 it includes base fee, brokerage, transaction cost and statutory levies. We always use the total, never the base fee alone."],
  ["Tier", "The rating band for the overall score: bronze 0–39, silver 40–59, gold 60–79, icon 80–99."],
  ["Tracking error", "The small difference between an index fund's return and the index it tracks, caused by fees, sampling and timing."],
  ["Unmapped scheme", "A CAS scheme we could not join to reference data by ISIN or name. It is reported, never silently dropped, and contributes nothing to the stats."],
  ["Volatility", "How much a value moves around. We use the annualised standard deviation of daily returns of today's basket."],
  ["Weight", "The fraction of a fund invested in one stock. Disclosures publish it as a percent; we convert to a fraction before calculating."],
  ["XIRR", "Money-weighted annualised return. It finds the single annual rate that makes your dated cash flows (and today's value) net to zero, so it accounts for when you added or removed money."],
];
