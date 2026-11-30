import os
import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal as D

from settlement.config import DEFAULT_SETTINGS, REJECT, TREAT_AS_LEAKING
from settlement.engine import (base_rate, evaluate_lot, grade_for, net_kg,
                               period_for, resolve_retests, round_rupee, settle)
from settlement.loader import load_lots, load_rates
from settlement.models import LEAKING, PAID, REJECTED, Lot
from settlement.rates import RateTable

DATA = os.path.join(os.path.dirname(__file__), "..", "data")


def october_rates():
    rates = RateTable()
    rates.add("NMC", date(2026, 10, 1), D("210"))
    rates.add("NMC", date(2026, 10, 12), D("225"))
    rates.add("LFP", date(2026, 10, 1), D("48"))
    rates.add("LFP", date(2026, 10, 16), D("52"))
    return rates


def make_lot(**overrides):
    values = dict(lot_id="T1", received=date(2026, 10, 5), chemistry="NMC",
                  gross_kg=D("100"), tare_kg=D("0"), soh=D("90"),
                  condition="OK", supplier="S1", line_no=2)
    values.update(overrides)
    return Lot(**values)


class Rule1NetWeight(unittest.TestCase):

    def test_net_is_gross_minus_tare(self):
        self.assertEqual(net_kg(make_lot(gross_kg=D("520"), tare_kg=D("20"))), D("500"))

    def test_blank_tare_uses_four_percent_of_gross(self):
        self.assertEqual(net_kg(make_lot(gross_kg=D("1200"), tare_kg=None)), D("1152"))

    def test_zero_tare_is_not_treated_as_blank(self):
        self.assertEqual(net_kg(make_lot(gross_kg=D("1000"), tare_kg=D("0"))), D("1000"))

    def test_negative_net_is_rejected(self):
        result = evaluate_lot(make_lot(gross_kg=D("250"), tare_kg=D("260")), october_rates())
        self.assertEqual(result.status, REJECTED)
        self.assertEqual(result.amount, 0)
        self.assertEqual(result.deduction, 0)

    def test_zero_net_is_rejected(self):
        result = evaluate_lot(make_lot(gross_kg=D("50"), tare_kg=D("50")), october_rates())
        self.assertEqual(result.status, REJECTED)


class Rule2Grade(unittest.TestCase):

    def test_soh_80_and_ok_is_grade_a(self):
        self.assertEqual(grade_for(make_lot(soh=D("80"))), "A")

    def test_soh_79_99_is_grade_b(self):
        self.assertEqual(grade_for(make_lot(soh=D("79.99"))), "B")

    def test_soh_60_is_grade_b(self):
        self.assertEqual(grade_for(make_lot(soh=D("60"))), "B")

    def test_soh_below_60_is_grade_c(self):
        self.assertEqual(grade_for(make_lot(soh=D("59.99"))), "C")

    def test_high_soh_but_not_ok_is_grade_c(self):
        self.assertEqual(grade_for(make_lot(soh=D("85"), condition="SWOLLEN")), "C")

    def test_blank_soh_is_grade_c(self):
        self.assertEqual(grade_for(make_lot(soh=None)), "C")

    def test_multiplier_is_applied(self):
        # 500 kg NMC at 210, grade A -> 500 * 210 * 1.6
        lot = make_lot(gross_kg=D("520"), tare_kg=D("20"), soh=D("84"), received=date(2026, 10, 3))
        self.assertEqual(evaluate_lot(lot, october_rates()).amount, D("168000"))


class Rule3Chemistry(unittest.TestCase):

    def test_rate_changes_on_effective_date(self):
        rates = october_rates()
        self.assertEqual(base_rate("NMC", date(2026, 10, 11), rates), D("210"))
        self.assertEqual(base_rate("NMC", date(2026, 10, 12), rates), D("225"))
        self.assertEqual(base_rate("LFP", date(2026, 10, 15), rates), D("48"))
        self.assertEqual(base_rate("LFP", date(2026, 10, 16), rates), D("52"))

    def test_mixed_uses_lower_rate(self):
        self.assertEqual(base_rate("MIXED", date(2026, 10, 12), october_rates()), D("48"))

    def test_unknown_is_lfp_less_ten_percent(self):
        self.assertEqual(base_rate("unknown", date(2026, 10, 16), october_rates()), D("46.8"))

    def test_chemistry_is_case_insensitive(self):
        self.assertEqual(base_rate("nmc", date(2026, 10, 20), october_rates()), D("225"))

    def test_no_rate_in_force_raises(self):
        with self.assertRaises(ValueError):
            base_rate("NMC", date(2026, 9, 30), october_rates())


class Rule4Leaking(unittest.TestCase):

    def test_leaking_lot_is_not_paid_and_deducted(self):
        lot = make_lot(gross_kg=D("150"), tare_kg=D("5"), condition="LEAKING", soh=None)
        result = evaluate_lot(lot, october_rates())
        self.assertEqual(result.status, LEAKING)
        self.assertEqual(result.amount, 0)
        self.assertEqual(result.deduction, D("3625"))

    def test_payable_never_below_zero_and_shortfall_carries_forward(self):
        lots = [
            make_lot(lot_id="A", gross_kg=D("200"), tare_kg=D("8"), condition="LEAKING",
                     received=date(2026, 10, 22), soh=None, supplier="S5"),
        ]
        settlements, _, _ = settle(lots, october_rates())
        self.assertEqual(settlements[0].payable, 0)
        self.assertEqual(settlements[0].carry_forward, D("4800"))

    def test_carry_forward_is_taken_from_next_period(self):
        lots = [
            make_lot(lot_id="A", gross_kg=D("200"), tare_kg=D("0"), condition="LEAKING",
                     received=date(2026, 10, 5), soh=None),           # 5,000 deduction
            make_lot(lot_id="B", gross_kg=D("100"), tare_kg=D("0"), soh=D("90"),
                     received=date(2026, 10, 20)),                     # 100*225*1.6 = 36,000
        ]
        first, second = settle(lots, october_rates())[0]
        self.assertEqual(first.carry_forward, D("5000"))
        self.assertEqual(second.brought_forward, D("5000"))
        self.assertEqual(second.payable, D("31000"))
        self.assertEqual(second.carry_forward, 0)

    def test_damaged_is_paid_as_grade_c_by_default(self):
        lot = make_lot(chemistry="unknown", gross_kg=D("140"), tare_kg=D("4"), soh=None,
                       condition="DAMAGED", received=date(2026, 10, 16))
        result = evaluate_lot(lot, october_rates())
        self.assertEqual(result.status, PAID)
        self.assertEqual(result.grade, "C")
        self.assertEqual(result.amount, D("6365"))

    def test_damaged_can_be_treated_as_leaking(self):
        settings = replace(DEFAULT_SETTINGS, damaged_policy=TREAT_AS_LEAKING)
        lot = make_lot(chemistry="unknown", gross_kg=D("140"), tare_kg=D("4"), soh=None,
                       condition="DAMAGED", received=date(2026, 10, 16))
        result = evaluate_lot(lot, october_rates(), settings)
        self.assertEqual(result.status, LEAKING)
        self.assertEqual(result.amount, 0)
        self.assertEqual(result.deduction, D("3400"))


class Rule5Retest(unittest.TestCase):

    def test_latest_record_is_used_and_earlier_is_logged(self):
        old = make_lot(lot_id="L4", received=date(2026, 10, 12), soh=D("79.99"), line_no=5)
        new = make_lot(lot_id="L4", received=date(2026, 10, 13), soh=D("81"), line_no=6)
        kept, superseded = resolve_retests([old, new])
        self.assertEqual(kept, [new])
        self.assertEqual(superseded, [old])

    def test_order_in_file_does_not_matter(self):
        old = make_lot(lot_id="L4", received=date(2026, 10, 12), line_no=6)
        new = make_lot(lot_id="L4", received=date(2026, 10, 13), line_no=5)
        kept, _ = resolve_retests([new, old])
        self.assertEqual(kept, [new])

    def test_same_date_later_line_wins(self):
        first = make_lot(lot_id="L4", soh=D("70"), line_no=5)
        second = make_lot(lot_id="L4", soh=D("85"), line_no=6)
        kept, _ = resolve_retests([first, second])
        self.assertEqual(kept, [second])


class Rule6Rounding(unittest.TestCase):

    def test_half_rounds_up(self):
        self.assertEqual(round_rupee(D("100.5")), D("101"))
        self.assertEqual(round_rupee(D("100.49")), D("100"))

    def test_lot_amount_is_rounded(self):
        # 1152 * 48 * 1.2 = 66,355.2
        lot = make_lot(chemistry="LFP", gross_kg=D("1200"), tare_kg=None, soh=D("71.5"))
        self.assertEqual(evaluate_lot(lot, october_rates()).amount, D("66355"))

    def test_period_total_is_sum_of_rounded_lots(self):
        # each lot: 9.6 kg * 43.2 = 414.72 -> 415, so total 830 (not round(829.44) = 829)
        lot = dict(chemistry="unknown", gross_kg=D("10"), tare_kg=None, soh=None)
        lots = [make_lot(lot_id="X", **lot), make_lot(lot_id="Y", **lot)]
        settlements, _, _ = settle(lots, october_rates())
        self.assertEqual(settlements[0].payable, D("830"))


class Periods(unittest.TestCase):

    def test_fifteenth_is_first_period_and_sixteenth_is_second(self):
        self.assertEqual(period_for(date(2026, 10, 15)), (date(2026, 10, 1), date(2026, 10, 15)))
        self.assertEqual(period_for(date(2026, 10, 16)), (date(2026, 10, 16), date(2026, 10, 31)))

    def test_month_end_handles_short_months(self):
        self.assertEqual(period_for(date(2026, 2, 20))[1], date(2026, 2, 28))


class BlankSohPolicy(unittest.TestCase):

    def test_blank_soh_ok_lot_paid_grade_c_by_default(self):
        lot = make_lot(chemistry="MIXED", gross_kg=D("600"), tare_kg=D("25"), soh=None,
                       received=date(2026, 10, 12))
        self.assertEqual(evaluate_lot(lot, october_rates()).amount, D("27600"))

    def test_blank_soh_ok_lot_can_be_rejected(self):
        settings = replace(DEFAULT_SETTINGS, blank_soh_policy=REJECT)
        lot = make_lot(soh=None)
        self.assertEqual(evaluate_lot(lot, october_rates(), settings).status, REJECTED)


class OctoberData(unittest.TestCase):
    """End-to-end check against the hand calculation in calculation.md."""

    @classmethod
    def setUpClass(cls):
        lots = load_lots(os.path.join(DATA, "lots.csv"))
        rates = load_rates(os.path.join(DATA, "rates.csv"))
        settlements, cls.results, cls.superseded = settle(lots, rates)
        cls.by_key = {(s.supplier, s.period_start.day): s for s in settlements}

    def test_s3_first_fortnight_matches_hand_calculation(self):
        s3 = self.by_key[("S3", 1)]
        self.assertEqual(s3.kg_by_grade, {"A": D("400"), "B": 0, "C": D("575")})
        self.assertEqual(s3.lot_total, D("171600"))
        self.assertEqual(s3.deductions, D("3625"))
        self.assertEqual(s3.payable, D("167975"))
        self.assertEqual(s3.carry_forward, 0)

    def test_all_payables(self):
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
    unittest.main()
