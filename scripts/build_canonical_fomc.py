#!/usr/bin/env python3

import csv
import re
import hashlib
from pathlib import Path
from html.parser import HTMLParser
from email.message import Message
from collections import Counter

ROOT = Path(__file__).resolve().parent

MANIFEST = ROOT / "data/processed/fomc/download_manifest.csv"
OUT_DIR = ROOT / "data/processed/fomc"
HTML_DIR = ROOT / "data/raw/fomc/fed_official/statements/html"
TEXT_DIR = ROOT / "data/raw/fomc/fed_official/statements/text"
CANONICAL_TEXT_DIR = ROOT / "data/processed/fomc/canonical_text"

OUTPUT_CSV = OUT_DIR / "canonical_fomc_statements.csv"
OUTPUT_AUDIT = OUT_DIR / "canonicalization_audit.csv"

CANONICAL_TEXT_DIR.mkdir(parents=True, exist_ok=True)


class TextParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "iframe", "form"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag in self.SKIP:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        value = re.sub(r"\s+", " ", data).strip()
        if not value:
            return
        if self.in_title:
            self.title_parts.append(value)
        if not self.skip_depth:
            self.parts.append(value)

    def result(self):
        return " ".join(self.title_parts), "\n".join(self.parts)


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def decode_html(raw):
    """Try declared charset, then UTF-8 and Windows-1252 if needed."""
    candidates = []

    try:
        import re as _re
        match = _re.search(
            br'<meta[^>]+charset=["\']?\s*([A-Za-z0-9._-]+)',
            raw[:10000],
            flags=_re.I,
        )
        if match:
            candidates.append(match.group(1).decode("ascii", errors="ignore"))
    except Exception:
        pass

    candidates.extend(["utf-8", "cp1252", "latin-1"])

    tried = set()
    decoded = []

    for encoding in candidates:
        if encoding.lower() in tried:
            continue
        tried.add(encoding.lower())

        try:
            text = raw.decode(encoding, errors="strict")
            decoded.append((text.count("\ufffd"), encoding, text))
        except (UnicodeDecodeError, LookupError):
            continue

    if decoded:
        decoded.sort(key=lambda item: item[0])
        return decoded[0][2], decoded[0][1]

    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def extract_source_text(html_path, fallback_text_path):
    if html_path and html_path.exists():
        raw = html_path.read_bytes()
        html, encoding = decode_html(raw)

        parser = TextParser()
        parser.feed(html)
        _, text = parser.result()

        return text, encoding

    if fallback_text_path and fallback_text_path.exists():
        return (
            fallback_text_path.read_text(encoding="utf-8", errors="replace"),
            "existing-extracted-text",
        )

    return "", "missing"


def normalize_lines(text):
    lines = []

    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            lines.append(line)

    return lines


def find_start(lines):
    """
    Find the beginning of statement content.
    Returns (index, method).
    """
    patterns = [
        (r"^For immediate release$", "immediate_release"),
        (r"^For release at\b", "timed_release"),
    ]

    for pattern, method in patterns:
        for i, line in enumerate(lines):
            if re.search(pattern, line, flags=re.I):
                return i + 1, method

    # Some archive formats may not expose a release notice.
    for i, line in enumerate(lines):
        if re.search(
            r"^The Federal Open Market Committee approved the following statement",
            line,
            flags=re.I,
        ):
            return i, "committee_approval"

    for i, line in enumerate(lines):
        if re.search(
            r"^The Federal Open Market Committee decided today",
            line,
            flags=re.I,
        ):
            return i, "statement_opening"

    return None, "start_not_found"


END_PATTERNS = [
    r"^For media inquiries\b",
    r"^Implementation Note issued\b",
    r"^Statement Regarding Purchases of Treasury Securities",
    r"^Last Update:",
    r"^Last update:",
    r"^Board of Governors$",
    r"^20th Street and Constitution Avenue",
    r"^Link to Federal Reserve\b",
    r"^Federal Reserve (Facebook|Instagram|YouTube|Flickr|LinkedIn|Threads|X|Bluesky)",
    r"^Subscribe to (RSS|Email)",
    r"^About the Fed$",
    r"^News (&|and) Events$",
    r"^Press Releases?$",
    r"^Accessibility$",
    r"^Website Policies$",
    r"^Privacy Program$",
    r"^Contact$",
    r"^Publications$",
    r"^Home$",
    r"^Monetary Policy$",
    r"^Supervision (&|and) Regulation$",
    r"^Financial Stability$",
    r"^Payment Systems$",
    r"^Economic Research$",
    r"^Consumers (&|and) Communities$",
    r"^Tools and Information$",
    r"^Connect with the Board$",
    r"^Stay Connected$",
    r"^For immediate release$",
]


def clean_statement(raw_text):
    lines = normalize_lines(raw_text)

    start, start_method = find_start(lines)

    if start is None:
        return "", "REVIEW_BOUNDARY", start_method, "Could not identify statement start"

    content = lines[start:]

    # Remove common release-page controls between release notice and statement.
    while content and content[0].lower() in {
        "share", "pdf", "press release"
    }:
        content.pop(0)

    kept = []
    end_method = "end_of_document"

    for line in content:
        matched = False

        for pattern in END_PATTERNS:
            if re.search(pattern, line, flags=re.I):
                end_method = f"footer:{pattern}"
                matched = True
                break

        if matched:
            break

        kept.append(line)

    # Remove residual short navigation labels only at the very end.
    while kept and kept[-1].lower() in {
        "home", "news and events", "news & events",
        "accessibility", "board of governors",
    }:
        kept.pop()

    cleaned = "\n\n".join(kept).strip()

    if len(cleaned.split()) < 80:
        return cleaned, "REVIEW_BOUNDARY", start_method, (
            f"Cleaned text unusually short: {len(cleaned.split())} words"
        )

    if start_method == "start_not_found":
        return cleaned, "REVIEW_BOUNDARY", start_method, "Unverified start"

    return cleaned, "CLEANED", start_method, end_method


def parse_document_date(text):
    patterns = [
        r"(?:Release Date|Release date):\s*"
        r"([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
        r"\b([A-Za-z]+\s+\d{1,2},?\s+\d{4})\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, flags=re.I)
        if match:
            value = match.group(1)
            value = re.sub(r"(\d{1,2}),\s+", r"\1, ", value)
            try:
                from datetime import datetime
                for fmt in ("%B %d, %Y", "%B %d %Y"):
                    try:
                        return datetime.strptime(value, fmt).date().isoformat()
                    except ValueError:
                        pass
            except Exception:
                pass

    return ""


def main():
    with MANIFEST.open("r", encoding="utf-8-sig", newline="") as f:
        manifest = list(csv.DictReader(f))

    canonical_rows = []
    audit_rows = []

    for i, row in enumerate(manifest, start=1):
        publication_date = row.get("publication_date", "")
        url = row.get("url", "")

        html_path = ROOT / row["html_file"] if row.get("html_file") else None
        fallback_path = ROOT / row["text_file"] if row.get("text_file") else None

        raw_text, encoding = extract_source_text(html_path, fallback_path)

        cleaned, status, start_method, boundary_info = clean_statement(raw_text)

        document_date = parse_document_date(raw_text)

        if document_date and publication_date and document_date != publication_date:
            date_status = "DATE_MISMATCH"
        elif document_date:
            date_status = "DATE_MATCH"
        else:
            date_status = "DATE_NOT_PARSED"

        if "\ufffd" in raw_text:
            encoding_status = "REPLACEMENT_CHARACTER_REMAINS"
        elif encoding not in {"utf-8", "existing-extracted-text"}:
            encoding_status = f"ALTERNATE_DECODING:{encoding}"
        else:
            encoding_status = "OK"

        source_hash = sha256_text(raw_text)
        clean_hash = sha256_text(cleaned) if cleaned else ""

        text_filename = (
            f"{publication_date}_{source_hash[:10]}_canonical.txt"
        )

        text_path = CANONICAL_TEXT_DIR / text_filename

        if cleaned:
            text_path.write_text(cleaned + "\n", encoding="utf-8")

        words_raw = len(raw_text.split())
        words_clean = len(cleaned.split())

        canonical_rows.append({
            "publication_date": publication_date,
            "document_date": document_date,
            "date_status": date_status,
            "archive_year": row.get("archive_year", ""),
            "document_type": row.get("archive_document_type", ""),
            "page_title": row.get("page_title", ""),
            "source_url": url,
            "archive_source": row.get("archive_source", ""),
            "raw_text": raw_text,
            "clean_text": cleaned,
            "word_count_raw": words_raw,
            "word_count_clean": words_clean,
            "source_text_sha256": source_hash,
            "clean_text_sha256": clean_hash,
            "canonical_text_file": (
                str(text_path.relative_to(ROOT)) if cleaned else ""
            ),
            "encoding": encoding,
            "encoding_status": encoding_status,
            "quality_status": status,
        })

        audit_rows.append({
            "publication_date": publication_date,
            "document_date": document_date,
            "date_status": date_status,
            "page_title": row.get("page_title", ""),
            "word_count_raw": words_raw,
            "word_count_clean": words_clean,
            "start_method": start_method,
            "boundary_info": boundary_info,
            "encoding": encoding,
            "encoding_status": encoding_status,
            "quality_status": status,
            "source_url": url,
        })

        print(
            f"[{i:03d}/{len(manifest):03d}] "
            f"{publication_date} | raw={words_raw} | "
            f"clean={words_clean} | {status}"
        )

    if canonical_rows:
        with OUTPUT_CSV.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=list(canonical_rows[0].keys())
            )
            writer.writeheader()
            writer.writerows(canonical_rows)

    if audit_rows:
        with OUTPUT_AUDIT.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=list(audit_rows[0].keys())
            )
            writer.writeheader()
            writer.writerows(audit_rows)

    audit = Counter(row["quality_status"] for row in audit_rows)
    dates = Counter(row["date_status"] for row in audit_rows)
    encodings = Counter(row["encoding_status"] for row in audit_rows)

    print("\n" + "=" * 72)
    print("CANONICALIZATION SUMMARY")
    print("=" * 72)
    print("Documents:", len(canonical_rows))

    print("\nQuality statuses:")
    for key, value in sorted(audit.items()):
        print(f"{key:24s} {value:>5}")

    print("\nDocument date statuses:")
    for key, value in sorted(dates.items()):
        print(f"{key:24s} {value:>5}")

    print("\nEncoding statuses:")
    for key, value in sorted(encodings.items()):
        print(f"{key:40s} {value:>5}")

    print("\nCanonical CSV:", OUTPUT_CSV)
    print("Audit CSV:    ", OUTPUT_AUDIT)
    print("Text files:   ", CANONICAL_TEXT_DIR)
    print("\nRaw HTML and original extracted text were not modified.")


if __name__ == "__main__":
    main()
