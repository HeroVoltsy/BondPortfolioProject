from pathlib import Path
from datetime import datetime
import csv

ROOT = Path(__file__).resolve().parent

USMPD_FILE = ROOT / "data/processed/usmpd/statements.csv"
EXISTING_DIR = ROOT / "data/raw/fomc/statements/statements"
OUTPUT_DIR = ROOT / "data/processed/fomc"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Existing GitHub statement dates
existing_dates = {
    p.stem
    for p in EXISTING_DIR.glob("*.txt")
    if p.stem.isdigit() and len(p.stem) == 8
}

# USMPD statement event dates
events = {}

with USMPD_FILE.open("r", encoding="utf-8-sig", newline="") as f:
    for row in csv.DictReader(f):
        date_value = row["Date"][:10]
        event_date = datetime.strptime(date_value, "%Y-%m-%d")
        date_key = event_date.strftime("%Y%m%d")

        events[date_key] = {
            "date": event_date.strftime("%Y-%m-%d"),
            "date_time_et": row["date_time"],
            "sep": row["SEP"],
            "unscheduled": row["Unscheduled"],
        }

missing = sorted(set(events) - existing_dates)
overlap = sorted(set(events) & existing_dates)

manifest = OUTPUT_DIR / "missing_statement_dates.csv"

with manifest.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "date",
            "date_key",
            "date_time_et",
            "sep",
            "unscheduled",
            "existing_github_file",
            "candidate_fed_url",
            "download_status",
        ],
    )
    writer.writeheader()

    for key in missing:
        event = events[key]

        writer.writerow({
            **event,
            "date_key": key,
            "existing_github_file": "no",
            "candidate_fed_url": (
                "https://www.federalreserve.gov/newsevents/"
                f"pressreleases/monetary{key}a.htm"
            ),
            "download_status": "pending",
        })

print("=" * 80)
print("POLARIS — FOMC STATEMENT CORPUS RECONCILIATION")
print("=" * 80)

print(f"USMPD statement events:       {len(events)}")
print(f"Existing GitHub statements:   {len(existing_dates)}")
print(f"Dates in both sources:        {len(overlap)}")
print(f"Missing from GitHub corpus:   {len(missing)}")

print(f"\nDate range: {min(events)} -> {max(events)}")

print("\nMissing events by year:")

year_counts = {}
for key in missing:
    year = key[:4]
    year_counts[year] = year_counts.get(year, 0) + 1

for year, count in sorted(year_counts.items()):
    print(f"  {year}: {count}")

print("\nFirst 15 missing dates:")
for key in missing[:15]:
    print(f"  {events[key]['date']}")

print("\nLast 15 missing dates:")
for key in missing[-15:]:
    print(f"  {events[key]['date']}")

print(f"\nManifest saved: {manifest.relative_to(ROOT)}")
