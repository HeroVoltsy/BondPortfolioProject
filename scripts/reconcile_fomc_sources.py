from pathlib import Path
import re
import pandas as pd

ROOT = Path(__file__).resolve().parent

ARCHIVE = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
USMPD = ROOT / "data/processed/usmpd/statements.csv"
GITHUB = ROOT / "data/raw/fomc/statements/statements"

def normalize_date(value):
    dt = pd.to_datetime(value, errors="coerce")
    return "" if pd.isna(dt) else dt.strftime("%Y-%m-%d")

# 1. Official archive corpus
archive = pd.read_csv(ARCHIVE).fillna("")
archive["date"] = archive["publication_date"].apply(normalize_date)

archive_dates = set(archive.loc[archive["date"] != "", "date"])

# 2. USMPD statement event dates
usmpd = pd.read_csv(USMPD).fillna("")
usmpd_dates = set(usmpd["Date"].apply(normalize_date))
usmpd_dates.discard("")

# 3. Original GitHub FOMC statements only
github_files = sorted(GITHUB.glob("*.txt")) if GITHUB.exists() else []

github_records = []

for path in github_files:
    match = re.fullmatch(r"(\d{8})", path.stem)
    if not match:
        continue

    date = pd.to_datetime(match.group(1), format="%Y%m%d", errors="coerce")

    if pd.isna(date):
        continue

    github_records.append({
        "date": date.strftime("%Y-%m-%d"),
        "file": str(path.relative_to(ROOT))
    })

github = pd.DataFrame(github_records)
github_dates = set(github["date"]) if len(github) else set()

print("=" * 78)
print("SOURCE COUNTS")
print("=" * 78)
print("Official archive records:", len(archive))
print("Official archive unique dates:", len(archive_dates))
print("USMPD records:", len(usmpd))
print("USMPD unique dates:", len(usmpd_dates))
print("GitHub statement TXT files:", len(github_files))
print("GitHub date-named statements:", len(github))
print("GitHub unique dates:", len(github_dates))

print("\n" + "=" * 78)
print("ARCHIVE VS GITHUB")
print("=" * 78)
print("Dates in both:", len(archive_dates & github_dates))
print("Archive dates missing from GitHub:", len(archive_dates - github_dates))
print("GitHub dates missing from archive:", len(github_dates - archive_dates))

print("\nArchive dates missing from GitHub:")
for date in sorted(archive_dates - github_dates):
    print(date)

print("\nGitHub dates missing from archive:")
for date in sorted(github_dates - archive_dates):
    print(date)

print("\n" + "=" * 78)
print("ARCHIVE VS USMPD")
print("=" * 78)
print("Dates in both:", len(archive_dates & usmpd_dates))
print("Archive dates missing from USMPD:", len(archive_dates - usmpd_dates))
print("USMPD dates missing from archive:", len(usmpd_dates - archive_dates))

print("\nArchive dates missing from USMPD:")
for date in sorted(archive_dates - usmpd_dates):
    print(date)

print("\nUSMPD dates missing from archive:")
for date in sorted(usmpd_dates - archive_dates):
    print(date)

print("\n" + "=" * 78)
print("GITHUB VS USMPD")
print("=" * 78)
print("Dates in both:", len(github_dates & usmpd_dates))
print("GitHub dates missing from USMPD:", len(github_dates - usmpd_dates))
print("USMPD dates missing from GitHub:", len(usmpd_dates - github_dates))

print("\nGitHub dates missing from USMPD:")
for date in sorted(github_dates - usmpd_dates):
    print(date)

# Save a date-level reconciliation table.
all_dates = sorted(archive_dates | usmpd_dates | github_dates)

result = pd.DataFrame({
    "date": all_dates,
    "in_official_archive": [d in archive_dates for d in all_dates],
    "in_usmpd": [d in usmpd_dates for d in all_dates],
    "in_github_statements": [d in github_dates for d in all_dates],
})

out = ROOT / "data/processed/fomc/source_date_reconciliation.csv"
result.to_csv(out, index=False)

print("\nSaved:", out)
