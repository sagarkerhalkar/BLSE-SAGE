import calendar                                 # to find the last day of a month (28/30/31)
from collections import defaultdict             # dict that creates an empty value for a new key
from datetime import date                       # for dates like 13-Oct-2026
from decimal import ROUND_HALF_UP, Decimal      # exact numbers + "half up" rounding for rule 6
from typing import List, Tuple                  # type hints: List = list, Tuple = pair of values

from .config import DEFAULT_SETTINGS, REJECT, TREAT_AS_LEAKING, Settings   # the rule numbers + switches
from .models import LEAKING, PAID, REJECTED, Lot, LotResult, PeriodSettlement  # the forms + statuses
from .rates import RateTable                    # rate lookup by date

ZERO = Decimal("0")                             # used many times, so named once


def round_rupee(value: Decimal) -> Decimal:
    """Rule 6: nearest rupee, .5 goes up.  66355.2 -> 66355,  6364.8 -> 6365,  100.5 -> 101"""
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)   # "1" = round to whole number


def period_for(day: date, settings: Settings = DEFAULT_SETTINGS) -> Tuple[date, date]:
    """Payment period a date falls in: 1st-split day, or the day after-month end.

    With split day 15:  15-Oct -> (1-Oct, 15-Oct)   16-Oct -> (16-Oct, 31-Oct)   20-Feb -> (16-Feb, 28-Feb)
    """
    split = settings.period_split_day                           # 15, from config.py
    last = calendar.monthrange(day.year, day.month)[1]          # last day of this month (31 for Oct)
    if day.day <= split or split >= last:                       # day 1 to 15 -> first period
        return day.replace(day=1), day.replace(day=min(split, last))   # (split 31 -> whole month)
    return day.replace(day=split + 1), day.replace(day=last)    # day 16 to month end -> second period


def resolve_retests(lots: List[Lot]) -> Tuple[List[Lot], List[Lot]]:
    """Rule 5: keep the latest record per lot ID.

    Returns (kept, superseded). Same date -> the later line in the file wins.
    Example: L4 on 12-Oct and L4 on 13-Oct -> keep 13-Oct, 12-Oct goes to superseded (the log).
    """
    latest = {}                                                 # lot_id -> latest Lot seen so far
    for lot in lots:
        current = latest.get(lot.lot_id)                        # the one we already have (or None)
        # newer date wins; if same date, the later line in the file wins
        if current is None or (lot.received, lot.line_no) >= (current.received, current.line_no):
            latest[lot.lot_id] = lot

    kept = [lot for lot in lots if latest[lot.lot_id] is lot]          # the winners
    superseded = [lot for lot in lots if latest[lot.lot_id] is not lot]  # older records, only logged
    return kept, superseded


def net_kg(lot: Lot, settings: Settings = DEFAULT_SETTINGS) -> Decimal:
    """Rule 1: gross - tare, with tare = 4% of gross when blank (0 is a real tare).

    L1: 520 - 20 = 500     L2: 1200 - 48 (4%) = 1152     L10: 1000 - 0 = 1000
    """
    # blank tare (None) -> 4% of gross;  any written value (even 0) -> use it as is
    tare = lot.tare_kg if lot.tare_kg is not None else lot.gross_kg * settings.default_tare_pct
    return lot.gross_kg - tare


def grade_for(lot: Lot, settings: Settings = DEFAULT_SETTINGS) -> str:
    """Rule 2. Anything not OK, or with no SoH, is grade C."""
    if lot.condition.strip().upper() != "OK" or lot.soh is None:   # SWOLLEN/DAMAGED or blank SoH
        return "C"
    if lot.soh >= settings.grade_a_min_soh:                       # 80 or more -> A  (L4: 81)
        return "A"
    if lot.soh >= settings.grade_b_min_soh:                       # 60 to 79.99 -> B (L2: 71.5)
        return "B"
    return "C"                                                    # below 60 -> C


def base_rate(chemistry: str, day: date, rates: RateTable,
              settings: Settings = DEFAULT_SETTINGS) -> Decimal:
    """Rule 3: rate per kg before the grade multiplier."""
    chem = chemistry.strip().upper()                              # "nmc" -> "NMC"
    if rates.has(chem):                                           # NMC, LFP, or any chemistry with
        return rates.rate_on(chem, day)                           # its own rate in config.py (13-Oct NMC -> 225)
    if chem == "MIXED":
        return min(rates.rate_on("NMC", day), rates.rate_on("LFP", day))   # lower of the two: min(225, 48) = 48
    # anything else counts as unknown chemistry -> LFP less 10%:  52 x 0.9 = 46.8
    return rates.rate_on("LFP", day) * (1 - settings.unknown_discount)


def evaluate_lot(lot: Lot, rates: RateTable,
                 settings: Settings = DEFAULT_SETTINGS) -> LotResult:
    """Decide one lot: REJECTED, LEAKING or PAID - and how much."""
    net = net_kg(lot, settings)                                   # rule 1
    if net <= 0:                                                  # L8: 250 - 260 = -10 -> rejected
        return LotResult(lot, REJECTED, net, note="net weight is zero or negative")

    condition = lot.condition.strip().upper()                     # "leaking " -> "LEAKING"
    penalised = {c.strip().upper() for c in settings.penalised_conditions}   # {"LEAKING"} from config.py
    leaking = condition in penalised or (                         # LEAKING (and any other listed condition),
        condition == "DAMAGED" and settings.damaged_policy == TREAT_AS_LEAKING   # DAMAGED only if switch is on
    )
    if leaking:                                                   # rule 4: not paid, Rs 25/kg deducted
        deduction = round_rupee(net * settings.leak_deduction_per_kg)   # L6: 145 x 25 = 3625
        note = "" if condition == "LEAKING" else f"{condition.lower()}, treated as leaking"
        return LotResult(lot, LEAKING, net, deduction=deduction, note=note)

    # A missing SoH only matters when the lot is OK - otherwise it's grade C anyway.
    if lot.soh is None and condition == "OK" and settings.blank_soh_policy == REJECT:
        return LotResult(lot, REJECTED, net, note="no SoH reading")   # only if switch is on

    grade = grade_for(lot, settings)                              # rule 2: A / B / C
    try:
        rate = base_rate(lot.chemistry, lot.received, rates, settings)   # rule 3: Rs per kg on that date
    except ValueError as error:                                   # no rate in config.py for that date:
        return LotResult(lot, REJECTED, net, note=str(error))     # log it, don't stop the whole run
    amount = round_rupee(net * rate * settings.multipliers[grade])   # rule 6: L4 = 400 x 225 x 1.6 = 144000
    return LotResult(lot, PAID, net, grade=grade, rate=rate, amount=amount)


def settle(lots: List[Lot], settings: Settings = DEFAULT_SETTINGS):
    """Run every rule and build one settlement per supplier per period.

    Everything (rates, dates, limits) comes from `settings`, i.e. config.py.
    Returns (settlements, lot_results, superseded_lots).
    """
    rates = RateTable.from_settings(settings)                     # step 0: rates from config.py
    kept, superseded = resolve_retests(lots)                      # step 1: rule 5, drop old re-tests
    results = [evaluate_lot(lot, rates, settings) for lot in kept]   # step 2: decide every lot

    # step 3: group results -> by_supplier["S3"][1-Oct] = [L4 result, L5 result, L6 result]
    by_supplier = defaultdict(lambda: defaultdict(list))
    for result in results:
        start, _ = period_for(result.lot.received, settings)      # which period (start date)
        by_supplier[result.lot.supplier][start].append(result)

    # step 4: add up each supplier's fortnights, oldest first, carrying any shortfall forward
    settlements = []
    for supplier in sorted(by_supplier):                          # S1, S2, S3 ...
        carry = ZERO                                              # each supplier starts with no shortfall
        for start in sorted(by_supplier[supplier]):               # 1-Oct, then 16-Oct
            period_results = by_supplier[supplier][start]
            s = PeriodSettlement(supplier, start, period_for(start, settings)[1],
                                 kg_by_grade={"A": ZERO, "B": ZERO, "C": ZERO})
            for r in period_results:
                if r.status == PAID:
                    s.kg_by_grade[r.grade] += r.net_kg            # net kg by grade (paid lots only)
                elif r.status == LEAKING:
                    s.leaking_kg += r.net_kg                      # leaking kg shown separately
                s.lot_total += r.amount                           # rule 6: sum of already-rounded lots
                s.deductions += r.deduction                       # rule 4: leak deductions

            # Rule 4: payable never goes below zero, the shortfall moves on.
            s.brought_forward = carry                             # shortfall from the previous fortnight
            owed = s.lot_total - s.deductions - carry             # S3: 171600 - 3625 - 0 = 167975
            s.payable = max(owed, ZERO)                           # negative -> 0   (S5: max(-4800, 0) = 0)
            s.carry_forward = max(-owed, ZERO)                    # the rest moves on (S5: 4800)
            carry = s.carry_forward                               # pass it to this supplier's next fortnight
            settlements.append(s)

    return settlements, results, superseded
