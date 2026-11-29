from dataclasses import dataclass, field   # quick way to make a settings class
from decimal import Decimal                 # exact numbers (no float errors like 0.30000000000000004)

# Choices for the two points the rules don't cover
PAY_GRADE_C = "PAY_GRADE_C"            # DAMAGED lot is paid at grade C
TREAT_AS_LEAKING = "TREAT_AS_LEAKING"  # DAMAGED lot is handled like LEAKING not paid, Rs 25/kg deducted
GRADE_C = "GRADE_C"                    # blank SoH  grade C default
REJECT = "REJECT"                      # blank SoH lot rejected


@dataclass(frozen=True)                # frozen settings can't be changed by mistake while running
class Settings:
    """All the numbers from the rules, in one place."""
    default_tare_pct: Decimal = Decimal("0.04")      # rule 1: blank tare = 4% 
    grade_a_min_soh: Decimal = Decimal("80")         # rule 2: SoH >= 80 grade A
    grade_b_min_soh: Decimal = Decimal("60")         # rule 2: SoH >= 60  grade B so 79.99 is B
    multipliers: dict = field(default_factory=lambda: {
        "A": Decimal("1.6"),                         # rule 2: grade A pays 1.6 x rate
        "B": Decimal("1.2"),                         # rule 2: grade B pays 1.2 x rate
        "C": Decimal("1.0"),                         # rule 2: grade C pays 1.0 x rate
    })                                               # default_factory = each Settings gets its own new dict
    unknown_discount: Decimal = Decimal("0.10")      # rule 3: unknown chemistry =LFP rate less 10%
    leak_deduction_per_kg: Decimal = Decimal("25")   # rule 4: Rs 25 per net kg for a leaking lot

    # Not in the rules - see understanding.md, points 3 and 16
    damaged_policy: str = PAY_GRADE_C                # or TREAT_AS_LEAKING  python main.py --damaged-as-leaking
    blank_soh_policy: str = GRADE_C                  # or REJECT            python main.py --reject-blank-soh


DEFAULT_SETTINGS = Settings()          # one ready-made copy with all the defaults, used everywhere
