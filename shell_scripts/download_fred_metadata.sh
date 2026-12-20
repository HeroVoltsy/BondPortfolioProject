#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

set -a
source "$ROOT/.env"
set +a

: "${FRED_API_KEY:?Missing FRED_API_KEY}"

OUT="$ROOT/data/raw/fred/metadata"
mkdir -p "$OUT"

SERIES=(
    DGS2 DGS5 DGS10 DGS30
    DFF DFEDTARU T10Y2Y
    CPIAUCSL UNRATE GDPC1 VIXCLS
)

for sid in "${SERIES[@]}"; do
    echo "Downloading metadata: $sid"

    curl --fail --silent --show-error --location \
        --retry 5 --retry-delay 2 \
        --get "https://api.stlouisfed.org/fred/series" \
        --data-urlencode "series_id=$sid" \
        --data-urlencode "api_key=$FRED_API_KEY" \
        --data-urlencode "file_type=json" \
        --output "$OUT/${sid}.json"

    jq -e '.seriess | length == 1' "$OUT/${sid}.json" >/dev/null
done

echo "Metadata downloaded to $OUT"
