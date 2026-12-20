#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$ROOT/data/raw/usmpd"
LOG="$ROOT/logs"

mkdir -p "$OUT" "$LOG"

BASE="https://www.frbsf.org/wp-content/uploads"

echo "================================================"
echo "POLARIS 2.0 — USMPD DATA INGESTION"
echo "Start: $(date -Is)"
echo "Output: $OUT"
echo "================================================"

download() {
    local url="$1"
    local destination="$2"

    echo
    echo "Downloading: $(basename "$destination")"

    curl \
        --fail \
        --location \
        --retry 5 \
        --retry-delay 3 \
        --connect-timeout 30 \
        --max-time 300 \
        --user-agent "POLARIS-Research-Data-Collection/1.0" \
        "$url" \
        --output "$destination"

    if [[ ! -s "$destination" ]]; then
        echo "ERROR: Empty download: $destination" >&2
        exit 1
    fi

    echo "Saved: $destination"
    du -h "$destination"
}

download \
    "$BASE/USMPD.xlsx" \
    "$OUT/USMPD.xlsx"

download \
    "$BASE/monetary-policy-surprises.zip" \
    "$OUT/monetary-policy-surprises.zip"

echo
echo "================================================"
echo "VALIDATING DOWNLOADS"
echo "================================================"

file "$OUT/USMPD.xlsx"
file "$OUT/monetary-policy-surprises.zip"

unzip -t "$OUT/monetary-policy-surprises.zip"

echo
echo "Extracting monetary-policy-surprises archive..."

mkdir -p "$OUT/monetary_policy_surprises"
unzip -o \
    "$OUT/monetary-policy-surprises.zip" \
    -d "$OUT/monetary_policy_surprises"

echo
echo "Generating checksums..."

(
    cd "$OUT"
    sha256sum \
        USMPD.xlsx \
        monetary-policy-surprises.zip \
        > SHA256SUMS.txt
)

echo
echo "================================================"
echo "USMPD INGESTION COMPLETE"
echo "================================================"

find "$OUT" -maxdepth 2 -type f -printf '%P\n' | sort

echo
echo "Checksums:"
cat "$OUT/SHA256SUMS.txt"

echo
echo "End: $(date -Is)"
