#!/usr/bin/env python3

import csv
import hashlib
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from html.parser import HTMLParser
from email.message import Message


ROOT = Path(__file__).resolve().parent
INDEX = ROOT / "data/processed/fomc/federal_reserve_archive_index.csv"

HTML_DIR = ROOT / "data/raw/fomc/fed_official/statements/html"
TEXT_DIR = ROOT / "data/raw/fomc/fed_official/statements/text"
MANIFEST = ROOT / "data/processed/fomc/download_manifest.csv"

TIMEOUT = 35
RETRIES = 3
REQUEST_DELAY = 0.5

USER_AGENT = (
    "POLARIS-Research/1.0 "
    "(academic research; FOMC statement archive acquisition)"
)


class VisibleTextParser(HTMLParser):
    """Extract visible page text, preferring main/article content."""

    SKIP_TAGS = {
        "script", "style", "noscript", "svg", "iframe",
        "form", "button", "select", "option"
    }

    MAIN_TAGS = {"main", "article"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.body_parts = []
        self.main_parts = []
        self.skip_depth = 0
        self.main_depth = 0
        self.in_title = False
        self.body_started = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "title":
            self.in_title = True

        if tag == "body":
            self.body_started = True

        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
            return

        if self.skip_depth:
            return

        classes = attrs.get("class", "")
        element_id = attrs.get("id", "")

        is_main = (
            tag in self.MAIN_TAGS
            or element_id.lower() in {"content", "main-content", "main"}
            or any(
                token in classes.lower()
                for token in ("main-content", "article-content", "content-main")
            )
        )

        if is_main:
            self.main_depth += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

        if tag in self.SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
            return

        if self.skip_depth:
            return

        if tag in self.MAIN_TAGS and self.main_depth:
            self.main_depth -= 1

        # Closing a div or section may close a main-content container.
        # Main depth is also reset safely at the end of the document.

    def handle_data(self, data):
        text = re.sub(r"\s+", " ", data).strip()
        if not text:
            return

        if self.in_title:
            self.title_parts.append(text)

        if self.skip_depth:
            return

        self.body_parts.append(text)

        if self.main_depth:
            self.main_parts.append(text)

    def result(self):
        title = " ".join(self.title_parts).strip()

        main_text = "\n".join(self.main_parts)
        body_text = "\n".join(self.body_parts)

        # Use main/article content only when it is substantial.
        text = main_text if len(main_text) >= 800 else body_text

        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = text.strip()

        return title, text


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def safe_filename(publication_date, url):
    url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()[:10]
    return f"{publication_date}_{url_hash}"


def get_charset(headers):
    try:
        content_type = headers.get("Content-Type", "")
        message = Message()
        message["content-type"] = content_type
        return message.get_content_charset() or "utf-8"
    except Exception:
        return "utf-8"


def download_url(url):
    last_error = None

    for attempt in range(1, RETRIES + 1):
        request = Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,*/*",
            },
        )

        try:
            with urlopen(request, timeout=TIMEOUT) as response:
                status = response.status
                headers = response.headers
                final_url = response.geturl()
                raw = response.read()

                return {
                    "status": status,
                    "headers": headers,
                    "final_url": final_url,
                    "raw": raw,
                    "error": "",
                }

        except HTTPError as exc:
            last_error = f"HTTP {exc.code}: {exc.reason}"

            # Retry transient server/rate-limit responses.
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                break

        except (URLError, TimeoutError, OSError) as exc:
            last_error = str(exc)

        if attempt < RETRIES:
            time.sleep(2 ** attempt)

    return {
        "status": "",
        "headers": None,
        "final_url": "",
        "raw": b"",
        "error": last_error or "Unknown download error",
    }


def validate_document(title, text, status, content_type):
    if status != 200:
        return "HTTP_ERROR"

    if content_type and "html" not in content_type.lower():
        return "NON_HTML_RESPONSE"

    if not text or len(text) < 250:
        return "EMPTY_OR_TOO_SHORT"

    combined = f"{title}\n{text}".lower()

    has_fomc_reference = (
        "fomc" in combined
        or "federal open market committee" in combined
    )

    has_statement_reference = (
        "statement" in combined
        or "monetary policy" in combined
    )

    if has_fomc_reference and has_statement_reference:
        return "VALIDATED_CANDIDATE"

    return "REVIEW_REQUIRED"


def load_index():
    if not INDEX.exists():
        raise FileNotFoundError(f"Archive index not found: {INDEX}")

    with INDEX.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    required = {
        "archive_year",
        "publication_date",
        "link_text",
        "url",
        "archive_source",
        "date_status",
        "document_type",
    }

    if not rows:
        raise ValueError("Archive index is empty.")

    missing = required - set(rows[0].keys())
    if missing:
        raise ValueError(f"Archive index missing columns: {sorted(missing)}")

    return rows


def main():
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)

    rows = load_index()

    # Deduplicate exact URLs while preserving the first archive record.
    unique_rows = []
    seen_urls = set()

    for row in rows:
        url = row["url"].strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        unique_rows.append(row)

    print("=" * 72)
    print("POLARIS — OFFICIAL FOMC STATEMENT ACQUISITION")
    print("=" * 72)
    print(f"Archive candidates: {len(rows)}")
    print(f"Unique URLs:        {len(unique_rows)}")
    print(f"HTML output:        {HTML_DIR}")
    print(f"Text output:        {TEXT_DIR}")
    print()

    manifest_rows = []

    for i, row in enumerate(unique_rows, start=1):
        publication_date = row["publication_date"].strip()
        url = row["url"].strip()

        filename = safe_filename(publication_date, url)
        html_path = HTML_DIR / f"{filename}.html"
        text_path = TEXT_DIR / f"{filename}.txt"

        print(
            f"[{i:03d}/{len(unique_rows):03d}] "
            f"{publication_date} | {url}"
        )

        result = download_url(url)

        http_status = result["status"]
        final_url = result["final_url"]
        error = result["error"]
        title = ""
        extracted_text = ""
        content_type = ""
        html_hash = ""
        text_hash = ""
        validation_status = "HTTP_ERROR"

        if result["raw"]:
            raw = result["raw"]
            html_hash = sha256_bytes(raw)

            # Preserve the downloaded response bytes unchanged.
            html_path.write_bytes(raw)

            headers = result["headers"]
            content_type = headers.get("Content-Type", "") if headers else ""
            charset = get_charset(headers) if headers else "utf-8"

            try:
                html_string = raw.decode(charset, errors="replace")
            except LookupError:
                html_string = raw.decode("utf-8", errors="replace")

            parser = VisibleTextParser()

            try:
                parser.feed(html_string)
                title, extracted_text = parser.result()
            except Exception as exc:
                error = f"HTML parsing error: {exc}"

            if extracted_text:
                text_path.write_text(
                    extracted_text + "\n",
                    encoding="utf-8",
                )
                text_hash = hashlib.sha256(
                    extracted_text.encode("utf-8")
                ).hexdigest()

            validation_status = validate_document(
                title=title,
                text=extracted_text,
                status=http_status,
                content_type=content_type,
            )

        print(
            f"    HTTP={http_status or 'FAILED'} | "
            f"words={len(extracted_text.split())} | "
            f"validation={validation_status}"
        )

        if error:
            print(f"    Detail: {error}")

        manifest_rows.append({
            "archive_year": row["archive_year"],
            "publication_date": publication_date,
            "link_text": row["link_text"],
            "url": url,
            "final_url": final_url,
            "archive_source": row["archive_source"],
            "archive_date_status": row["date_status"],
            "archive_document_type": row["document_type"],
            "http_status": http_status,
            "content_type": content_type,
            "page_title": title,
            "html_file": str(html_path.relative_to(ROOT)) if result["raw"] else "",
            "text_file": str(text_path.relative_to(ROOT)) if extracted_text else "",
            "word_count": len(extracted_text.split()),
            "character_count": len(extracted_text),
            "html_sha256": html_hash,
            "text_sha256": text_hash,
            "validation_status": validation_status,
            "error": error,
        })

        time.sleep(REQUEST_DELAY)

    fieldnames = list(manifest_rows[0].keys())

    with MANIFEST.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    counts = {}
    for row in manifest_rows:
        status = row["validation_status"]
        counts[status] = counts.get(status, 0) + 1

    print()
    print("=" * 72)
    print("ACQUISITION SUMMARY")
    print("=" * 72)

    for status, count in sorted(counts.items()):
        print(f"{status:24s} {count:>5}")

    print()
    print(f"Manifest: {MANIFEST}")
    print(f"Downloaded HTML: {sum(bool(r['html_file']) for r in manifest_rows)}")
    print(f"Extracted text:  {sum(bool(r['text_file']) for r in manifest_rows)}")
    print("Original GitHub corpus was not modified.")


if __name__ == "__main__":
    main()
