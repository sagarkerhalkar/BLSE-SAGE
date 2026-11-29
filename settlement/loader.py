import csv
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from .models import Lot
from .rates import RateTable


def parse_date(text: str) -> date:
    text = text.strip()
    for fmt in ("%d-%b-%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognised date: {text!r}")


def _optional_decimal(value: Optional[str]) -> Optional[Decimal]:
    value = (value or "").strip()
    return Decimal(value) if value else None


def load_lots(path: str) -> List[Lot]:
    lots = []
    with open(path, newline="", encoding="utf-8") as f:
        # line 1 is the header, so data starts on line 2
        for line_no, row in enumerate(csv.DictReader(f), start=2):
            lots.append(Lot(
                lot_id=row["lot"].strip(),
                received=parse_date(row["received"]),
                chemistry=row["chemistry"],
                gross_kg=Decimal(row["gross_kg"].strip()),
                tare_kg=_optional_decimal(row["tare_kg"]),
                soh=_optional_decimal(row["soh_pct"]),
                condition=row["condition"],
                supplier=row["supplier"].strip(),
                line_no=line_no,
            ))
    return lots


def load_rates(path: str) -> RateTable:
    table = RateTable()
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            table.add(
                row["chemistry"],
                parse_date(row["effective_from"]),
                Decimal(row["rate_inr_per_kg"].strip()),
            )
    return table
