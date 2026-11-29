from dataclasses import dataclass, field
from decimal import Decimal

# Policy values for the two points the rules don't cover.
PAY_GRADE_C = "PAY_GRADE_C"
TREAT_AS_LEAKING = "TREAT_AS_LEAKING"
GRADE_C = "GRADE_C"
REJECT = "REJECT"


@dataclass(frozen=True)
class Settings:
    default_tare_pct: Decimal = Decimal("0.04")          # rule 1
    grade_a_min_soh: Decimal = Decimal("80")             # rule 2
    grade_b_min_soh: Decimal = Decimal("60")             # rule 2
    multipliers: dict = field(default_factory=lambda: {
        "A": Decimal("1.6"),
        "B": Decimal("1.2"),
        "C": Decimal("1.0"),
    })
    unknown_discount: Decimal = Decimal("0.10")          # rule 3
    leak_deduction_per_kg: Decimal = Decimal("25")       # rule 4

    # Not in the rules - see understanding.md, points 3 and 16.
    damaged_policy: str = PAY_GRADE_C        # or TREAT_AS_LEAKING
    blank_soh_policy: str = GRADE_C          # or REJECT


DEFAULT_SETTINGS = Settings()
