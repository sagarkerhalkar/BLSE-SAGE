import argparse                             # reads options typed after "python main.py"
import os                                   # to find files relative to this project folder
from dataclasses import replace             # copy Settings with one value changed

from settlement.config import DEFAULT_SETTINGS, REJECT, TREAT_AS_LEAKING
from settlement.engine import settle
from settlement.loader import load_lots
from settlement.report import print_report, write_csv

# All rules, rates and dates are in settlement/config.py - change them there, not here.


def main():
    parser = argparse.ArgumentParser(description="Battery lot settlement")
    parser.add_argument("--lots", help="lots CSV file (default: lots_file in config.py)")
    parser.add_argument("--csv", help="also write the settlement to this CSV file")
    parser.add_argument("--damaged-as-leaking", action="store_true",
                        help="treat DAMAGED lots like LEAKING (not paid, deducted)")
    parser.add_argument("--reject-blank-soh", action="store_true",
                        help="reject OK lots that have no SoH instead of paying grade C")
    args = parser.parse_args()

    settings = DEFAULT_SETTINGS                                  # everything from config.py as change 
    if args.damaged_as_leaking:                                  # switch ON only for this run
        settings = replace(settings, damaged_policy=TREAT_AS_LEAKING)
    if args.reject_blank_soh:
        settings = replace(settings, blank_soh_policy=REJECT)

    lots_path = args.lots or os.path.join(os.path.dirname(os.path.abspath(__file__)), settings.lots_file)
    lots = load_lots(lots_path)                                  # read the lots table
    settlements, results, superseded = settle(lots, settings)    # apply every rule

    print_report(settlements, results, superseded, settings)     # show the table
    if args.csv:
        write_csv(settlements, args.csv)
        print(f"\nSaved to {args.csv}")


if __name__ == "__main__":
    main()
