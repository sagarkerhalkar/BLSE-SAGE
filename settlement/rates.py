from collections import defaultdict        # dict that creates an empty list automatically for a new key
from datetime import date                   # for dates like 12-Oct-2026
from decimal import Decimal                 # exact numbers for money


class RateTable:
    """Scrap rates per chemistry, each valid from its effective date onwards.

    Example (from the rates in config.py):
        NMC: Rs 210 from 1 Oct, Rs 225 from 12 Oct
        LFP: Rs 48  from 1 Oct, Rs 52  from 16 Oct
    """

    def __init__(self):
        # Stores rates like this:
        # {"NMC": [(1-Oct, 210), (12-Oct, 225)],
        #  "LFP": [(1-Oct, 48),  (16-Oct, 52)]}
        self._rates = defaultdict(list)

    @classmethod
    def from_settings(cls, settings) -> "RateTable":
        """Build the table from the rates written in config.py."""
        table = cls()                                     # empty table
        for chemistry, start, rate in settings.rates:     # ("NMC", 12-Oct, 225) ...
            table.add(chemistry, start, rate)
        return table

    def add(self, chemistry: str, effective_from: date, rate: Decimal) -> None:
        """Add one rate, e.g. add("NMC", 12-Oct, 225)."""
        entries = self._rates[chemistry.strip().upper()]  # "nmc " -> "NMC", gets (or creates) its list
        entries.append((effective_from, rate))            # add (date, rate) to the list
        entries.sort()                                    # keep the list in date order (oldest first)

    def rate_on(self, chemistry: str, day: date) -> Decimal:
        """Rate in force on a given day = latest rate that started on or before that day.

        rate_on("NMC", 11-Oct) -> 210   (225 hasn't started yet)
        rate_on("NMC", 12-Oct) -> 225   (225 starts that day)
        rate_on("NMC", 30-Sep) -> error (no rate before 1 Oct)
        """
        chemistry = chemistry.strip().upper()             # "nmc" -> "NMC"
        # keep only the rates that had already started on this day
        in_force = [rate for start, rate in self._rates.get(chemistry, []) if start <= day]
        if not in_force:                                  # nothing started yet -> clear error
            raise ValueError(f"No {chemistry} rate in force on {day}")
        return in_force[-1]                               # list is sorted, so the last one is the latest

    def has(self, chemistry: str) -> bool:
        """True if config.py has at least one rate for this chemistry."""
        return bool(self._rates.get(chemistry.strip().upper()))
