#!/usr/bin/env bash
set -Eeuo pipefail

# ============================================================
# POLARIS 2.0 — Raw Data Ingestion
# Sources: FRED API + FOMC Statements GitHub repository
# ============================================================

START_DATE="${START_DATE:-1994-01-01}"
END_DATE="${END_DATE:-2026-12-19}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRED_DIR="$ROOT/data/raw/fred"
FOMC_DIR="$ROOT/data/raw/fomc"
LOG_DIR="$ROOT/logs"

mkdir -p "$FRED_DIR/json" "$FRED_DIR/csv" "$FOMC_DIR" "$LOG_DIR"

ENV_FILE="$ROOT/.env"

# Load environment variables from .env
if [[ ! -f "$ENV_FILE" ]]; then
    echo "ERROR: .env file not found: $ENV_FILE"
    exit 1
fi

set -a
source "$ENV_FILE"
set +a

if [[ -z "${FRED_API_KEY:-}" ]]; then
    echo "ERROR: FRED_API_KEY is missing or empty in .env"
    exit 1
fi

command -v curl >/dev/null || { echo "ERROR: curl is required"; exit 1; }
command -v jq >/dev/null || { echo "ERROR: jq is required"; exit 1; }
command -v git >/dev/null || { echo "ERROR: git is required"; exit 1; }

LOG="$LOG_DIR/ingestion_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1

echo "================================================"
echo "POLARIS 2.0 DATA INGESTION"
echo "Start: $START_DATE"
echo "End:   $END_DATE"
echo "================================================"

# Series ID : Description
declare -A SERIES=(
    [DGS2]="2-Year Treasury Constant Maturity Rate"
    [DGS5]="5-Year Treasury Constant Maturity Rate"
    [DGS10]="10-Year Treasury Constant Maturity Rate"
    [DGS30]="30-Year Treasury Constant Maturity Rate"
    [DFF]="Effective Federal Funds Rate"
    [DFEDTARU]="Federal Funds Target Range Upper Limit"
    [T10Y2Y]="10-Year Minus 2-Year Treasury Spread"
    [CPIAUCSL]="Consumer Price Index"
    [UNRATE]="Civilian Unemployment Rate"
    [GDPC1]="Real Gross Domestic Product"
    [VIXCLS]="CBOE Volatility Index"
)

# Stable ordering for reproducibility
SERIES_IDS=(
    DGS2 DGS5 DGS10 DGS30
    DFF DFEDTARU T10Y2Y
    CPIAUCSL UNRATE GDPC1 VIXCLS
)

download_fred_series() {
    local sid="$1"
    local json_file="$FRED_DIR/json/${sid}.json"
    local csv_file="$FRED_DIR/csv/${sid}.csv"
    local url="https://api.stlouisfed.org/fred/series/observations"

    echo
    echo "Downloading $sid — ${SERIES[$sid]}"

    curl --fail --silent --show-error --location \
        --retry 5 --retry-delay 2 --retry-all-errors \
        --get "$url" \
        --data-urlencode "series_id=$sid" \
        --data-urlencode "api_key=$FRED_API_KEY" \
        --data-urlencode "file_type=json" \
        --data-urlencode "observation_start=$START_DATE" \
        --data-urlencode "observation_end=$END_DATE" \
        --data-urlencode "sort_order=asc" \
        --output "$json_file"

    # Fail if FRED returned an API error instead of observations.
    if ! jq -e '.observations | type == "array"' "$json_file" >/dev/null; then
        echo "ERROR: Invalid FRED response for $sid"
        cat "$json_file"
        return 1
    fi

    # Convert JSON observations to a normalized CSV.
    {
        echo "date,series_id,value"
        jq -r --arg sid "$sid" '
            .observations[]
            | select(.value != ".")
            | [.date, $sid, .value]
            | @csv
        ' "$json_file"
    } > "$csv_file"

    local count
    count=$(($(wc -l < "$csv_file") - 1))

    echo "Saved: $csv_file"
    echo "Observations: $count"
}

# Download all FRED series
for sid in "${SERIES_IDS[@]}"; do
    download_fred_series "$sid"
done

# Combine individual series into a single long-format dataset.
COMBINED="$FRED_DIR/polaris_fred_long.csv"

{
    echo "date,series_id,value"
    for sid in "${SERIES_IDS[@]}"; do
        tail -n +2 "$FRED_DIR/csv/${sid}.csv"
    done
} > "$COMBINED"

echo
echo "Combined FRED dataset: $COMBINED"

# Download FOMC statements.
# Repository contains historical policy statements from 1994 onward.
FOMC_REPO="https://github.com/fomc/statements.git"
FOMC_PATH="$FOMC_DIR/statements"

echo
echo "Downloading FOMC statement corpus..."

if [[ -d "$FOMC_PATH/.git" ]]; then
    git -C "$FOMC_PATH" pull --ff-only
else
    git clone "$FOMC_REPO" "$FOMC_PATH"
fi

# Record the exact repository version used.
git -C "$FOMC_PATH" rev-parse HEAD \
    > "$FOMC_DIR/source_commit.txt"

echo "FOMC repository commit:"
cat "$FOMC_DIR/source_commit.txt"

# Generate a basic manifest.
{
    echo "POLARIS 2.0 — DATA MANIFEST"
    echo "Download timestamp: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
    echo "Observation start: $START_DATE"
    echo "Observation end: $END_DATE"
    echo
    echo "FRED SERIES"
    for sid in "${SERIES_IDS[@]}"; do
        printf "%-12s %s\n" "$sid" "${SERIES[$sid]}"
        printf "             %s observations\n" \
            "$(($(wc -l < "$FRED_DIR/csv/${sid}.csv") - 1))"
    done
    echo
    echo "FOMC repository commit:"
    cat "$FOMC_DIR/source_commit.txt"
} > "$ROOT/data/raw/DATA_MANIFEST.txt"

echo
echo "================================================"
echo "INGESTION COMPLETE"
echo "Manifest: data/raw/DATA_MANIFEST.txt"
echo "Log:      $LOG"
echo "================================================"
