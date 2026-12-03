"""Checks notes against the numbered diffs.

    python3 check_notes.py <work> --batch b01    one batch's notes file
    python3 check_notes.py <work>                all notes, merged (the build does this too)
"""
import argparse, sys
sys.dont_write_bytecode = True
from common import check_all_notes, check_batch

parser = argparse.ArgumentParser()
parser.add_argument("work")
parser.add_argument("--batch")
args = parser.parse_args()
errors, warnings = check_batch(args.work, args.batch) if args.batch else check_all_notes(args.work)
for message in errors:
    print("ERROR", message)
for message in warnings:
    print("WARN ", message)
print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
sys.exit(1 if errors else 0)
