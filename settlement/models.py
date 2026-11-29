from dataclasses import dataclass, field   # dataclass = quick way to make a "form" class
from datetime import date                   # for dates like 13-Oct-2026
from decimal import Decimal                 # exact numbers for money and kg (no float errors)
from typing import Dict, Optional           # Optional = value may be missing (None)

# The 4 possible results for a lot
PAID = "PAID"                # normal lot, supplier gets money
LEAKING = "LEAKING"          # not paid, Rs 25/kg deducted (rule 4)
REJECTED = "REJECTED"        # net kg <= 0, ignored (rule 1)
SUPERSEDED = "SUPERSEDED"    # older record of a re-tested lot, ignored (rule 5)


@dataclass(frozen=True)                    # frozen = input can't be changed by mistake
class Lot:
    """One row of lots.csv - the delivery slip."""
    lot_id: str                            # "L4"
    received: date                         # 13-Oct-2026
    chemistry: str                         # "NMC", "LFP", "MIXED", "unknown"
    gross_kg: Decimal                      # 410
    tare_kg: Optional[Decimal]             # 10, or None if blank (then 4% of gross is used)
    soh: Optional[Decimal]                 # 81, or None if blank (then grade C)
    condition: str                         # "OK", "SWOLLEN", "DAMAGED", "LEAKING"
    supplier: str                          # "S3"
    line_no: int = 0                       # row number in the CSV, breaks ties in rule 5


@dataclass
class LotResult:
    """What we decided for one lot - the checker's report."""
    lot: Lot                               # which lot this is about
    status: str                            # PAID / LEAKING / REJECTED
    net_kg: Decimal                        # 400
    grade: Optional[str] = None            # "A", or None if not paid
    rate: Optional[Decimal] = None         # 225, or None if not paid
    amount: Decimal = Decimal("0")         # 144000
    deduction: Decimal = Decimal("0")      # 0 (3625 for a leaking lot like L6)
    note: str = ""                         # extra reason, e.g. "no SoH reading"


@dataclass
class PeriodSettlement:
    """Final total for one supplier in one fortnight - the payment statement."""
    supplier: str                          # "S3"
    period_start: date                     # 01-Oct-2026
    period_end: date                       # 15-Oct-2026
    kg_by_grade: Dict[str, Decimal] = field(default_factory=dict)
                                           # {"A": 400, "B": 0, "C": 575}
                                           # default_factory = each statement gets its own new dict
    leaking_kg: Decimal = Decimal("0")     # 145
    lot_total: Decimal = Decimal("0")      # 171600 (sum of rounded lot amounts)
    deductions: Decimal = Decimal("0")     # 3625
    brought_forward: Decimal = Decimal("0")  # 0 (shortfall from the previous fortnight)
    payable: Decimal = Decimal("0")        # 167975 (never below 0)
    carry_forward: Decimal = Decimal("0")  # 0 (shortfall moved to the next fortnight)
