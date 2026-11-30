# Tests for every rule.  Run with:  python -m unittest -v
#
# The rule tests read their numbers from config.py (S = DEFAULT_SETTINGS).
# So if you change a rule in config.py - SoH limits, rates, dates, split day, penalty -
# these tests check the NEW rule automatically. No test needs editing.
#
# Only the hand-calculation check (class QuestionHandCalculation) uses the question's
# ORIGINAL rules and ORIGINAL table (tests/question_lots.csv) on purpose, so it always
# proves the README answer of Rs 1,67,975 - even if config.py or data/lots.csv change.
# Never edit tests/question_lots.csv.
#
# assertEqual(a, b) means "a must equal b, otherwise the test FAILS".

import os                                   # to build the path to the data folder
import unittest                             # Python's built-in test tool (nothing to install)
from dataclasses import replace             # copy Settings with one value changed
from datetime import date, timedelta        # dates, and "one day before"
from decimal import Decimal as D            # short name: D("400") instead of Decimal("400")

from settlement.config import (DEFAULT_SETTINGS, GRADE_C, PAY_GRADE_C, REJECT,
                               TREAT_AS_LEAKING, Settings)
from settlement.engine import (base_rate, evaluate_lot, grade_for, net_kg,
                               period_for, resolve_retests, round_rupee, settle)
from settlement.loader import load_lots
from settlement.models import LEAKING, PAID, REJECTED, Lot
from settlement.rates import RateTable

ROOT = os.path.join(os.path.dirname(__file__), "..")              # project folder
QUESTION_LOTS = os.path.join(os.path.dirname(__file__), "question_lots.csv")  # fixed copy of the question's table

S = DEFAULT_SETTINGS                                   # the rules from config.py
RATES = RateTable.from_settings(S)                     # the rates from config.py
ALL_RATES_STARTED = max(start for _, start, _ in S.rates)   # a day when every rate has started


def make_lot(**overrides):
    """A normal test lot. Change only what the test cares about.

    make_lot(soh=D("79.99"))  -> same lot, but SoH 79.99
    """
    values = dict(lot_id="T1", received=ALL_RATES_STARTED, chemistry="NMC",
                  gross_kg=D("100"), tare_kg=D("0"), soh=S.grade_a_min_soh,
                  condition="OK", supplier="S1", line_no=2)
    values.update(overrides)                # replace the defaults with whatever the test passed
    return Lot(**values)


def nmc_rate():
    return RATES.rate_on("NMC", ALL_RATES_STARTED)


# ---------------------------------------------------------------- Rule 1
class Rule1NetWeight(unittest.TestCase):
    """Net kg = gross - tare. Blank tare = default % of gross. Net <= 0 is rejected."""

    def test_net_is_gross_minus_tare(self):
        # L1: 520 - 20 = 500
        self.assertEqual(net_kg(make_lot(gross_kg=D("520"), tare_kg=D("20")), S), D("500"))

    def test_blank_tare_uses_default_percent_of_gross(self):
        # L2: 1200 - (4% of 1200) = 1152  (uses whatever % is in config.py)
        expected = D("1200") - D("1200") * S.default_tare_pct
        self.assertEqual(net_kg(make_lot(gross_kg=D("1200"), tare_kg=None), S), expected)

    def test_zero_tare_is_not_treated_as_blank(self):
        # L10: tare 0 is a real value -> no default % -> 1000
        self.assertEqual(net_kg(make_lot(gross_kg=D("1000"), tare_kg=D("0")), S), D("1000"))

    def test_negative_net_is_rejected(self):
        # L8: 250 - 260 = -10 -> rejected, not paid, not deducted
        result = evaluate_lot(make_lot(gross_kg=D("250"), tare_kg=D("260")), RATES, S)
        self.assertEqual(result.status, REJECTED)
        self.assertEqual(result.amount, 0)
        self.assertEqual(result.deduction, 0)

    def test_zero_net_is_rejected(self):
        # 50 - 50 = 0 -> also rejected ("zero or negative")
        result = evaluate_lot(make_lot(gross_kg=D("50"), tare_kg=D("50")), RATES, S)
        self.assertEqual(result.status, REJECTED)


# ---------------------------------------------------------------- Rule 2
class Rule2Grade(unittest.TestCase):
    """A: SoH >= A limit and OK. B: SoH >= B limit and OK. Else C. Limits from config.py."""

    def test_exactly_a_limit_is_grade_a(self):
        self.assertEqual(grade_for(make_lot(soh=S.grade_a_min_soh), S), "A")      # 80 -> A

    def test_just_below_a_limit_is_grade_b(self):
        soh = S.grade_a_min_soh - D("0.01")                                         # 79.99 -> B
        self.assertEqual(grade_for(make_lot(soh=soh), S), "B")

    def test_exactly_b_limit_is_grade_b(self):
        self.assertEqual(grade_for(make_lot(soh=S.grade_b_min_soh), S), "B")      # 60 -> B

    def test_just_below_b_limit_is_grade_c(self):
        soh = S.grade_b_min_soh - D("0.01")                                         # 59.99 -> C
        self.assertEqual(grade_for(make_lot(soh=soh), S), "C")

    def test_high_soh_but_not_ok_is_grade_c(self):
        # good SoH doesn't help if the condition isn't OK (like L3 SWOLLEN)
        self.assertEqual(grade_for(make_lot(soh=D("100"), condition="SWOLLEN"), S), "C")

    def test_blank_soh_is_grade_c(self):
        # no SoH -> can't prove A or B -> C (like L5)
        self.assertEqual(grade_for(make_lot(soh=None), S), "C")

    def test_each_grade_gets_its_multiplier(self):
        # 100 kg NMC: amount = 100 x rate x (multiplier of that grade)
        soh_for = {"A": S.grade_a_min_soh, "B": S.grade_b_min_soh, "C": S.grade_b_min_soh - 1}
        for grade, soh in soh_for.items():
            with self.subTest(grade=grade):
                result = evaluate_lot(make_lot(soh=soh), RATES, S)
                self.assertEqual(result.grade, grade)
                self.assertEqual(result.amount, round_rupee(D("100") * nmc_rate() * S.multipliers[grade]))


# ---------------------------------------------------------------- Rule 3
class Rule3Chemistry(unittest.TestCase):
    """Rate by date. MIXED = lower of NMC/LFP. Unknown = LFP less discount. Rates from config.py."""

    def test_every_rate_starts_on_its_date(self):
        # For each rate in config.py: its start day gets the new rate,
        # the day before gets the previous rate (or an error if there is none).
        for chem, start, rate in S.rates:
            with self.subTest(chem=chem, start=start):
                self.assertEqual(base_rate(chem, start, RATES, S), rate)
                earlier = sorted((d, r) for c, d, r in S.rates if c == chem and d < start)
                day_before = start - timedelta(days=1)
                if earlier:
                    self.assertEqual(base_rate(chem, day_before, RATES, S), earlier[-1][1])
                else:
                    with self.assertRaises(ValueError):
                        base_rate(chem, day_before, RATES, S)

    def test_mixed_uses_lower_rate(self):
        # L5: min(NMC, LFP) on that day
        day = ALL_RATES_STARTED
        expected = min(RATES.rate_on("NMC", day), RATES.rate_on("LFP", day))
        self.assertEqual(base_rate("MIXED", day, RATES, S), expected)

    def test_unknown_is_lfp_less_discount(self):
        # L7: LFP x (1 - 10%)
        day = ALL_RATES_STARTED
        expected = RATES.rate_on("LFP", day) * (1 - S.unknown_discount)
        self.assertEqual(base_rate("unknown", day, RATES, S), expected)

    def test_chemistry_with_its_own_rate_uses_it(self):
        # add "LCO" to the rates -> it's no longer "unknown", it gets its own rate
        day = ALL_RATES_STARTED
        settings = replace(S, rates=S.rates + (("LCO", day, D("300")),))
        rates = RateTable.from_settings(settings)
        self.assertEqual(base_rate("LCO", day, rates, settings), D("300"))

    def test_lot_before_any_rate_is_rejected_not_crashed(self):
        # a lot dated before the first rate: logged as REJECTED, the rest of the run continues
        first_start = min(start for chem, start, _ in S.rates if chem == "NMC")
        lot = make_lot(received=first_start - timedelta(days=1))
        result = evaluate_lot(lot, RATES, S)
        self.assertEqual(result.status, REJECTED)
        self.assertIn("No NMC rate", result.note)

    def test_chemistry_is_case_insensitive(self):
        # L8 is written "nmc" - must get the same rate as "NMC"
        day = ALL_RATES_STARTED
        self.assertEqual(base_rate("nmc", day, RATES, S), base_rate("NMC", day, RATES, S))


# ---------------------------------------------------------------- Rule 4
class Rule4Leaking(unittest.TestCase):
    """LEAKING: not paid, deduction per kg. Payable never < 0, shortfall carries forward."""

    def test_leaking_lot_is_not_paid_and_deducted(self):
        # L6: 145 kg x Rs 25 deducted, 0 paid
        lot = make_lot(gross_kg=D("150"), tare_kg=D("5"), condition="LEAKING", soh=None)
        result = evaluate_lot(lot, RATES, S)
        self.assertEqual(result.status, LEAKING)
        self.assertEqual(result.amount, 0)
        self.assertEqual(result.deduction, round_rupee(D("145") * S.leak_deduction_per_kg))

    def test_payable_never_below_zero_and_shortfall_carries_forward(self):
        # S5: only a leaking lot -> payable 0 (not negative), whole deduction carried forward
        lot = make_lot(gross_kg=D("200"), tare_kg=D("8"), condition="LEAKING", soh=None)
        settlements, results, _ = settle([lot], S)
        self.assertEqual(settlements[0].payable, 0)
        self.assertEqual(settlements[0].carry_forward, results[0].deduction)

    def test_carry_forward_is_taken_from_next_period(self):
        # 1st period: a leaking lot -> shortfall
        # 2nd period: an earning lot -> pays earnings minus that shortfall
        first_day = ALL_RATES_STARTED.replace(day=1)                         # in period 1
        after_first_period = period_for(first_day, S)[1] + timedelta(days=1)
        second_day = max(after_first_period, ALL_RATES_STARTED)              # next period, rates started
        leak = make_lot(lot_id="A", gross_kg=D("10"), tare_kg=D("0"), condition="LEAKING",
                        soh=None, received=first_day)
        earn = make_lot(lot_id="B", gross_kg=D("1000"), tare_kg=D("0"), received=second_day)
        first, second = settle([leak, earn], S)[0]

        shortfall = round_rupee(D("10") * S.leak_deduction_per_kg)
        earned = second.lot_total
        self.assertEqual(first.carry_forward, shortfall)
        self.assertEqual(second.brought_forward, shortfall)
        self.assertEqual(second.payable, max(earned - shortfall, D("0")))
        self.assertEqual(second.carry_forward, max(shortfall - earned, D("0")))

    def test_extra_penalised_condition_is_treated_as_leaking(self):
        # add SWOLLEN to penalised_conditions -> a swollen lot is not paid and is deducted
        settings = replace(S, penalised_conditions=("LEAKING", "SWOLLEN"))
        result = evaluate_lot(make_lot(condition="SWOLLEN"), RATES, settings)
        self.assertEqual(result.status, LEAKING)
        self.assertEqual(result.deduction, round_rupee(D("100") * S.leak_deduction_per_kg))

    def test_damaged_paid_as_grade_c_when_policy_is_pay(self):
        # L7 with the default policy: paid at grade C
        settings = replace(S, damaged_policy=PAY_GRADE_C, penalised_conditions=("LEAKING",))
        result = evaluate_lot(make_lot(condition="DAMAGED"), RATES, settings)
        self.assertEqual(result.status, PAID)
        self.assertEqual(result.grade, "C")
        self.assertEqual(result.amount, round_rupee(D("100") * nmc_rate() * S.multipliers["C"]))

    def test_damaged_treated_as_leaking_when_policy_says_so(self):
        # same lot, switch ON -> not paid, deducted like leaking
        settings = replace(S, damaged_policy=TREAT_AS_LEAKING)
        result = evaluate_lot(make_lot(condition="DAMAGED"), RATES, settings)
        self.assertEqual(result.status, LEAKING)
        self.assertEqual(result.amount, 0)
        self.assertEqual(result.deduction, round_rupee(D("100") * S.leak_deduction_per_kg))


# ---------------------------------------------------------------- Rule 5
class Rule5Retest(unittest.TestCase):
    """Repeated lot ID = re-test: use the latest record, log the earlier one."""

    def test_latest_record_is_used_and_earlier_is_logged(self):
        # L4: 12-Oct vs 13-Oct -> keep 13-Oct, 12-Oct goes to the log
        old = make_lot(lot_id="L4", received=date(2026, 10, 12), line_no=5)
        new = make_lot(lot_id="L4", received=date(2026, 10, 13), line_no=6)
        kept, superseded = resolve_retests([old, new])
        self.assertEqual(kept, [new])
        self.assertEqual(superseded, [old])

    def test_order_in_file_does_not_matter(self):
        # newer record written FIRST in the file -> the newer date still wins
        old = make_lot(lot_id="L4", received=date(2026, 10, 12), line_no=6)
        new = make_lot(lot_id="L4", received=date(2026, 10, 13), line_no=5)
        kept, _ = resolve_retests([new, old])
        self.assertEqual(kept, [new])

    def test_same_date_later_line_wins(self):
        # same date for both -> the later line in the file wins
        first = make_lot(lot_id="L4", line_no=5)
        second = make_lot(lot_id="L4", line_no=6)
        kept, _ = resolve_retests([first, second])
        self.assertIs(kept[0], second)


# ---------------------------------------------------------------- Rule 6
class Rule6Rounding(unittest.TestCase):
    """Round each lot to the nearest rupee (half up). Period total = sum of rounded lots."""

    def test_half_rounds_up(self):
        self.assertEqual(round_rupee(D("100.5")), D("101"))    # .5 goes up
        self.assertEqual(round_rupee(D("100.49")), D("100"))   # below .5 goes down

    def test_lot_amount_is_a_whole_rupee(self):
        # L2-style lot (blank tare -> fractional kg): amount must be rounded
        lot = make_lot(gross_kg=D("1234"), tare_kg=None, soh=S.grade_b_min_soh)
        result = evaluate_lot(lot, RATES, S)
        raw = result.net_kg * nmc_rate() * S.multipliers["B"]
        self.assertEqual(result.amount, round_rupee(raw))
        self.assertEqual(result.amount, result.amount.to_integral())

    def test_period_total_is_sum_of_rounded_lots(self):
        # This test uses ITS OWN numbers (not config.py) so the fractions are known:
        # each lot 9.6 kg x Rs 43.2 = 414.72 -> 415
        # right way:  415 + 415 = 830      wrong way: round(829.44) = 829
        own = replace(S, rates=(("NMC", date(2026, 1, 1), D("43.2")),
                                ("LFP", date(2026, 1, 1), D("43.2"))),
                      default_tare_pct=D("0.04"), period_split_day=15,
                      multipliers={"A": D("1"), "B": D("1"), "C": D("1")},
                      blank_soh_policy=GRADE_C)
        lot = dict(gross_kg=D("10"), tare_kg=None, soh=None, received=date(2026, 1, 5))
        lots = [make_lot(lot_id="X", **lot), make_lot(lot_id="Y", **lot)]
        settlements, _, _ = settle(lots, own)
        self.assertEqual(settlements[0].payable, D("830"))


# ---------------------------------------------------------------- Payment periods
class Periods(unittest.TestCase):
    """1st - split day = first period, next day - month end = second. Split day from config.py."""

    def test_split_day_is_first_period_and_next_day_is_second(self):
        split = S.period_split_day
        self.assertEqual(period_for(date(2026, 10, split), S),
                         (date(2026, 10, 1), date(2026, 10, split)))
        if split < 31:                                        # with split 31 there is no second period
            self.assertEqual(period_for(date(2026, 10, split + 1), S),
                             (date(2026, 10, split + 1), date(2026, 10, 31)))

    def test_split_31_pays_once_a_month(self):
        monthly = replace(S, period_split_day=31)
        self.assertEqual(period_for(date(2026, 10, 31), monthly), (date(2026, 10, 1), date(2026, 10, 31)))
        self.assertEqual(period_for(date(2026, 2, 20), monthly), (date(2026, 2, 1), date(2026, 2, 28)))

    def test_month_end_handles_short_months(self):
        # February 2026 has 28 days - the second period must end on the 28th
        self.assertEqual(period_for(date(2026, 2, 28), S)[1], date(2026, 2, 28))


# ---------------------------------------------------------------- Blank SoH switch
class BlankSohPolicy(unittest.TestCase):
    """Blank SoH on an OK lot: grade C, or rejected - depending on the switch."""

    def test_blank_soh_paid_grade_c_when_policy_is_grade_c(self):
        settings = replace(S, blank_soh_policy=GRADE_C)
        result = evaluate_lot(make_lot(soh=None), RATES, settings)
        self.assertEqual((result.status, result.grade), (PAID, "C"))

    def test_blank_soh_rejected_when_policy_is_reject(self):
        settings = replace(S, blank_soh_policy=REJECT)
        result = evaluate_lot(make_lot(soh=None), RATES, settings)
        self.assertEqual(result.status, REJECTED)


# ---------------------------------------------------------------- Bad settings
class ConfigChecks(unittest.TestCase):
    """A typo in config.py should stop the program with a clear message."""

    def test_bad_values_are_refused(self):
        with self.assertRaises(ValueError):
            replace(S, period_split_day=40)                      # no such day
        with self.assertRaises(ValueError):
            replace(S, grade_b_min_soh=S.grade_a_min_soh)        # B limit must be below A limit
        with self.assertRaises(ValueError):
            replace(S, damaged_policy="PAY_HALF")                # unknown policy


# ---------------------------------------------------------------- Full run, current config
class CurrentConfigRun(unittest.TestCase):
    """Run the current table with the current config.py and check the totals add up."""

    @classmethod
    def setUpClass(cls):
        # whatever table config.py points to (data/lots.csv, or a new table)
        cls.settlements, cls.results, _ = settle(load_lots(os.path.join(ROOT, S.lots_file)), S)

    def test_payable_and_carry_forward_add_up(self):
        # payable - carry forward = earned - deductions - brought forward, and neither is negative
        for s in self.settlements:
            with self.subTest(supplier=s.supplier, period=s.period_start):
                self.assertGreaterEqual(s.payable, 0)
                self.assertGreaterEqual(s.carry_forward, 0)
                self.assertEqual(s.payable - s.carry_forward,
                                 s.lot_total - s.deductions - s.brought_forward)

    def test_shortfall_moves_to_the_same_suppliers_next_period(self):
        previous = {}
        for s in self.settlements:                               # sorted by supplier, then period
            self.assertEqual(s.brought_forward, previous.get(s.supplier, D("0")))
            previous[s.supplier] = s.carry_forward

    def test_totals_match_the_lots(self):
        self.assertEqual(sum(s.lot_total for s in self.settlements),
                         sum(r.amount for r in self.results))
        self.assertEqual(sum(s.deductions for s in self.settlements),
                         sum(r.deduction for r in self.results))


# ---------------------------------------------------------------- Hand calculation (README part b)
# The question's ORIGINAL rules. Written out here on purpose, so this check
# keeps proving the README answer even after config.py is changed.
QUESTION = Settings(
    period_split_day=15,
    rates=(("NMC", date(2026, 10, 1), D("210")), ("NMC", date(2026, 10, 12), D("225")),
           ("LFP", date(2026, 10, 1), D("48")), ("LFP", date(2026, 10, 16), D("52"))),
    default_tare_pct=D("0.04"),
    grade_a_min_soh=D("80"), grade_b_min_soh=D("60"),
    multipliers={"A": D("1.6"), "B": D("1.2"), "C": D("1.0")},
    unknown_discount=D("0.10"), leak_deduction_per_kg=D("25"),
    penalised_conditions=("LEAKING",),
    damaged_policy=PAY_GRADE_C, blank_soh_policy=GRADE_C,
)


class QuestionHandCalculation(unittest.TestCase):
    """The question's table + the question's rules must match the hand calculation."""

    @classmethod
    def setUpClass(cls):
        # always the question's own table + rules, so a new table in data/ can't break this check
        settlements, _, cls.superseded = settle(load_lots(QUESTION_LOTS), QUESTION)
        # lookup by (supplier, start day): ("S3", 1) = S3 for 1-15 Oct
        cls.by_key = {(s.supplier, s.period_start.day): s for s in settlements}

    def test_s3_first_fortnight_matches_hand_calculation(self):
        # README part (b): 1,44,000 + 27,600 - 3,625 = 1,67,975
        s3 = self.by_key[("S3", 1)]
        self.assertEqual(s3.kg_by_grade, {"A": D("400"), "B": 0, "C": D("575")})
        self.assertEqual(s3.lot_total, D("171600"))
        self.assertEqual(s3.deductions, D("3625"))
        self.assertEqual(s3.payable, D("167975"))
        self.assertEqual(s3.carry_forward, 0)

    def test_all_payables(self):
        # every supplier and fortnight, same as calculation.md section 3
        expected = {
            ("S1", 1): 228480, ("S1", 16): 83200,
            ("S2", 1): 66355, ("S2", 16): 0,
            ("S3", 1): 167975,
            ("S4", 16): 6365,
            ("S5", 16): 0,
        }
        self.assertEqual({k: int(s.payable) for k, s in self.by_key.items()}, expected)

    def test_s5_carries_leak_deduction_forward(self):
        self.assertEqual(self.by_key[("S5", 16)].carry_forward, D("4800"))

    def test_old_l4_is_logged(self):
        self.assertEqual([(l.lot_id, l.received.day) for l in self.superseded], [("L4", 12)])


if __name__ == "__main__":
    unittest.main()                         # lets you also run: python tests/test_rules.py
