import calendar
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Tuple

from .config import DEFAULT_SETTINGS, REJECT, TREAT_AS_LEAKING, Settings
from .models import LEAKING, PAID, REJECTED, Lot, LotResult, PeriodSettlement
from .rates import RateTable

ZERO = Decimal("0")


def round_rupee(value: Decimal) -> Decimal:
    """Rule 6: nearest rupee, .5 goes up."""
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def period_for(day: date) -> Tuple[date, date]:
    """Fortnight a date falls in: 1st-15th or 16th-month end."""
    if day.day <= 15:
        return day.replace(day=1), day.replace(day=15)
    last = calendar.monthrange(day.year, day.month)[1]
    return day.replace(day=16), day.replace(day=last)


def resolve_retests(lots: List[Lot]) -> Tuple[List[Lot], List[Lot]]:
    """Rule 5: keep the latest record per lot ID.

    Returns (kept, superseded). Same date -> the later line in the file wins.
    """
    latest = {}
    for lot in lots:
        current = latest.get(lot.lot_id)
        if current is None or (lot.received, lot.line_no) >= (current.received, current.line_no):
            latest[lot.lot_id] = lot

    kept = [lot for lot in lots if latest[lot.lot_id] is lot]
    superseded = [lot for lot in lots if latest[lot.lot_id] is not lot]
    return kept, superseded


def net_kg(lot: Lot, settings: Settings = DEFAULT_SETTINGS) -> Decimal:
    """Rule 1: gross - tare, with tare = 4% of gross when blank (0 is a real tare)."""
    tare = lot.tare_kg if lot.tare_kg is not None else lot.gross_kg * settings.default_tare_pct
    return lot.gross_kg - tare


def grade_for(lot: Lot, settings: Settings = DEFAULT_SETTINGS) -> str:
    """Rule 2. Anything not OK, or with no SoH, is grade C."""
    if lot.condition.strip().upper() != "OK" or lot.soh is None:
        return "C"
    if lot.soh >= settings.grade_a_min_soh:
        return "A"
    if lot.soh >= settings.grade_b_min_soh:
        return "B"
    return "C"


def base_rate(chemistry: str, day: date, rates: RateTable,
              settings: Settings = DEFAULT_SETTINGS) -> Decimal:
    """Rule 3: rate per kg before the grade multiplier."""
    chem = chemistry.strip().upper()
    if chem == "NMC":
        return rates.rate_on("NMC", day)
    if chem == "LFP":
        return rates.rate_on("LFP", day)
    if chem == "MIXED":
        return min(rates.rate_on("NMC", day), rates.rate_on("LFP", day))
    # anything else counts as unknown chemistry
    return rates.rate_on("LFP", day) * (1 - settings.unknown_discount)


def evaluate_lot(lot: Lot, rates: RateTable,
                 settings: Settings = DEFAULT_SETTINGS) -> LotResult:
    net = net_kg(lot, settings)
    if net <= 0:
        return LotResult(lot, REJECTED, net, note="net weight is zero or negative")

    condition = lot.condition.strip().upper()
    leaking = condition == "LEAKING" or (
        condition == "DAMAGED" and settings.damaged_policy == TREAT_AS_LEAKING
    )
    if leaking:
        deduction = round_rupee(net * settings.leak_deduction_per_kg)
        note = "damaged, treated as leaking" if condition == "DAMAGED" else ""
        return LotResult(lot, LEAKING, net, deduction=deduction, note=note)

    # A missing SoH only matters when the lot is OK - otherwise it's grade C anyway.
    if lot.soh is None and condition == "OK" and settings.blank_soh_policy == REJECT:
        return LotResult(lot, REJECTED, net, note="no SoH reading")

    grade = grade_for(lot, settings)
    rate = base_rate(lot.chemistry, lot.received, rates, settings)
    amount = round_rupee(net * rate * settings.multipliers[grade])
    return LotResult(lot, PAID, net, grade=grade, rate=rate, amount=amount)


def settle(lots: List[Lot], rates: RateTable, settings: Settings = DEFAULT_SETTINGS):
    """Run every rule and build one settlement per supplier per fortnight.

    Returns (settlements, lot_results, superseded_lots).
    """
    kept, superseded = resolve_retests(lots)
    results = [evaluate_lot(lot, rates, settings) for lot in kept]

    by_supplier = defaultdict(lambda: defaultdict(list))
    for result in results:
        start, _ = period_for(result.lot.received)
        by_supplier[result.lot.supplier][start].append(result)

    settlements = []
    for supplier in sorted(by_supplier):
        carry = ZERO
        for start in sorted(by_supplier[supplier]):
            period_results = by_supplier[supplier][start]
            s = PeriodSettlement(supplier, start, period_for(start)[1],
                                 kg_by_grade={"A": ZERO, "B": ZERO, "C": ZERO})
            for r in period_results:
                if r.status == PAID:
                    s.kg_by_grade[r.grade] += r.net_kg
                elif r.status == LEAKING:
                    s.leaking_kg += r.net_kg
                s.lot_total += r.amount
                s.deductions += r.deduction

            # Rule 4: payable never goes below zero, the shortfall moves on.
            s.brought_forward = carry
            owed = s.lot_total - s.deductions - carry
            s.payable = max(owed, ZERO)
            s.carry_forward = max(-owed, ZERO)
            carry = s.carry_forward
            settlements.append(s)

    return settlements, results, superseded
