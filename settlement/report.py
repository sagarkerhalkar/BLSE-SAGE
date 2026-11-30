import csv
from decimal import Decimal


def inr(amount: Decimal) -> str:
    """Indian digit grouping: 167975 -> 1,67,975."""
    digits = str(int(amount))
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def kg(value: Decimal) -> str:
    value = value.normalize()
    return f"{value:,.0f}" if value == value.to_integral() else f"{value:,.2f}"


def period_label(s) -> str:
    return f"{s.period_start:%d}-{s.period_end:%d %b %Y}"


def print_report(settlements, results, superseded) -> None:
    header = (f"{'Supplier':<9}{'Period':<16}{'Kg A':>8}{'Kg B':>8}{'Kg C':>8}"
              f"{'Lots Rs':>12}{'Deduct Rs':>11}{'B/F Rs':>9}{'Payable Rs':>12}{'C/F Rs':>9}")
    print(header)
    print("-" * len(header))
    for s in settlements:
        print(f"{s.supplier:<9}{period_label(s):<16}"
              f"{kg(s.kg_by_grade['A']):>8}{kg(s.kg_by_grade['B']):>8}{kg(s.kg_by_grade['C']):>8}"
              f"{inr(s.lot_total):>12}{inr(s.deductions):>11}{inr(s.brought_forward):>9}"
              f"{inr(s.payable):>12}{inr(s.carry_forward):>9}")

    print("\nLot log")
    for lot in superseded:
        print(f"  {lot.lot_id} received {lot.received:%d-%b-%y} (line {lot.line_no}): "
              f"SUPERSEDED by a later re-test, not paid")
    for r in results:
        if r.status == "PAID":
            continue
        line = f"  {r.lot.lot_id} ({r.lot.supplier}): {r.status}, net {kg(r.net_kg)} kg"
        if r.deduction:
            line += f", deduction Rs {inr(r.deduction)}"
        if r.note:
            line += f" - {r.note}"
        print(line)


def write_csv(settlements, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["supplier", "period_start", "period_end", "kg_grade_a", "kg_grade_b",
                    "kg_grade_c", "leaking_kg", "lot_total", "deductions",
                    "brought_forward", "payable", "carry_forward"])
        for s in settlements:
            w.writerow([s.supplier, s.period_start, s.period_end,
                        s.kg_by_grade["A"], s.kg_by_grade["B"], s.kg_by_grade["C"],
                        s.leaking_kg, s.lot_total, s.deductions,
                        s.brought_forward, s.payable, s.carry_forward])
