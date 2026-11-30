import csv                                  # built-in tool to read CSV files
from datetime import date, datetime         # date = just a date, datetime = used to convert text to date
from decimal import Decimal                 # exact numbers for money and kg
from typing import List, Optional           # List = returns a list, Optional = value may be None (blank)

from .models import Lot                     # the "form" each CSV row is filled into

# Rates are no longer read from a file - they live in config.py with all the other rules.


def parse_date(text: str) -> date:
    """Turn text into a date. Accepts '13-Oct-26' and '2026-10-13'."""
    text = text.strip()                                  # remove spaces: " 13-Oct-26 " -> "13-Oct-26"
    for fmt in ("%d-%b-%y", "%Y-%m-%d"):                 # try both formats one by one
        try:
            return datetime.strptime(text, fmt).date()   # fits this format -> return the date
        except ValueError:
            pass                                         # doesn't fit -> try the next format
    raise ValueError(f"Unrecognised date: {text!r}")     # neither format fits -> clear error


def _optional_decimal(value: Optional[str]) -> Optional[Decimal]:
    """Text to number, but a blank cell becomes None.

    "20" -> 20      (tare is 20 kg)
    ""   -> None    (tare not given, L2 -> 4% rule applies later)
    "0"  -> 0       (tare really is 0, L10 -> no 4% rule)
    """
    value = (value or "").strip()                        # None -> "" so .strip() doesn't crash
    return Decimal(value) if value else None             # something written -> number, blank -> None


def load_lots(path: str) -> List[Lot]:
    """Read lots.csv and return one Lot per row."""
    lots = []                                            # empty list, we add lots to it
    with open(path, newline="", encoding="utf-8") as f:  # 'with' closes the file automatically
        # DictReader gives each row as {"lot": "L4", "received": "13-Oct-26", ...}
        # enumerate(start=2) gives the line number - line 1 is the header, data starts on line 2
        for line_no, row in enumerate(csv.DictReader(f), start=2):
            lots.append(Lot(
                lot_id=row["lot"].strip(),                   # "L4"
                received=parse_date(row["received"]),        # "13-Oct-26" -> 2026-10-13
                chemistry=row["chemistry"],                  # kept as is, engine cleans it ("nmc" -> "NMC")
                gross_kg=Decimal(row["gross_kg"].strip()),   # "410" -> 410 (always filled)
                tare_kg=_optional_decimal(row["tare_kg"]),   # "10" -> 10, blank -> None
                soh=_optional_decimal(row["soh_pct"]),       # "81" -> 81, blank -> None
                condition=row["condition"],                  # "OK", "LEAKING", ...
                supplier=row["supplier"].strip(),            # "S3"
                line_no=line_no,                             # used to break ties in rule 5
            ))
    return lots                                          # all filled Lot forms
