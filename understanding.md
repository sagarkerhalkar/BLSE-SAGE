# Understanding the Question — Battery Lot Settlement Engine

This file explains what Task 1 asks for, in plain words: the business context, the terms used,
what each rule means, the traps hidden in the data, and the decisions I made where the rules are
unclear. The numbers are worked out in [`calculation.md`](calculation.md).

---

## 1. The business in one paragraph

**Sage Green Industries** is a recycler. It buys **old (end-of-life) lithium-ion batteries**
from suppliers. Each delivery is called a **lot**. Sage Green weighs each lot, checks its health
and condition, and pays the supplier by weight. Payments are made **every fortnight**: once for
lots received on the 1st–15th of the month and once for lots received from the 16th to the month end.

The task is to **build a program** that reads the list of lots and works out what each supplier
is owed in each fortnight.

---

## 2. Terms used in the question

| Term | Meaning |
|------|---------|
| **Lot** | One delivery of batteries, with an ID such as L1, L2… |
| **Received** | The date the lot arrived. It decides the fortnight and the scrap rate. |
| **Chemistry** | The battery type. **NMC** (Nickel-Manganese-Cobalt) is worth more; **LFP** (Lithium-Iron-Phosphate) is worth less; **MIXED** is a mix of both; **unknown** means the type is not known. |
| **Gross kg** | The weight including packaging, pallet or container. |
| **Tare kg** | The weight of the packaging only. |
| **Net kg** | The actual battery weight = Gross − Tare. Payment is based on this. |
| **SoH %** | *State of Health*: how much capacity the battery still has compared with a new one. A higher SoH means the battery is worth more. |
| **Condition** | The physical state: **OK**, **SWOLLEN**, **DAMAGED** or **LEAKING**. Leaking batteries are hazardous and cost money to handle. |
| **Supplier** | Who sold the lot (S1–S5). |
| **Scrap rate** | The base price in ₹ per kg. It depends on the chemistry and changes on certain dates. |
| **Period** | A fortnight: 1st–15th or 16th–month end. |
| **Payable** | The amount Sage Green pays the supplier for a period. |
| **Deduction** | A penalty taken off the payable (for leaking lots). |
| **Carry-forward** | Any deduction that couldn't be recovered because the payable would have gone below zero. It is taken from the supplier's next period instead. |

---

## 3. The rules in plain words

### Rule 1: Net weight
- Net kg = Gross − Tare.
- If **tare is missing**, assume the packaging weighs **4% of gross**.
  *Example: L2 has gross 1,200 and no tare, so tare = 48 and net = 1,152.*
- If net comes out **zero or negative**, the data is impossible, so **reject the lot**.
  *Example: L8 has gross 250 and tare 260, so net = −10 and the lot is rejected.*

### Rule 2: Grade (quality bonus)
| Grade | Condition | Paid at |
|-------|-----------|---------|
| **A** | SoH ≥ 80 **and** condition OK | 1.6 × scrap rate (60% premium, because the cells can be reused) |
| **B** | SoH 60–79 **and** condition OK | 1.2 × scrap rate |
| **C** | Everything else (low SoH, no SoH, swollen, damaged) | 1.0 × scrap rate |

> **My understanding: SoH blank.** The question does not say what to do when SoH is missing.
> Grade A needs SoH ≥ 80 and Grade B needs SoH 60–79. With no SoH, neither can be proved, so
> the lot falls under **"all else" → Grade C (1.0×)**. I don't reject the lot (Rule 1 rejects
> only on net ≤ 0) and I don't give it A or B (that would pay a bonus for quality nobody measured).
>
> | Lot | Condition | Effect of the blank SoH |
> |-----|-----------|-------------------------|
> | **L5** | OK | **Only lot affected.** It can't be A or B, so it's **Grade C**: 575 × ₹48 × 1.0 = ₹27,600 |
> | L6 | LEAKING | None. It isn't paid anyway; only a deduction applies |
> | L7 | DAMAGED | None. It's already Grade C because the condition isn't OK |
> | L9 | LEAKING | None. It isn't paid anyway; only a deduction applies |

### Rule 3: Special chemistries
- **MIXED** is paid at the **lower** of the NMC and LFP rates. Sage Green can't be sure of the mix, so it takes the safe price.
- **Unknown** is paid at the **LFP rate minus 10%**: the cheapest rate plus a penalty for not knowing.

### Rule 4: Leaking lots (penalty)
- A **LEAKING** lot is **not paid** at all.
- On top of that, **₹25 per net kg** is **deducted** from the supplier's payable for that period, to cover hazardous handling.
- The payable **can never be negative**. If the deduction is bigger than what the supplier earned,
  the payable is 0 and the remaining amount is **carried forward** to the supplier's next period.

> **My understanding: DAMAGED vs LEAKING.** Rule 4 names **only LEAKING** as unpaid and
> penalised. It says nothing about DAMAGED (or SWOLLEN). So I **pay** DAMAGED and SWOLLEN lots,
> at **Grade C (1.0×)**: they aren't "OK", so Rule 2 puts them in "all else". **No deduction**
> applies to them.
>
> | Condition | Paid? | Grade | Deduction |
> |-----------|-------|-------|-----------|
> | OK | Yes | A, B or C, depending on SoH | No |
> | SWOLLEN | Yes | Always C (1.0×) | No |
> | DAMAGED | Yes | Always C (1.0×) | No |
> | LEAKING | **No** | – | **₹25 × net kg** |
>
> *Example: L7 (DAMAGED, unknown chemistry, S4) = 136 kg × ₹46.80 × 1.0 = ₹6,364.80, rounded to **₹6,365 paid**.
> In real life a damaged battery may also be hazardous, but the rules don't say to penalise it,
> so I follow what is written.*

### Rule 5: Re-tests
- If the same lot ID appears twice, the lot was **re-tested**. Use the **latest** record and
  **log** (record) the earlier one. Don't pay both.
  *Example: L4 appears on 12-Oct (SoH 79.99) and 13-Oct (SoH 81). Use 13-Oct.*

### Rule 6: Rounding
- Round **each lot's amount** to the nearest rupee, with **.5 rounding up**.
- Period totals = the **sum of the already-rounded lot amounts**. Don't round only the total.

### Scrap rates (change by date)
- **NMC:** ₹210/kg from 1 Oct, **₹225/kg from 12 Oct**
- **LFP:** ₹48/kg from 1 Oct, **₹52/kg from 16 Oct**

So the same chemistry can have a different price depending on when the lot was received.

---

## 4. What the program must output

For **each supplier** and **each fortnight**:

1. **Net kg by grade** (how many kg were Grade A, B and C)
2. **Payable** (₹)
3. **Deductions** (₹)
4. **Carry-forward** (₹ of shortfall pushed to the next period)

---

## 5. What must be submitted

1. A **Git repository** with **real commit history**: many small commits over time, not one big upload.
2. **Tests for every rule** (rules 1–6), proving the code follows each one.
3. A **README** that includes:
   - **(a)** every ambiguity in the rules and the decision taken (see section 7 below)
   - **(b)** a **hand calculation**, done without running code, of **S3's payable for 1–15 October** (see `calculation.md`)

---

## 6. Traps hidden in the data

The data is deliberately messy, to test whether the program handles edge cases:

| Lot | Trap | What it tests |
|-----|------|---------------|
| L2 | Tare is **blank** | The 4% default tare (rule 1) |
| L3 | SoH 80 but **SWOLLEN** | That the grade needs both SoH **and** condition OK, so it's Grade C |
| L4 | **Appears twice**; the first SoH is 79.99 | Re-test handling (rule 5), and the gap between "79" and "80" |
| L4, L5 | Received **12 Oct** | The NMC rate change on exactly that date |
| L5 | **MIXED**, SoH blank | The MIXED rate, and grading with no SoH |
| L6 | **LEAKING** on **15 Oct** | The leak deduction, and that the 15th is still period 1 |
| L7 | **unknown** chemistry on **16 Oct** | LFP − 10%, the LFP rate change, and that the 16th starts period 2 |
| L8 | Lowercase **nmc**; tare > gross | Case-insensitive matching, and rejecting a negative net |
| L9 | **LEAKING**, and supplier S5 has no other lots | Payable floored at 0 and the deduction **carried forward** |
| L10 | Tare = **0**; received on **31 Oct** | That 0 is not blank, and the month-end boundary |

---

## 7. Ambiguities and my decisions

| # | Ambiguity | My decision |
|---|-----------|-------------|
| 1 | Grade B says "SoH 60–79". Where does 79.99 go? | B covers 60 ≤ SoH < 80, so 79.99 is **Grade B**. No value falls into a gap. |
| 2 | Is SoH 60 included in B? Is 80 included in A? | Yes to both: A is ≥ 80, B is ≥ 60. |
| 3 | SoH is blank, and the question doesn't say what to do (L5, L6, L7, L9). | It's not mentioned, so I take **Grade C**: neither the A nor the B test can be proved, so the lot falls under "all else". It isn't rejected and gets no bonus. Only L5 is affected (₹27,600); the others are already unpaid or Grade C. |
| 4 | Which date decides the scrap rate? | The lot's **received date**. A rate applies from its effective date onwards. |
| 5 | Does the grade multiplier apply to MIXED and unknown chemistry? | **Yes**: the grade multiplier is applied to the adjusted base rate. |
| 6 | "Lower of NMC and LFP" for MIXED: lower on which date? | Both rates are taken on the lot's received date, and the lower one is used. |
| 7 | Chemistry written in lowercase (`nmc`). | Matching ignores case: `nmc` = NMC. |
| 8 | What counts as "unknown chemistry"? | Anything that isn't NMC, LFP or MIXED after cleaning. |
| 9 | Tare of **0** (L10) vs tare **blank**. | 0 is a real value, so tare = 0. Only a blank tare gets the 4% default. |
| 10 | Tare greater than gross (L8). | Net ≤ 0, so the lot is **rejected**. It isn't paid and isn't deducted. |
| 11 | Repeated lot ID (L4): which record is "latest"? | The one with the later **received date**. If two records have the same date, the one lower in the file wins. |
| 12 | A re-test in a different period or for a different supplier. | Not in this data. The latest record decides everything, including the supplier and the period. |
| 13 | Is a LEAKING lot also graded and paid at Grade C? | **No.** A leaking lot is never paid. It only creates a deduction. |
| 14 | Is the leak deduction rounded? | Yes, per lot to the nearest rupee, the same as lot amounts. |
| 15 | Where do the leak deduction and carry-forward go? | They go against that supplier's payable in the **same period**. Any shortfall goes into the **same supplier's next period**. |
| 16 | Are DAMAGED and SWOLLEN lots paid or penalised like LEAKING? | Rule 4 names **only LEAKING**, not DAMAGED, so I **pay** DAMAGED and SWOLLEN lots at **Grade C (1.0×)** with **no deduction**. L7 (DAMAGED) is paid ₹6,365. |
| 17 | Rounding method. | Half up (e.g. 0.5 → 1). The rule is applied per lot, and period totals are sums of the rounded lots. |
| 18 | A supplier with no lots in a period. | Payable = 0, but any shortfall brought in still carries forward. |
| 19 | Which kg are reported "by grade"? | Only paid lots. Leaking kg are shown separately. Rejected and superseded lots are excluded. |

**Configurable decisions:** #3 (blank SoH) and #16 (DAMAGED) are settings in the program
(`BLANK_SOH_POLICY`, `DAMAGED_POLICY`). The default follows the rules as written; the alternative
(reject blank SoH / treat DAMAGED as LEAKING) can be switched on. Both calculations are shown in
`calculation.md`, section 5.
