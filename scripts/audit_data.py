from pathlib import Path
import csv
import json
from collections import Counter

ROOT = Path(__file__).resolve().parent
FRED = ROOT / "data/raw/fred"

series_files = sorted((FRED / "csv").glob("*.csv"))

print("=" * 90)
print("POLARIS 2.0 — RAW DATA QUALITY AUDIT")
print("=" * 90)

all_dates = {}

for path in series_files:
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))

    dates = [r["date"] for r in rows]
    values = [r["value"] for r in rows]

    duplicates = len(dates) - len(set(dates))

    all_dates[path.stem] = set(dates)

    print(f"\nSERIES: {path.stem}")
    print(f"Observations: {len(rows):,}")
    print(f"First date:   {min(dates) if dates else 'N/A'}")
    print(f"Last date:    {max(dates) if dates else 'N/A'}")
    print(f"Duplicates:   {duplicates}")
    print(f"Missing values: {sum(v == '' for v in values)}")

# Compare Treasury maturity date coverage
print("\n" + "=" * 90)
print("TREASURY DATE ALIGNMENT")
print("=" * 90)

treasury = ["DGS2", "DGS5", "DGS10", "DGS30"]

common = set.intersection(*(all_dates[s] for s in treasury))
union = set.union(*(all_dates[s] for s in treasury))

print(f"Common dates: {len(common):,}")
print(f"Union dates:  {len(union):,}")
print(f"Dates not shared by all maturities: {len(union - common):,}")

for sid in treasury:
    print(f"{sid}: {len(all_dates[sid] - common)} dates outside intersection")

# Investigate spread mismatch
print("\n" + "=" * 90)
print("T10Y2Y DATE ALIGNMENT")
print("=" * 90)

if "T10Y2Y" in all_dates:
    spread = all_dates["T10Y2Y"]
    base = all_dates["DGS2"] & all_dates["DGS10"]

    print(f"Spread observations: {len(spread):,}")
    print(f"DGS2/DGS10 common dates: {len(base):,}")
    print(f"Spread-only dates: {sorted(spread - base)[:20]}")
    print(f"Dates missing from spread: {len(base - spread)}")

# Inspect original JSON metadata
print("\n" + "=" * 90)
print("FRED SERIES METADATA")
print("=" * 90)

for path in sorted((FRED / "json").glob("*.json")):
    with path.open() as f:
        data = json.load(f)

    observations = data.get("observations", [])

    if observations:
        print(
            f"{path.stem:12} "
            f"frequency={data.get('frequency', 'unknown'):15} "
            f"units={data.get('units', 'unknown'):25} "
            f"first={observations[0]['date']} "
            f"last={observations[-1]['date']}"
        )

# FOMC corpus inventory
print("\n" + "=" * 90)
print("FOMC REPOSITORY INVENTORY")
print("=" * 90)

fomc = ROOT / "data/raw/fomc/statements"

if fomc.exists():
    files = [p for p in fomc.rglob("*") if p.is_file() and ".git" not in p.parts]
    print(f"Total files: {len(files):,}")

    extensions = Counter(p.suffix.lower() or "[no extension]" for p in files)
    for ext, count in extensions.most_common():
        print(f"{ext:15} {count:,}")

    print("\nSample files:")
    for p in sorted(files)[:20]:
        print(p.relative_to(fomc))

print("\n" + "=" * 90)
print("AUDIT COMPLETE")
print("=" * 90)
