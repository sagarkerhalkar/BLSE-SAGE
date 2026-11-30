import csv                                  # built-in tool to write CSV files
from decimal import Decimal                 # exact numbers for money and kg


def inr(amount: Decimal) -> str:
    """Indian digit grouping: 167975 -> 1,67,975.   (last 3 digits, then groups of 2)"""
    digits = str(int(amount))                            # 167975 -> "167975"
    if len(digits) <= 3:                                 # 625 -> "625", no comma needed
        return digits
    head, tail = digits[:-3], digits[-3:]                # "167" | "975"  (tail = last 3 digits)
    groups = []
    while len(head) > 2:                                 # cut the head into pairs from the right
        groups.insert(0, head[-2:])                      # "167" -> take "67"
        head = head[:-2]                                 #       -> "1" left
    if head:
        groups.insert(0, head)                           # add what's left: ["1", "67"]
    return ",".join(groups + [tail])                     # "1" + "67" + "975" -> "1,67,975"


def kg(value: Decimal) -> str:
    """Kg for display: whole number without decimals, else 2 decimals.  1152.00 -> "1,152",  9.6 -> "9.60" """
    value = value.normalize()                            # 1152.00 -> 1152 (drops useless zeros)
    return f"{value:,.0f}" if value == value.to_integral() else f"{value:,.2f}"


def period_label(s) -> str:
    """Fortnight as text: 1-Oct to 15-Oct -> "01-15 Oct 2026" """
    return f"{s.period_start:%d}-{s.period_end:%d %b %Y}"


def print_report(settlements, results, superseded, settings) -> None:
    """Print the settlement table and the lot log on screen."""
    # 1. which policy switches were used - so nobody mixes up default and alternative runs
    print(f"Policies: DAMAGED = {settings.damaged_policy}, blank SoH = {settings.blank_soh_policy}")
    split = settings.period_split_day
    periods = "monthly" if split >= 31 else f"1-{split} and {split + 1}-month end"
    print(f"Rules:    periods {periods}, "
          f"grade A >= {settings.grade_a_min_soh}, grade B >= {settings.grade_b_min_soh} SoH, "
          f"penalty ({', '.join(settings.penalised_conditions)}) Rs {settings.leak_deduction_per_kg}/kg")
    print()

    # 2. table header - :<9 = left-align in 9 spaces, :>8 = right-align in 8 spaces (numbers line up)
    header = (f"{'Supplier':<9}{'Period':<16}{'Kg A':>8}{'Kg B':>8}{'Kg C':>8}"
              f"{'Lots Rs':>12}{'Deduct Rs':>11}{'B/F Rs':>9}{'Payable Rs':>12}{'C/F Rs':>9}")
    print(header)
    print("-" * len(header))                             # a line of dashes as wide as the header

    # 3. one row per supplier per fortnight
    for s in settlements:
        print(f"{s.supplier:<9}{period_label(s):<16}"
              f"{kg(s.kg_by_grade['A']):>8}{kg(s.kg_by_grade['B']):>8}{kg(s.kg_by_grade['C']):>8}"
              f"{inr(s.lot_total):>12}{inr(s.deductions):>11}{inr(s.brought_forward):>9}"
              f"{inr(s.payable):>12}{inr(s.carry_forward):>9}")

    # 4. lot log - every lot that was NOT simply paid, with the reason
    print("\nLot log")
    for lot in superseded:                               # rule 5: old re-test records (L4 12-Oct)
        print(f"  {lot.lot_id} received {lot.received:%d-%b-%y} (line {lot.line_no}): "
              f"SUPERSEDED by a later re-test, not paid")
    for r in results:
        if r.status == "PAID":                           # paid lots are already in the table, skip them
            continue
        line = f"  {r.lot.lot_id} ({r.lot.supplier}): {r.status}, net {kg(r.net_kg)} kg"
        if r.deduction:                                  # leaking lots -> show the deduction (L6: Rs 3,625)
            line += f", deduction Rs {inr(r.deduction)}"
        if r.note:                                       # extra reason, e.g. "net weight is zero or negative"
            line += f" - {r.note}"
        print(line)


def write_csv(settlements, path: str) -> None:
    """Save the settlement table to a CSV file (python main.py --csv output.csv) - opens in Excel."""
    with open(path, "w", newline="", encoding="utf-8") as f:   # "w" = write (creates/overwrites the file)
        w = csv.writer(f)
        w.writerow(["supplier", "period_start", "period_end", "kg_grade_a", "kg_grade_b",   # header row
                    "kg_grade_c", "leaking_kg", "lot_total", "deductions",
                    "brought_forward", "payable", "carry_forward"])
        for s in settlements:                            # one row per supplier per fortnight
            w.writerow([s.supplier, s.period_start, s.period_end,
                        s.kg_by_grade["A"], s.kg_by_grade["B"], s.kg_by_grade["C"],
                        s.leaking_kg, s.lot_total, s.deductions,
                        s.brought_forward, s.payable, s.carry_forward])
