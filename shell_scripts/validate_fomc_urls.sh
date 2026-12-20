#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$ROOT/data/processed/fomc/missing_statement_dates.csv"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

if [[ ! -f "$MANIFEST" ]]; then
    echo "ERROR: Missing manifest: $MANIFEST"
    exit 1
fi

echo "================================================================================"
echo "POLARIS — FEDERAL RESERVE URL VALIDATION"
echo "================================================================================"

while IFS=$'\t' read -r DATE DATE_KEY; do
    URL="https://www.federalreserve.gov/newsevents/pressreleases/monetary${DATE_KEY}a.htm"
    OUT="$TMP_DIR/${DATE_KEY}.html"

    HTTP_CODE=$(curl -sSL \
        --retry 2 \
        --retry-delay 1 \
        --connect-timeout 20 \
        --max-time 60 \
        -A "POLARIS Research Corpus Downloader" \
        -o "$OUT" \
        -w "%{http_code}" \
        "$URL" || true)

    BYTES=0
    TITLE=""

    if [[ -f "$OUT" ]]; then
        BYTES=$(wc -c < "$OUT" | tr -d ' ')
        TITLE=$(python3 - "$OUT" <<'PY'
import sys
from html.parser import HTMLParser

class TitleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.parts.append(data)

p = TitleParser()
try:
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        p.feed(f.read())
    print(" ".join(" ".join(p.parts).split()))
except Exception:
    print("")
PY
)
    fi

    if [[ "$HTTP_CODE" == "200" ]] && \
       [[ "$TITLE" == *"FOMC statement"* ]]; then
        STATUS="VALID"
    else
        STATUS="CHECK"
    fi

    printf "%-12s HTTP=%-4s BYTES=%-8s %-8s %s\n" \
        "$DATE" "$HTTP_CODE" "$BYTES" "$STATUS" "$TITLE"

done < <(
    python3 - "$MANIFEST" <<'PY'
import csv
import sys

manifest = sys.argv[1]
by_year = {}

with open(manifest, encoding="utf-8-sig", newline="") as f:
    for row in csv.DictReader(f):
        date = row["date"]
        year = date[:4]
        by_year.setdefault(year, []).append(date)

for year in sorted(by_year):
    # Test both ends of each year's missing-date range.
    dates = sorted(set([by_year[year][0], by_year[year][-1]]))
    for date in dates:
        print(f"{date}\t{date.replace('-', '')}")
PY
)

echo
echo "Validation complete."
echo "VALID means HTTP 200 and a title containing 'FOMC statement'."
echo "CHECK means the URL or page needs further inspection."
