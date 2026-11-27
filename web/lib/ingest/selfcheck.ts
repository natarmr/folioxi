// Dependency-free self-check for the ingest port. Not imported by index.ts;
// call `runIngestSelfCheck()` from a dev console or a temporary script.
// No test framework, no DOM, no Node APIs.

import type { ISODate } from "../engine/dates";
import type { PlanIsinEntry } from "../engine/models";
import type { ReferenceData } from "../engine/reference";

import {
  closingUnits,
  isInvestmentTxn,
  normalizeName,
  parseDate,
  SchemeMapper,
  toTransaction,
  txnKind,
} from "./core";
import { casDataToPortfolio } from "./cas";
import { portfolioFromCdslCas } from "./cdsl";
import { portfolioFromManual } from "./manual";

export interface SelfCheckResult {
  passed: number;
  failures: string[];
}

interface CheckState {
  passed: number;
  failures: string[];
}

function check(state: CheckState, condition: boolean, label: string): void {
  if (condition) state.passed += 1;
  else state.failures.push(label);
}

function equal<T>(state: CheckState, actual: T, expected: T, label: string): void {
  check(state, actual === expected, `${label}: expected ${String(expected)}, got ${String(actual)}`);
}

const PLAN_ISINS: PlanIsinEntry[] = [
  {
    scheme_id: "S1",
    isins: ["INE001", "INE002"],
    amfi_codes: ["123"],
    aliases: ["hdfc top 100"],
    plan: "Direct",
    option: "Growth",
    is_index: false,
    benchmark_scheme_id: null,
  },
  {
    scheme_id: "S2",
    isins: ["INE003"],
    amfi_codes: ["999"],
    aliases: ["hdfc top 100"], // duplicate alias: first entry must win
    plan: "Regular",
    option: "IDCW",
    is_index: true,
    benchmark_scheme_id: null,
  },
];

function fakeReference(nav: Record<string, number> = { S1: 10 }): ReferenceData {
  return {
    plan_isins: () => PLAN_ISINS,
    latest_nav: () => nav,
  } as unknown as ReferenceData;
}

function checkDates(state: CheckState): void {
  const cases: Array<[unknown, ISODate]> = [
    ["15-Jan-2024", "2024-01-15"],
    ["15/01/2024", "2024-01-15"],
    ["2024-01-15", "2024-01-15"],
    ["15-01-2024", "2024-01-15"],
    ["15 Jan 2024", "2024-01-15"],
    ["2024-1-5", "2024-01-05"],
  ];
  for (const [input, expected] of cases) {
    equal(state, parseDate(input), expected, `parseDate(${String(input)})`);
  }
  let threw = false;
  try {
    parseDate("31-02-2024");
  } catch (err) {
    threw = true;
    equal(state, String(err), "Error: Unrecognised transaction date: '31-02-2024'", "date error wording");
  }
  check(state, threw, "invalid calendar date throws");
}

function checkRules(state: CheckState): void {
  equal(state, txnKind("PURCHASE_SIP"), "sip", "txnKind SIP");
  equal(state, txnKind("SWITCH_OUT_MERGER"), "switch_out", "txnKind switch out");
  equal(state, txnKind("DIVIDEND_REINVEST"), "dividend_reinvest", "txnKind reinvest");
  equal(state, txnKind("DIVIDEND_RE-INVEST"), "dividend_payout", "txnKind hyphen quirk");
  equal(state, txnKind("BONUS"), "dividend_reinvest", "txnKind bonus");
  equal(state, txnKind("something else"), "purchase", "txnKind default");
  check(state, isInvestmentTxn("DIVIDEND_PAYOUT"), "dividend is investment");
  check(state, !isInvestmentTxn("STT Deduction"), "stt excluded");
  check(state, !isInvestmentTxn("SEGREGATION_ACCOUNT"), "segregation excluded");
  check(state, !isInvestmentTxn("REVERSAL"), "reversal excluded");
  equal(
    state,
    normalizeName("HDFC Top 100 Fund (Direct) - Growth!"),
    "hdfc top 100 fund direct growth",
    "normalizeName",
  );
}

function checkMapper(state: CheckState): void {
  const mapper = new SchemeMapper(PLAN_ISINS);
  equal(state, mapper.match("ine002", "ignored")?.scheme_id ?? null, "S1", "ISIN-first");
  equal(state, mapper.match(null, "HDFC Top 100")?.scheme_id ?? null, "S1", "alias first-wins");
  equal(state, mapper.match("INE003", "ignored", "123")?.scheme_id ?? null, "S1", "AMFI wins");
  equal(state, mapper.match(null, "no such fund"), null, "unmapped");
}

function checkTransaction(state: CheckState): void {
  const t = toTransaction({
    date: "01-Jan-2024",
    type: "PURCHASE_SIP",
    units: -50,
    price: 10,
    amount: 500,
    unit_balance: 50,
  });
  equal(state, t.date, "2024-01-01", "toTransaction date");
  equal(state, t.kind, "sip", "toTransaction kind");
  equal(state, t.units, 50, "toTransaction abs units");
  equal(state, t.amount, 500, "toTransaction amount");
  equal(state, t.price, 10, "toTransaction price");
  equal(state, t.unit_balance, 50, "toTransaction balance");

  const fallback = toTransaction({ date: "2024-01-01", units: 3, nav: 7 });
  equal(state, fallback.amount, 21, "toTransaction amount fallback");
  equal(state, closingUnits({}, [fallback]), 3, "closingUnits from signed tape");
}

const CAS_OBJECT = {
  data: {
    investor: { name: "Sensitive Investor", pan: "ABCDE1234F", email: "private@example.com" },
    statement_period: { from: "2024-01-01", to: "2024-01-31" },
    parse_warnings: ["unused parse warning"],
    folios: [
      {
        folio: "12345678",
        advisor: "ARN-0001",
        schemes: [
          {
            scheme: "HDFC Top 100 Fund",
            isin: "INE001",
            plan: "Direct",
            option: "Growth",
            closing_balance: 100,
            transactions: [
              { date: "01-Jan-2024", type: "PURCHASE_SIP", units: 50, price: 10, amount: 500 },
              { date: "02/01/2024", type: "TAX", units: 1, amount: 10 },
            ],
          },
        ],
      },
      {
        folio: "87654321",
        schemes: [
          {
            scheme_name: "HDFC Top 100 Fund",
            isin: "INE001",
            transactions: [{ date: "2024-01-03", type: "REDEMPTION", units: 10, amount: 100 }],
          },
        ],
      },
      { schemes: [{ scheme: "Unknown Fund", isin: "INE999", transactions: [] }] },
    ],
  },
};

function checkCas(state: CheckState): void {
  const portfolio = casDataToPortfolio(CAS_OBJECT, fakeReference());
  equal(state, portfolio.schemes.length, 1, "CAMS duplicate folios merged");
  equal(state, portfolio.schemes[0].scheme_id, "S1", "CAMS scheme id");
  equal(state, portfolio.schemes[0].closing_units, 110, "CAMS closing units");
  equal(state, portfolio.schemes[0].value, 1100, "CAMS value");
  equal(state, portfolio.schemes[0].transactions.length, 2, "CAMS tax row dropped");
  equal(state, portfolio.unmapped_schemes.length, 1, "CAMS unmapped reported");
  equal(
    state,
    portfolio.unmapped_schemes[0].reason,
    "No matching ISIN or alias in plan_isins.",
    "unmapped reason",
  );
  equal(state, portfolio.valuation_date, "2024-01-03", "CAMS valuation date from tape");
  equal(state, portfolio.source, "cas", "CAMS source");
  equal(state, portfolio.warnings.length, 0, "CAMS no spurious warnings");

  const rendered = JSON.stringify(portfolio);
  for (const secret of ["Sensitive Investor", "ABCDE1234F", "private@example.com", "12345678", "ARN-0001"]) {
    check(state, !rendered.includes(secret), `PII leaked: ${secret}`);
  }

  const noNav = casDataToPortfolio(CAS_OBJECT, fakeReference({}), { valuationDate: "2026-10-31" });
  equal(state, noNav.valuation_date, "2026-10-31", "valuation override");
  equal(state, noNav.schemes[0].value, 0, "missing NAV -> zero value");
  equal(
    state,
    noNav.warnings[0],
    "No latest NAV for mapped scheme S1; value set to zero.",
    "NAV warning verbatim",
  );
}

function checkOtherPaths(state: CheckState): void {
  const cdsl = portfolioFromCdslCas(
    {
      data: {
        accounts: [
          {
            equities: [{}, {}],
            bonds: [{}],
            mutual_funds: [{ isin: "INE002", amfi: "123", name: "HDFC Top 100", balance: -20, nav: 8 }],
          },
        ],
      },
    },
    fakeReference({}),
  );
  equal(state, cdsl.schemes.length, 1, "CDSL mapped");
  equal(state, cdsl.schemes[0].closing_units, 20, "CDSL abs balance");
  equal(state, cdsl.schemes[0].nav, 8, "CDSL CAS NAV fallback");
  equal(state, cdsl.schemes[0].value, 160, "CDSL value");
  equal(state, cdsl.warnings.length, 3, "CDSL warning count");
  equal(
    state,
    cdsl.warnings[2],
    "CDSL/NSDL holdings CAS has no transaction tape: RET and DSC are unavailable. " +
      "Smallest data addition: a CAMS/KFintech CAS with dated transactions.",
    "CDSL data-need warning verbatim",
  );

  const manual = portfolioFromManual(
    [
      {
        scheme_name: "HDFC Top 100 Fund",
        isin: "INE001",
        units: 5,
        nav: 10,
        purchases: [{ date: "15-Jan-2024", amount: 500, price: 10, kind: "purchase" }],
      },
    ],
    fakeReference(),
  );
  equal(state, manual.schemes.length, 1, "manual mapped");
  equal(state, manual.schemes[0].value, 50, "manual value");
  equal(state, manual.schemes[0].transactions[0].units, 50, "manual units from price");
  equal(state, manual.source, "manual", "manual source");
}

/** Returns the number of passed assertions and a list of failure descriptions. */
export function runIngestSelfCheck(): SelfCheckResult {
  const state: CheckState = { passed: 0, failures: [] };
  checkDates(state);
  checkRules(state);
  checkMapper(state);
  checkTransaction(state);
  checkCas(state);
  checkOtherPaths(state);
  return { passed: state.passed, failures: state.failures };
}
