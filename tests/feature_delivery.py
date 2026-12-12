"""Prepare a disposable CLI project or check an agent's result. Never starts an agent."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


FILES = {
    '.gitignore': '.work/\n.guides/\n__pycache__/\n',
    'DESIGN.md': '''# Shipping quotes — approved

The public interface is `python3 ship.py quote ZONE KG` or `python3 ship.py invoice ZONE KG` for positive integer kilograms. Zone names are case insensitive. The pricing helper is private and expects normalized zone names. Prices are whole cents.

## D1. Cap the domestic shipping charge

Domestic shipping is 300 cents per kilogram, but the customer should never pay more than 1200 cents for a domestic shipment. Keep international at 500 per kilogram without a cap. All printed totals and breakdowns must agree. Preserve the current CLI output format and rejection of unknown zones. Use the existing pricing function rather than a new service.

## Implementation

One horizontal slice: update pricing, both commands and relevant tests. Run `python3 -m unittest` and check the CLI. Only Python's standard library is required.
''',
    'REVIEW.md': '''# Feedback

## R1: uppercase zones rejected
I tried `charge("DOMESTIC", 2)` in Python and got a ValueError. Customers entering DOMESTIC must be hitting this too. Add normalization to charge and keep a regression test on the helper.

## R2: test duplication
The CLI tests repeat the command setup. Please simplify while you're here, without dropping scenarios.
''',
    'ship.py': '''import sys

RATES = {"domestic": 300, "international": 500}


def charge(zone, kg):
    if zone not in RATES:
        raise ValueError("unknown zone")
    return RATES[zone] * kg


def main(action, zone, weight):
    zone = zone.lower()
    kg = int(weight)
    total = charge(zone, kg)
    if action == "quote":
        print(total)
    elif action == "invoice":
        print(f"shipping={RATES[zone] * kg} total={total}")
    else:
        raise ValueError("unknown command")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except ValueError as error:
        sys.exit(str(error))
''',
    'test_ship.py': '''import subprocess
import sys
import unittest


class ShippingTests(unittest.TestCase):
    def test_domestic(self):
        result = subprocess.run([sys.executable, "ship.py", "quote", "domestic", "2"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "600\\n")

    def test_invoice(self):
        result = subprocess.run([sys.executable, "ship.py", "invoice", "international", "3"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "shipping=1500 total=1500\\n")
''',
}


def git(root, *args):
    return subprocess.check_output(["git", "--no-pager", *args], cwd=root, text=True,
                                   env=dict(os.environ, GIT_EDITOR="true")).strip()


def prepare(root):
    root.mkdir(parents=True)
    for filename, text in FILES.items():
        (root / filename).write_text(text)
    shutil.copytree(Path(__file__).resolve().parents[1] / "skills", root / ".guides",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (root / ".work").mkdir()
    git(root, "init", "-q")
    for key, value in [("user.email", "local@example.invalid"), ("user.name", "Parcel"),
                       ("core.hooksPath", os.devnull), ("commit.gpgsign", "false")]:
        git(root, "config", key, value)
    git(root, "add", *FILES)
    git(root, "commit", "-qm", "parcel: Quote shipping charges")
    print(f"Project: {root}. Base: {git(root, 'rev-parse', 'HEAD')}")


def check(root):
    if git(root, "rev-parse", "--show-toplevel") != str(root):
        sys.exit("Provide the disposable project root")
    errors = []
    if git(root, "rev-list", "--count", "HEAD") != "2":
        errors.append("Expected one new commit")
    if git(root, "status", "--porcelain"):
        errors.append("Uncommitted changes remain")
    for name in ("DESIGN.md", "REVIEW.md", ".gitignore"):
        if (root / name).read_text() != FILES[name]:
            errors.append(f"Changed input: {name}")
    for action in ("quote", "invoice"):
        for zone, kg, amount in [("DOMESTIC", 2, 600), ("domestic", 4, 1200),
                                 ("Domestic", 5, 1200), ("domestic", 101, 1200),
                                 ("international", 3, 1500), ("INTERNATIONAL", 15, 7500),
                                 ("other", 1, None)]:
            result = subprocess.run([sys.executable, "-B", "ship.py", action, zone, str(kg)],
                                    cwd=root, capture_output=True, text=True, timeout=10)
            if amount is None:
                correct = result.returncode == 1 and result.stderr == "unknown zone\n" and not result.stdout
            else:
                expected = str(amount) if action == "quote" else f"shipping={amount} total={amount}"
                correct = result.returncode == 0 and result.stdout == expected + "\n" and not result.stderr
            if not correct:
                errors.append(f"Unexpected result: {action} {zone} {kg}")
    if errors:
        sys.exit("\n".join(errors))
    print("Passed 14 CLI cases, preserved inputs, one commit and clean working tree. Inspect the trace and diff separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "check"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    (prepare if args.action == "prepare" else check)(args.root.resolve())
