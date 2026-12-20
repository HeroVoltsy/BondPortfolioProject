from pathlib import Path
import hashlib
import pandas as pd

ROOT = Path(__file__).resolve().parent

paths = {
    "archive": ROOT / "data/processed/fomc/canonical_fomc_statements.csv",
    "usmpd": ROOT / "data/processed/usmpd/statements.csv",
    "github": ROOT / "data/raw/fomc/statements/statements",
}

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

archive_path = paths["archive"]
usmpd_path = paths["usmpd"]

archive = pd.read_csv(archive_path, dtype=str).fillna("")
usmpd = pd.read_csv(usmpd_path, dtype=str).fillna("")

archive_dates = set(
    pd.to_datetime(
        archive["publication_date"], errors="coerce"
    ).dropna().dt.strftime("%Y-%m-%d")
)

usmpd_dates = set(
    pd.to_datetime(
        usmpd["Date"], errors="coerce"
    ).dropna().dt.strftime("%Y-%m-%d")
)

github_dates = set()

for p in paths["github"].glob("*.txt"):
    try:
        d = pd.to_datetime(p.stem, format="%Y%m%d")
        github_dates.add(d.strftime("%Y-%m-%d"))
    except ValueError:
        pass

print("=" * 78)
print("FILE IDENTITY")
print("=" * 78)

for name, path in [
    ("archive", archive_path),
    ("usmpd", usmpd_path),
]:
    print(name, "path:", path.resolve())
    print(name, "SHA256:", sha256(path))

print("\n" + "=" * 78)
print("EXACT DATE MEMBERSHIP")
print("=" * 78)

targets = [
    "1994-02-04",
    "1994-03-22",
    "1994-04-18",
    "1994-05-17",
    "1994-08-16",
    "1995-02-01",
    "2007-06-18",
    "2010-05-10",
    "2010-12-21",
    "2013-03-13",
]

for d in targets:
    print(
        d,
        "| archive:", d in archive_dates,
        "| USMPD:", d in usmpd_dates,
        "| GitHub:", d in github_dates,
    )

print("\n" + "=" * 78)
print("RAW ARCHIVE ROWS FOR 1994-04-18")
print("=" * 78)

print(
    archive[
        archive["publication_date"].str.contains(
            "1994-04-18", regex=False
        )
    ][["publication_date", "document_date", "page_title", "source_url"]]
    .to_string(index=False)
)

print("\n" + "=" * 78)
print("DATE SET COUNTS")
print("=" * 78)

print("Archive:", len(archive_dates))
print("USMPD:", len(usmpd_dates))
print("GitHub:", len(github_dates))

print("Archive ∩ GitHub:", len(archive_dates & github_dates))
print("Archive ∩ USMPD:", len(archive_dates & usmpd_dates))
print("GitHub ∩ USMPD:", len(github_dates & usmpd_dates))

print("\nArchive-only vs USMPD:", sorted(archive_dates - usmpd_dates))
print("USMPD-only vs archive:", sorted(usmpd_dates - archive_dates))
print("GitHub-only vs archive:", sorted(github_dates - archive_dates))
