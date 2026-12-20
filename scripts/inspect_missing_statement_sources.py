from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent

GITHUB = ROOT / "data/raw/fomc/statements/statements"
ARCHIVE = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
USMPD = ROOT / "data/processed/usmpd/statements.csv"

archive = pd.read_csv(ARCHIVE).fillna("")
usmpd = pd.read_csv(USMPD).fillna("")

archive_dates = set(
    pd.to_datetime(archive["publication_date"], errors="coerce")
    .dropna().dt.strftime("%Y-%m-%d")
)

usmpd["date"] = (
    pd.to_datetime(usmpd["Date"], errors="coerce")
    .dt.strftime("%Y-%m-%d")
)

github_records = []

for path in sorted(GITHUB.glob("*.txt")):
    try:
        date = pd.to_datetime(path.stem, format="%Y%m%d")
    except ValueError:
        continue

    github_records.append({
        "date": date.strftime("%Y-%m-%d"),
        "path": path,
    })

github_only = [
    x for x in github_records if x["date"] not in archive_dates
]

print("=" * 78)
print("1. GITHUB STATEMENTS MISSING FROM OFFICIAL ARCHIVE INDEX")
print("=" * 78)

for item in github_only:
    path = item["path"]
    content = path.read_text(encoding="utf-8", errors="replace")

    print(f"\nDATE: {item['date']}")
    print("FILE:", path.relative_to(ROOT))
    print("WORD COUNT:", len(content.split()))
    print("TEXT:")
    print(content[:2500])
    print("-" * 78)

print("\n" + "=" * 78)
print("2. UNSCHEDULED USMPD EVENTS")
print("=" * 78)

unscheduled = usmpd[
    usmpd["Unscheduled"].astype(str).str.lower().isin(
        ["1", "true", "yes"]
    )
].sort_values("date")

for _, row in unscheduled.iterrows():
    date = row["date"]

    print(f"\nDATE: {date}")
    print("EVENT TIME:", row["date_time"])
    print("MP1:", row["MP1"], "| MP2:", row["MP2"])

    github_match = [
        x for x in github_records if x["date"] == date
    ]

    archive_match = archive[
        pd.to_datetime(
            archive["publication_date"], errors="coerce"
        ).dt.strftime("%Y-%m-%d") == date
    ]

    print("GitHub statement:", bool(github_match))
    print("Official archive record:", len(archive_match))

    if github_match:
        path = github_match[0]["path"]
        print("GitHub file:", path.relative_to(ROOT))
        print(path.read_text(
            encoding="utf-8", errors="replace"
        )[:1800])

    if len(archive_match):
        for _, doc in archive_match.iterrows():
            print("Archive title:", doc["page_title"])
            print("Archive URL:", doc["source_url"])
            print("Archive preview:", str(doc["clean_text"])[:1200])

print("\n" + "=" * 78)
print("3. SUMMARY")
print("=" * 78)
print("GitHub-only documents:", len(github_only))
print("Unscheduled USMPD events:", len(unscheduled))
