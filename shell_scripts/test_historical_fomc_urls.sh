#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$ROOT/data/processed/fomc/missing_statement_dates.csv"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

python3 - "$MANIFEST" <<'PY' > "$TMP/dates.tsv"
import csv, sys
with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        year = int(r["date"][:4])
        if year <= 1999 or year == 2007:
            print(r["date"], r["date_key"], sep="\t")
PY

echo "================================================================================"
echo "POLARIS — HISTORICAL FOMC URL TEST"
echo "================================================================================"

while IFS=$'\t' read -r DATE KEY; do
    if [[ "$DATE" == 2007-* ]]; then
        URLS=(
          "https://www.federalreserve.gov/newsevents/pressreleases/monetary${KEY}a.htm"
          "https://www.federalreserve.gov/fomc/${KEY}default.htm"
        )
    else
        URLS=(
          "https://www.federalreserve.gov/fomc/${KEY}default.htm"
          "https://www.federalreserve.gov/newsevents/pressreleases/monetary${KEY}a.htm"
        )
    fi

    for URL in "${URLS[@]}"; do
        OUT="$TMP/${KEY}_$(echo "$URL" | grep -q '/fomc/' && echo old || echo new).html"

        HTTP=$(curl -sSL --max-time 45 --retry 1 \
          -A "POLARIS Research Corpus Downloader" \
          -o "$OUT" -w "%{http_code}" "$URL" || true)

        TITLE=$(python3 - "$OUT" <<'PY'
import sys
from html.parser import HTMLParser

class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "title": self.active = True
    def handle_endtag(self, tag):
        if tag.lower() == "title": self.active = False
    def handle_data(self, data):
        if self.active: self.parts.append(data)

p=P()
try:
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        p.feed(f.read())
    print(" ".join(" ".join(p.parts).split()))
except Exception:
    print("")
PY
)

        if [[ "$HTTP" == "200" ]] && \
           [[ "$TITLE" != *"Page not Found"* ]]; then
            STATUS="REVIEW"
        else
            STATUS="FAIL"
        fi

        printf "%-12s HTTP=%-4s %-7s %s\n" \
          "$DATE" "$HTTP" "$STATUS" "$URL"
        printf "             %s\n" "$TITLE"
    done
done < "$TMP/dates.tsv"
