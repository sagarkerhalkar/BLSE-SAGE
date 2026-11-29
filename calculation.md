# Calculation — How the Settlement Is Worked Out

This file shows the full calculation for every lot, worked by my understanding. The meaning of the rules and
the decision points are in [`understanding.md`](understanding.md).

\---

## 1\. Step-by-step method (applied to every lot)

|Step|What I do|Rule|
|-|-|-|
|1|**Clean the chemistry**: trim spaces and convert to uppercase (`nmc` → `NMC`).|3|
|2|**Handle re-tests**: if the same lot ID appears more than once, keep only the latest record (by received date). The earlier one is logged as *SUPERSEDED* and not paid.|5|
|3|**Net kg** = Gross − Tare. If tare is blank, Tare = 4% of Gross.|1|
|4|**Reject** the lot if Net kg ≤ 0.|1|
|5|**Fortnight**: received on the 1st–15th → period 1; received on the 16th–month end → period 2.|–|
|6|**Scrap rate**: the rate whose "effective from" date is the latest one on or before the received date.|–|
|7|**Base rate by chemistry**: NMC → NMC rate; LFP → LFP rate; MIXED → lower of NMC and LFP; unknown → LFP rate × 0.9.|3|
|8|**Grade**: A if Condition = OK and SoH ≥ 80 (×1.6); B if Condition = OK and 60 ≤ SoH < 80 (×1.2); everything else C (×1.0).|2|
|9|**Lot amount** = Net kg × Base rate × Multiplier, rounded to the nearest rupee (half up).|2, 6|
|10|**LEAKING lots**: lot amount = 0; deduction = ₹25 × Net kg (rounded to the nearest rupee).|4|
|11|**Period payable** = MAX(0, Sum of lot amounts − Deductions − Shortfall brought in).|4, 6|
|12|**Carry-forward** = MAX(0, Deductions + Shortfall brought in − Sum of lot amounts). This goes to the same supplier's next period.|4|

### Scrap rate in force on each date (₹/kg)

|Chemistry|1 Oct – 11 Oct|12 Oct – 15 Oct|16 Oct onwards|
|-|-:|-:|-:|
|NMC|210|225|225|
|LFP|48|48|52|
|MIXED (lower of the two)|48|48|52|
|Unknown (LFP − 10%)|43.20|43.20|46.80|

\---

## 2\. Lot-by-lot calculation

|Lot|Supplier|Period|Net kg|Rate (₹/kg)|Grade|Lot amount (₹)|Deduction (₹)|Status|
|-|-|-|-:|-:|:-:|-:|-:|-|
|L1|S1|1–15 Oct|520 − 20 = **500**|NMC 210|A (84, OK)|500 × 210 × 1.6 = **1,68,000**|0|Paid|
|L2|S2|1–15 Oct|1200 − 48 (4%) = **1,152**|LFP 48|B (71.5, OK)|1152 × 48 × 1.2 = 66,355.2 → **66,355**|0|Paid|
|L3|S1|1–15 Oct|300 − 12 = **288**|NMC 210|C (SWOLLEN)|288 × 210 × 1.0 = **60,480**|0|Paid|
|L4 (12-Oct)|S3|–|400|–|–|–|–|**Taken Latest one** (logged)|
|L4 (13-Oct)|S3|1–15 Oct|410 − 10 = **400**|NMC 225|A (81, OK)|400 × 225 × 1.6 = **1,44,000**|0|Paid|
|L5|S3|1–15 Oct|600 − 25 = **575**|MIXED → min(225, 48) = 48|C (no SoH)|575 × 48 × 1.0 = **27,600**|0|Paid|
|L6|S3|1–15 Oct|150 − 5 = **145**|–|–|0|145 × 25 = **3,625**|Leaking|
|L7|S4|16–31 Oct|140 − 4 = **136**|Unknown → 52 × 0.9 = 46.8|C (DAMAGED)|136 × 46.8 = 6,364.8 → **6,365**|0|Paid|
|L8|S2|16–31 Oct|250 − 260 = **−10**|–|–|0|0|**Rejected**|
|L9|S5|16–31 Oct|200 − 8 = **192**|–|–|0|192 × 25 = **4,800**|Leaking|
|L10|S1|16–31 Oct|1000 − 0 = **1,000**|LFP 52|A (95, OK)|1000 × 52 × 1.6 = **83,200**|0|Paid|

\---

## 3\. Settlement per supplier and period

|Supplier|Period|Net kg A|Net kg B|Net kg C|Leaking kg|Lot amounts (₹)|Deductions (₹)|Brought in (₹)|**Payable (₹)**|Carry-forward (₹)|
|-|-|-:|-:|-:|-:|-:|-:|-:|-:|-:|
|S1|1–15 Oct|500|0|288|0|2,28,480|0|0|**2,28,480**|0|
|S1|16–31 Oct|1,000|0|0|0|83,200|0|0|**83,200**|0|
|S2|1–15 Oct|0|1,152|0|0|66,355|0|0|**66,355**|0|
|S2|16–31 Oct|0|0|0|0|0|0|0|**0**|0|
|S3|1–15 Oct|400|0|575|145|1,71,600|3,625|0|**1,67,975**|0|
|S4|16–31 Oct|0|0|136|0|6,365|0|0|**6,365**|0|
|S5|16–31 Oct|0|0|0|192|0|4,800|0|**0**|**4,800**|
|**Total**||**1,900**|**1,152**|**999**|**337**|**5,56,000**|**8,425**||**5,52,375**|**4,800**|

Supplier/period combinations with no lots (S3 16–31 Oct, S4 1–15 Oct, S5 1–15 Oct) are all zero.
S2's 16–31 Oct row is zero because its only lot (L8) was rejected.
S5's ₹4,800 shortfall carries into its first November period.

\---

### 4.1 DAMAGED policy: both calculations

Only **L7** (S4, 16-Oct, unknown chemistry, net 136 kg) is DAMAGED.

||**Option A: Paid as Grade C (default)**|**Option B: Treated as LEAKING**|
|-|-|-|
|Why|Rule 4 names only LEAKING. DAMAGED isn't "OK", so it's Grade C under Rule 2|Business view: a damaged battery is also hazardous|
|L7 lot amount|136 × 46.80 × 1.0 = 6,364.80 → **₹6,365**|**₹0**|
|L7 deduction|₹0|136 × 25 = **₹3,400**|
|**S4 payable (16–31 Oct)**|**₹6,365**|MAX(0, 0 − 3,400) = **₹0**|
|**S4 carry-forward**|₹0|**₹3,400** (to S4's first November period)|

**Effect on the totals (only S4 changes):**

|Total|Option A|Option B|Change|
|-|-:|-:|-:|
|Net kg Grade C|999|863|−136|
|Leaking / penalised kg|337|473|+136|
|Lot amounts|₹5,56,000|₹5,49,635|−6,365|
|Deductions|₹8,425|₹11,825|+3,400|
|Payable|₹5,52,375|₹5,46,010|−6,365|
|Carry-forward|₹4,800|₹8,200|+3,400|

**S3 1–15 Oct is ₹1,67,975 under both options**, because L7 belongs to S4.

### 4.2 Blank SoH policy: both calculations

Blank SoH matters only for **L5** (S3, MIXED, OK, net 575 kg). L6 and L9 are LEAKING and L7 is
DAMAGED, so their result doesn't depend on SoH.

||**Option A: Grade C (default)**|**Option B: Reject until re-tested**|
|-|-|-|
|Why|Not mentioned in the rules. A and B can't be proved, so the lot falls under "all else"|Business view: don't pay for a lot whose health wasn't measured|
|L5 lot amount|575 × 48 × 1.0 = **₹27,600**|**₹0** (logged as rejected: no SoH)|
|**S3 payable (1–15 Oct)**|1,44,000 + 27,600 − 3,625 = **₹1,67,975**|1,44,000 − 3,625 = **₹1,40,375**|

**Effect on the totals (only S3 changes):** Grade C kg 999 → 424; lot amounts and payable
both fall by ₹27,600 (payable ₹5,52,375 → ₹5,24,775).

> Option B is \\\*\\\*not\\\*\\\* supported by the rules (Rule 1 rejects only on net ≤ 0), so it stays an
> option, not the default. \\\*\\\*The README's hand calculation uses the default: ₹1,67,975.\\\*\\\*

### 4.3 How the program handles this

```text
config:
  DAMAGED\\\_POLICY   = PAY\\\_GRADE\\\_C     # or TREAT\\\_AS\\\_LEAKING
  BLANK\\\_SOH\\\_POLICY = GRADE\\\_C         # or REJECT

for each lot:
    if condition == LEAKING
       or (condition == DAMAGED and DAMAGED\\\_POLICY == TREAT\\\_AS\\\_LEAKING):
        amount = 0;  deduction = round(net\\\_kg \\\* 25)
    elif soh is blank and BLANK\\\_SOH\\\_POLICY == REJECT:
        status = REJECTED ("no SoH");  amount = 0
    else:
        grade  = A / B / C as per Rule 2   (blank SoH -> C)
        amount = round(net\\\_kg \\\* rate \\\* multiplier)
```

Tests cover **both** values of each setting, e.g.
`test\\\_damaged\\\_paid\\\_grade\\\_c\\\_by\\\_default` (L7 = ₹6,365) and
`test\\\_damaged\\\_treated\\\_as\\\_leaking\\\_when\\\_configured` (L7 deduction = ₹3,400, S4 carry-forward = ₹3,400).

