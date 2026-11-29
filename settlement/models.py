from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, Optional

PAID = "PAID"
LEAKING = "LEAKING"
REJECTED = "REJECTED"
SUPERSEDED = "SUPERSEDED"


@dataclass(frozen=True)
class Lot:
    lot_id: str
    received: date
    chemistry: str
    gross_kg: Decimal
    tare_kg: Optional[Decimal]
    soh: Optional[Decimal]
    condition: str
    supplier: str
    line_no: int = 0  # position in the input file, used to break ties


@dataclass
class LotResult:
    lot: Lot
    status: str
    net_kg: Decimal
    grade: Optional[str] = None
    rate: Optional[Decimal] = None
    amount: Decimal = Decimal("0")
    deduction: Decimal = Decimal("0")
    note: str = ""


@dataclass
class PeriodSettlement:
    supplier: str
    period_start: date
    period_end: date
    kg_by_grade: Dict[str, Decimal] = field(default_factory=dict)
    leaking_kg: Decimal = Decimal("0")
    lot_total: Decimal = Decimal("0")
    deductions: Decimal = Decimal("0")
    brought_forward: Decimal = Decimal("0")
    payable: Decimal = Decimal("0")
    carry_forward: Decimal = Decimal("0")
