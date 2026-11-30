from dataclasses import dataclass, field   # dataclass = quick way to make a "settings" class
from datetime import date                   # for rate start dates
from decimal import Decimal                 # exact numbers (no float errors like 0.30000000000000004)

# =============================================================================
#  Change a value in Settings below -> the whole program uses the new value.
#  The rule tests read these values too, so they follow the change automatically.
#  Only the lots themselves live outside this file (data/lots.csv).
# =============================================================================

# Choices for the two points the rules don't cover
PAY_GRADE_C = "PAY_GRADE_C"            # DAMAGED lot is paid at grade C (default, rules as written)
TREAT_AS_LEAKING = "TREAT_AS_LEAKING"  # DAMAGED lot is handled like LEAKING (not paid, deducted)
GRADE_C = "GRADE_C"                    # blank SoH  grade C (default)
REJECT = "REJECT"                      # blank SoH  lot rejected


@dataclass(frozen=True)                # frozen settings can't be changed by mistake while running
class Settings:
    """All the rules and numbers, in one place."""

    # --- Input file -----------------------------------------------------------
    lots_file: str = "data/lots.csv"                 # the lots table to settle new table? put its path here

    # --- Payment periods ------------------------------------------------------
    period_split_day: int = 15                       # 15  pay for 1-15 and 16-month end
                                                     # 31  pay once a month (whole month)

    # --- Scrap rates (Rs per kg): (chemistry, valid from, rate) ----------------
    # Add a new line for a new rate. The latest one on or before the lot's date is used.
    rates: tuple = (
        ("NMC", date(2026, 10, 1),  Decimal("210")),
        ("NMC", date(2026, 10, 12), Decimal("225")),
        ("LFP", date(2026, 10, 1),  Decimal("48")),
        ("LFP", date(2026, 10, 16), Decimal("52")),
    )

    # --- Rule 1: net weight ---------------------------------------------------
    default_tare_pct: Decimal = Decimal("0.04")      # blank tare = 4% of gross

    # --- Rule 2: grades -------------------------------------------------------
    grade_a_min_soh: Decimal = Decimal("80")         # SoH >= 80 and OK -> grade A
    grade_b_min_soh: Decimal = Decimal("60")         # SoH >= 60 and OK -> grade B (so 79.99 is B)
    multipliers: dict = field(default_factory=lambda: {
        "A": Decimal("1.6"),                         # grade A pays 1.6 x rate
        "B": Decimal("1.2"),                         # grade B pays 1.2 x rate
        "C": Decimal("1.0"),                         # grade C pays 1.0 x rate
    })                                               # default_factory = each Settings gets its own new dict

    # --- Rule 3: special chemistry --------------------------------------------
    unknown_discount: Decimal = Decimal("0.10")      # unknown chemistry = LFP rate less 10%

    # --- Rule 4: leaking lots -------------------------------------------------
    leak_deduction_per_kg: Decimal = Decimal("25")   # Rs 25 per net kg
    penalised_conditions: tuple = ("LEAKING",)       # conditions that are not paid and deducted
                                                     # e.g. ("LEAKING", "SWOLLEN") to penalise swollen too

    # --- Not in the rules (see understanding.md, points 3 and 16) --------------
    damaged_policy: str = PAY_GRADE_C                # or TREAT_AS_LEAKING  (python main.py --damaged-as-leaking)
    blank_soh_policy: str = GRADE_C                  # or REJECT            (python main.py --reject-blank-soh)

    def __post_init__(self):
        """Stop early with a clear message if a value is typed wrongly."""
        if not 1 <= self.period_split_day <= 31:
            raise ValueError("period_split_day must be between 1 and 31")
        if self.grade_b_min_soh >= self.grade_a_min_soh:
            raise ValueError("grade_b_min_soh must be lower than grade_a_min_soh")
        if set(self.multipliers) != {"A", "B", "C"}:
            raise ValueError("multipliers must have exactly A, B and C")
        chemistries = {chem.strip().upper() for chem, _, _ in self.rates}
        if not {"NMC", "LFP"} <= chemistries:
            raise ValueError("rates must include at least one NMC and one LFP rate")
        if self.damaged_policy not in (PAY_GRADE_C, TREAT_AS_LEAKING):
            raise ValueError(f"unknown damaged_policy: {self.damaged_policy}")
        if self.blank_soh_policy not in (GRADE_C, REJECT):
            raise ValueError(f"unknown blank_soh_policy: {self.blank_soh_policy}")


DEFAULT_SETTINGS = Settings()          # one ready-made copy with all the values above, used everywhere
