# BLSE-SAGE — Battery Lot Settlement Engine

Fortnightly supplier settlement for Sage Green Industries (Task 1).
Reads the battery lots from CSV and prints, per supplier and fortnight:
net kg by grade, payable, deductions and carry-forward.

**All rules live in one file: `settlement/config.py`** — scrap rates and their dates, the
payment-period split day, tare %, SoH limits, multipliers, unknown discount, leak penalty and
the two policy switches. Change a value there and the whole program (and the rule tests) use it.

Plain Python 3.9+, standard library only. Nothing to install.

## Run

```bash
python main.py                         # default rules
python main.py --csv output.csv        # also save the result as CSV
python main.py --damaged-as-leaking    # alternative policy for DAMAGED lots
python main.py --reject-blank-soh      # alternative policy for OK lots with no SoH
```

## Tests

```bash
python -m unittest -v
```

There is one test class per rule (`Rule1NetWeight` … `Rule6Rounding`), plus tests for the
period split, both policy switches and config validation. The rule tests read their numbers
from `config.py`, so they keep working after a rule is changed. `CurrentConfigRun` checks the
totals add up for whatever rules and lots file are in `config.py`; `QuestionHandCalculation`
always uses the question's original rules and its own copy of the original lots
(`tests/question_lots.csv`, never edit it) and proves the README answer (S3 = ₹1,67,975).

## Changing a rule and if Decision change 

Edit `settlement/config.py` only, for example:

```python
lots_file: str = "data/new_table.csv"              # settle a new table of lots
period_split_day: int = 10                         # pay 1-10 and 11-month end (31 = monthly)
("NMC", date(2026, 10, 14), Decimal("225")),       # new NMC rate from 14 Oct
("LCO", date(2026, 11, 1), Decimal("300")),        # a new chemistry with its own rate
grade_a_min_soh: Decimal = Decimal("85")           # grade A from SoH 85
leak_deduction_per_kg: Decimal = Decimal("30")     # Rs 30/kg for leaking lots
penalised_conditions: tuple = ("LEAKING", "SWOLLEN")   # penalise swollen lots too
```

A lot dated before any rate in `config.py` is logged as REJECTED (with the reason) instead of
stopping the run.

For a **new lots table**, replace `data/lots.csv` (same column headers), or save it as a new
file and point `lots_file` in `config.py` to it. `tests/question_lots.csv` is a fixed copy of the
question's table used only by the hand-calculation test — don't edit it.

Then run `python main.py` and `python -m unittest -v`. A mistyped value (split day 40,
B limit above A, unknown policy) stops the program with a clear message.

## Layout

```
data/lots.csv                   input lots (replace for a new table)
settlement/config.py            ALL rules: rates, dates, limits, penalty, policy switches
settlement/models.py            Lot, LotResult, PeriodSettlement
settlement/loader.py            reads lots.csv
settlement/rates.py             rate lookup by effective date (rates come from config.py)
settlement/engine.py            the rules and the settlement
settlement/report.py            console table and CSV output
main.py                         command line entry point
tests/test_rules.py             tests
tests/question_lots.csv         fixed copy of the question's table, for the hand-calculation test
```

## Output (default rules)

| Supplier | Period | Kg A | Kg B | Kg C | Lots ₹ | Deductions ₹ | Payable ₹ | Carry-forward ₹ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | 1–15 Oct | 500 | 0 | 288 | 2,28,480 | 0 | 2,28,480 | 0 |
| S1 | 16–31 Oct | 1,000 | 0 | 0 | 83,200 | 0 | 83,200 | 0 |
| S2 | 1–15 Oct | 0 | 1,152 | 0 | 66,355 | 0 | 66,355 | 0 |
| S2 | 16–31 Oct | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S3 | 1–15 Oct | 400 | 0 | 575 | 1,71,600 | 3,625 | **1,67,975** | 0 |
| S4 | 16–31 Oct | 0 | 0 | 136 | 6,365 | 0 | 6,365 | 0 |
| S5 | 16–31 Oct | 0 | 0 | 0 | 0 | 4,800 | 0 | 4,800 |

Lot log: L4 (12-Oct) superseded by the 13-Oct re-test · L8 rejected (net −10 kg) ·
L6 and L9 leaking (deductions ₹3,625 and ₹4,800).

## (a) Ambiguities and decisions

Full list with reasons: [understanding.md](understanding.md), section 7. In short:

1. Grade B is 60 ≤ SoH < 80, so 79.99 is B. A is SoH ≥ 80.
2. Blank SoH → grade C (A/B can't be proved). *Switch: `--reject-blank-soh` if required only that time.*
3. DAMAGED and SWOLLEN are paid at grade C with no deduction; rule 4 names only LEAKING rest all paid. *Switch: `--damaged-as-leaking`.*
4. The rate is the one in force on the received date.
5. The grade multiplier applies to MIXED and unknown chemistry too.
6. Chemistry is matched case-insensitively (`nmc` = NMC); anything other than NMC, LFP or MIXED is unknown.
7. Tare 0 is a real value; only a blank tare gets the 4% default.
8. Rejected lots are neither paid nor deducted.
9. "Latest" re-test = latest received date; on the same date, the later line in the file.
10. Leak deductions are rounded per lot, like amounts.
11. A shortfall carries to the same supplier's next period that has lots.
12. Net kg by grade counts paid lots only; leaking kg is reported separately.
