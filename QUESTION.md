# Task 1 — Battery Lot Settlement Engine (Sage Green Industries)

Sage Green Industries buys end-of-life lithium-ion batteries and pays suppliers fortnightly
(1st–15th, 16th–month end). In any language, build a program that reads the lots below and
outputs, per supplier and period: **net kg by grade, payable, deductions and carry-forward**.

## Input lots

| Lot | Received  | Chemistry | Gross kg | Tare kg | SoH % | Condition | Supplier |
|-----|-----------|-----------|---------:|--------:|------:|-----------|----------|
| L1  | 03-Oct-26 | NMC       | 520      | 20      | 84    | OK        | S1       |
| L2  | 05-Oct-26 | LFP       | 1200     |         | 71.5  | OK        | S2       |
| L3  | 11-Oct-26 | NMC       | 300      | 12      | 80    | SWOLLEN   | S1       |
| L4  | 12-Oct-26 | NMC       | 410      | 10      | 79.99 | OK        | S3       |
| L4  | 13-Oct-26 | NMC       | 410      | 10      | 81    | OK        | S3       |
| L5  | 12-Oct-26 | MIXED     | 600      | 25      |       | OK        | S3       |
| L6  | 15-Oct-26 | NMC       | 150      | 5       |       | LEAKING   | S3       |
| L7  | 16-Oct-26 | unknown   | 140      | 4       |       | DAMAGED   | S4       |
| L8  | 20-Oct-26 | nmc       | 250      | 260     | 85    | OK        | S2       |
| L9  | 22-Oct-26 | LFP       | 200      | 8       |       | LEAKING   | S5       |
| L10 | 31-Oct-26 | LFP       | 1000     | 0       | 95    | OK        | S1       |

*(Blank cells are blank in the original question.)*

## Scrap rates (₹/kg, effective from)

- **NMC:** 210 from 1 Oct, 225 from 12 Oct
- **LFP:** 48 from 1 Oct, 52 from 16 Oct

## Rules

1. Net kg = gross − tare. If tare is blank, use 4% of gross. Reject a lot whose net is zero or negative.
2. Grade A: SoH ≥ 80 and OK → 1.6 × scrap rate; Grade B: SoH 60–79 and OK → 1.2 ×; all else Grade C → 1.0 ×.
3. MIXED is paid at the lower of the NMC and LFP rates. Unknown chemistry is paid at the LFP rate less 10%.
4. LEAKING lots are not paid; deduct ₹25 per net kg from the supplier's payable that period. Payable never goes below zero; any shortfall carries forward.
5. A repeated lot ID is a re-test: use the latest record and log the earlier one.
6. Round each lot amount to the nearest rupee (half up); period totals are sums of rounded lots.

## Submit

A Git repository with real commit history, tests for every rule, and a README listing:

- **(a)** every ambiguity in these rules and your decision, and
- **(b)** a hand calculation, without running code, of S3's payable for 1–15 October.
