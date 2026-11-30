import argparse
from dataclasses import replace

from settlement.config import DEFAULT_SETTINGS, REJECT, TREAT_AS_LEAKING
from settlement.engine import settle
from settlement.loader import load_lots, load_rates
from settlement.report import print_report, write_csv


def main():
    parser = argparse.ArgumentParser(description="Fortnightly battery lot settlement")
    parser.add_argument("--lots", default="data/lots.csv")
    parser.add_argument("--rates", default="data/rates.csv")
    parser.add_argument("--csv", help="also write the settlement to this CSV file")
    parser.add_argument("--damaged-as-leaking", action="store_true",
                        help="treat DAMAGED lots like LEAKING (not paid, Rs 25/kg deducted)")
    parser.add_argument("--reject-blank-soh", action="store_true",
                        help="reject OK lots that have no SoH instead of paying grade C")
    args = parser.parse_args()

    settings = DEFAULT_SETTINGS
    if args.damaged_as_leaking:
        settings = replace(settings, damaged_policy=TREAT_AS_LEAKING)
    if args.reject_blank_soh:
        settings = replace(settings, blank_soh_policy=REJECT)

    lots = load_lots(args.lots)
    rates = load_rates(args.rates)
    settlements, results, superseded = settle(lots, rates, settings)

    print_report(settlements, results, superseded, settings)
    if args.csv:
        write_csv(settlements, args.csv)
        print(f"\nSaved to {args.csv}")


if __name__ == "__main__":
    main()
