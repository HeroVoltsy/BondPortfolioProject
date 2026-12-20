from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from datetime import datetime
import csv
import re
import time

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data/processed/fomc"
OUT.mkdir(parents=True, exist_ok=True)

OUTPUT = OUT / "federal_reserve_archive_index.csv"
SUMMARY = OUT / "archive_reconciliation.csv"

HEADERS = {
    "User-Agent": "POLARIS Academic Research Corpus Indexer"
}

BASE = "https://www.federalreserve.gov"


class LinkParser(HTMLParser):
    """Capture every anchor and its preceding page text."""

    def __init__(self):
        super().__init__()
        self.text_buffer = []
        self.current_anchor = None
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self.current_anchor = {
                "href": dict(attrs).get("href", ""),
                "text": []
            }

    def handle_data(self, data):
        clean = " ".join(data.split())
        if not clean:
            return

        self.text_buffer.append(clean)

        if self.current_anchor is not None:
            self.current_anchor["text"].append(clean)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self.current_anchor is not None:
            self.links.append({
                "href": self.current_anchor["href"],
                "text": " ".join(self.current_anchor["text"]),
                "preceding_text": " ".join(self.text_buffer[-30:])
            })
            self.current_anchor = None


def fetch(url):
    req = Request(url, headers=HEADERS)

    try:
        with urlopen(req, timeout=45) as response:
            return response.status, response.read().decode(
                "utf-8", errors="replace"
            )
    except HTTPError as exc:
        return exc.code, ""
    except (URLError, TimeoutError) as exc:
        print(f"NETWORK ERROR: {url}: {exc}")
        return 0, ""


def extract_date(text):
    patterns = [
        r"\b\d{1,2}/\d{1,2}/\d{4}\b",
        r"\b(?:January|February|March|April|May|June|July|August|"
        r"September|October|November|December)\s+"
        r"\d{1,2},?\s+\d{4}\b"
    ]

    for pattern in patterns:
        matches = list(re.finditer(pattern, text, re.I))
        if not matches:
            continue

        value = matches[-1].group(0).replace(",", "")

        for fmt in ("%m/%d/%Y", "%B %d %Y"):
            try:
                return datetime.strptime(value, fmt).date().isoformat()
            except ValueError:
                pass

    return ""


def classify_link(label):
    text = " ".join(label.lower().split())

    if not text:
        return False

    # Explicit exclusions.
    excluded = [
        "minutes",
        "transcript",
        "implementation note",
        "projection materials",
        "economic projections",
        "longer-run goals"
    ]

    if any(x in text for x in excluded):
        return False

    # Modern archive title.
    if "fomc statement" in text:
        return True

    # Older archive title format.
    if text.startswith("fomc statement"):
        return True

    return False


records = []
failed_pages = []

print("=" * 80)
print("POLARIS — FEDERAL RESERVE ARCHIVE INDEXER V2")
print("=" * 80)

# ------------------------------------------------------------------
# 1996–2005: Historical all-press-release archive.
# ------------------------------------------------------------------

for year in range(1996, 2006):
    url = f"{BASE}/newsevents/press/all/{year}all.htm"
    status, html = fetch(url)

    print(f"{year}: HTTP {status}", end="")

    if status != 200:
        failed_pages.append((year, url, status))
        print(" — FAILED")
        continue

    parser = LinkParser()
    parser.feed(html)

    count = 0

    for link in parser.links:
        if not classify_link(link["text"]):
            continue

        date = extract_date(link["preceding_text"])

        records.append({
            "archive_year": year,
            "publication_date": date,
            "link_text": link["text"],
            "url": urljoin(url, link["href"]),
            "archive_source": url,
            "date_status": "EXTRACTED" if date else "MISSING"
        })
        count += 1

    print(f" — {count} statement candidates")
    time.sleep(0.15)


# ------------------------------------------------------------------
# 2006–2026: Dedicated annual FOMC press release indexes.
# ------------------------------------------------------------------

for year in range(2006, 2027):
    if 2006 <= year <= 2015:
        url = f"{BASE}/newsevents/pressreleases/{year}all.htm"
    elif 2016 <= year <= 2018:
        url = f"{BASE}/newsevents/pressreleases/{year}-press.htm"
    elif year == 2019:
        url = f"{BASE}/newsevents/pressreleases/2019-press.htm"
    else:
        url = f"{BASE}/newsevents/pressreleases/{year}-press-fomc.htm"

    status, html = fetch(url)

    print(f"{year}: HTTP {status}", end="")

    if status != 200:
        failed_pages.append((year, url, status))
        print(" — FAILED")
        continue

    parser = LinkParser()
    parser.feed(html)

    count = 0

    for link in parser.links:
        if not classify_link(link["text"]):
            continue

        date = extract_date(link["preceding_text"])

        records.append({
            "archive_year": year,
            "publication_date": date,
            "link_text": link["text"],
            "url": urljoin(url, link["href"]),
            "archive_source": url,
            "date_status": "EXTRACTED" if date else "MISSING"
        })
        count += 1

    print(f" — {count} statement candidates")
    time.sleep(0.15)


# ------------------------------------------------------------------
# Deduplicate by document URL.
# ------------------------------------------------------------------

unique = {}

for record in records:
    unique.setdefault(record["url"], record)

records = sorted(
    unique.values(),
    key=lambda x: (
        x["publication_date"] or "9999-99-99",
        x["url"]
    )
)

fields = [
    "archive_year",
    "publication_date",
    "link_text",
    "url",
    "archive_source",
    "date_status"
]

with OUTPUT.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(records)


# ------------------------------------------------------------------
# Summary by year.
# ------------------------------------------------------------------

print("\n" + "=" * 80)
print("ARCHIVE INDEX SUMMARY")
print("=" * 80)

print(f"Total unique statement candidates: {len(records)}")
print(f"Dates extracted: {sum(r['date_status'] == 'EXTRACTED' for r in records)}")
print(f"Dates missing: {sum(r['date_status'] == 'MISSING' for r in records)}")

print("\nCandidates by archive year:")

for year in sorted({int(r["archive_year"]) for r in records}):
    subset = [r for r in records if int(r["archive_year"]) == year]
    print(f"  {year}: {len(subset)}")

if failed_pages:
    print("\nFailed archive pages:")
    for year, url, status in failed_pages:
        print(f"  {year}: HTTP {status} — {url}")

print(f"\nSaved: {OUTPUT}")


# ------------------------------------------------------------------
# Preliminary USMPD reconciliation.
# ------------------------------------------------------------------

USMPD = ROOT / "data/processed/usmpd/statements.csv"

if not USMPD.exists():
    print(f"\nUSMPD file not found: {USMPD}")
    raise SystemExit(0)

with USMPD.open(encoding="utf-8-sig", newline="") as f:
    usmpd = list(csv.DictReader(f))

usmpd_dates = {
    datetime.strptime(r["Date"][:10], "%Y-%m-%d").date().isoformat()
    for r in usmpd
}

archive_dates = {
    r["publication_date"]
    for r in records
    if r["publication_date"]
}

matched = usmpd_dates & archive_dates
unmatched = usmpd_dates - archive_dates

with SUMMARY.open("w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "date",
        "archive_exact_publication_date_match",
        "classification"
    ])

    for date in sorted(usmpd_dates):
        exists = date in archive_dates

        writer.writerow([
            date,
            "yes" if exists else "no",
            "PUBLICATION_DATE_MATCH" if exists else "UNRESOLVED"
        ])

print("\n" + "=" * 80)
print("PRELIMINARY RECONCILIATION")
print("=" * 80)
print(f"USMPD events: {len(usmpd_dates)}")
print(f"Archive publication dates: {len(archive_dates)}")
print(f"Exact date matches: {len(matched)}")
print(f"Unmatched dates: {len(unmatched)}")

print("\nFirst 30 unmatched dates:")
for date in sorted(unmatched)[:30]:
    print(" ", date)

print(f"\nSaved: {SUMMARY}")
print("\nNOTE: Unmatched dates remain unresolved.")
