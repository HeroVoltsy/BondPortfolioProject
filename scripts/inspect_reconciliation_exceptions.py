from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent

USMPD = ROOT / "data/processed/usmpd/statements.csv"
ARCHIVE = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
GITHUB = ROOT / "data/raw/fomc/statements/statements"

usmpd = pd.read_csv(USMPD).fillna("")
archive = pd.read_csv(ARCHIVE).fillna("")

def dates(series):
    return pd.to_datetime(series, errors="coerce").dt.strftime("%Y-%m-%d")

usmpd["date"] = dates(usmpd["Date"])
archive["date"] = dates(archive["publication_date"])

usmpd_dates = set(usmpd["date"])
archive_dates = set(archive["date"])

github_dates = set()
for path in GITHUB.glob("*.txt"):
    try:
        date = pd.to_datetime(path.stem, format="%Y%m%d")
        github_dates.add(date.strftime("%Y-%m-%d"))
    except ValueError:
        continue

print("=" * 78)
print("1. USMPD EVENTS ABSENT FROM OFFICIAL ARCHIVE INDEX")
print("=" * 78)

missing = usmpd[~usmpd["date"].isin(archive_dates)].copy()

for col in ["Unscheduled", "SEP"]:
    if col in missing:
        print(f"\n{col} distribution:")
        print(missing[col].value_counts(dropna=False).to_string())

print("\nEvent-level exceptions:")
cols = [
    "date", "date_time", "Unscheduled", "SEP", "MP1", "MP2"
]
print(missing[cols].sort_values("date").to_string(index=False))

print("\n" + "=" * 78)
print("2. GITHUB STATEMENT DATES ABSENT FROM OFFICIAL ARCHIVE")
print("=" * 78)

github_missing = sorted(github_dates - archive_dates)

for date in github_missing:
    path = GITHUB / f"{date.replace('-', '')}.txt"
    print(f"\nDATE: {date}")
    print("FILE:", path.relative_to(ROOT))

    if path.exists():
        text = path.read_text(errors="replace")
        print("WORDS:", len(text.split()))
        print("PREVIEW:")
        print(text[:1000])
    else:
        print("File not found at expected path.")

print("\n" + "=" * 78)
print("3. ARCHIVE RECORDS WITHOUT USMPD EVENTS")
print("=" * 78)

archive_only = archive[~archive["date"].isin(usmpd_dates)]

for _, row in archive_only.iterrows():
    print("\nDate:", row["date"])
    print("Title:", row.get("page_title", ""))
    print("Words:", row.get("word_count_clean", ""))
    print("URL:", row.get("source_url", ""))
    print("Preview:", str(row.get("clean_text", ""))[:700])

print("\n" + "=" * 78)
print("4. SUMMARY")
print("=" * 78)
print("USMPD dates absent from archive:", len(missing))
print("Unscheduled events among them:",
      int((missing["Unscheduled"].astype(str).str.lower()
           .isin(["1", "true", "yes"])).sum()))
print("GitHub dates absent from archive:", len(github_missing))
print("Archive records absent from USMPD:", len(archive_only))
