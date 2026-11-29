from collections import defaultdict
from datetime import date
from decimal import Decimal


class RateTable:
    """Scrap rates per chemistry, each valid from its effective date onwards."""

    def __init__(self):
        self._rates = defaultdict(list)

    def add(self, chemistry: str, effective_from: date, rate: Decimal) -> None:
        entries = self._rates[chemistry.strip().upper()]
        entries.append((effective_from, rate))
        entries.sort()

    def rate_on(self, chemistry: str, day: date) -> Decimal:
        """Latest rate whose effective date is on or before `day`."""
        in_force = [rate for start, rate in self._rates[chemistry] if start <= day]
        if not in_force:
            raise ValueError(f"No {chemistry} rate in force on {day}")
        return in_force[-1]
