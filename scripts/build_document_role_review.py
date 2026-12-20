from pathlib import Path
import re
import pandas as pd

ROOT = Path(__file__).resolve().parent
REC = ROOT / "data/processed/fomc/reconciliation"
PROC = ROOT / "data/processed"
OUT = PROC / "fomc/reconciliation"
OUT.mkdir(parents=True, exist_ok=True)

REGISTRY = OUT / "unique_communication_documents.csv"
CLASSIFICATION = OUT / "document_classification_review.csv"
EVENTS = OUT / "monetary_events.csv"

OUTPUT = OUT / "document_role_review.csv"
AUDIT = OUT / "document_role_review_audit.csv"

def read_csv(path, required=True):
    if not path.exists():
        if required:
            raise FileNotFoundError(f"Required input not found: {path}")
        return pd.DataFrame()
    return pd.read_csv(path, dtype={"publication_date": "string"}, low_memory=False)

def norm_col(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")

def find_col(df, candidates):
    lookup = {norm_col(c): c for c in df.columns}
    for candidate in candidates:
        if norm_col(candidate) in lookup:
            return lookup[norm_col(candidate)]
    return None

def coalesce_columns(df, candidates, default=""):
    cols = [find_col(df, [c]) for c in candidates]
    cols = [c for c in cols if c is not None]
    if not cols:
        return pd.Series(default, index=df.index, dtype="object")
    result = df[cols[0]].copy()
    for col in cols[1:]:
        result = result.replace(r"^\s*$", pd.NA, regex=True).fillna(df[col])
    return result.fillna(default)

def clean_string(value):
    if pd.isna(value):
        return ""
    return str(value).strip()

def has_any(text, patterns):
    return any(re.search(pattern, text, flags=re.I) for pattern in patterns)

registry = read_csv(REGISTRY)
classification = read_csv(CLASSIFICATION, required=False)
events = read_csv(EVENTS)

if "document_id" not in registry.columns:
    raise KeyError(
        "The unique document registry must contain document_id. "
        f"Found columns: {list(registry.columns)}"
    )

if "document_id" in classification.columns:
    # Bring across classification fields without duplicating registry columns.
    wanted = [
        "document_id",
        "classification_candidate",
        "candidate_classification",
        "classification_evidence",
        "review_status",
        "reviewed_classification",
        "review_notes",
    ]
    keep = [c for c in wanted if c in classification.columns]
    classification = classification[keep].drop_duplicates("document_id")
    overlap = [
        c for c in classification.columns
        if c != "document_id" and c in registry.columns
    ]
    classification = classification.drop(columns=overlap)
    df = registry.merge(classification, on="document_id", how="left")
else:
    df = registry.copy()

# Normalize important source fields while preserving the original columns.
df["publication_date"] = pd.to_datetime(
    coalesce_columns(df, ["publication_date", "document_date"]),
    errors="coerce"
).dt.strftime("%Y-%m-%d")

df["review_title"] = coalesce_columns(
    df, ["title", "page_title", "link_text", "document_title"]
).map(clean_string)

df["review_source_type"] = coalesce_columns(
    df, ["source_type", "preferred_source_type", "source_preference"]
).map(clean_string)

df["review_candidate_classification"] = coalesce_columns(
    df,
    [
        "classification_candidate",
        "candidate_classification",
        "document_type_candidate",
        "proposed_classification",
        "document_type",
    ],
).map(clean_string)

df["review_classification_evidence"] = coalesce_columns(
    df, ["classification_evidence", "evidence", "classification_reason"]
).map(clean_string)

# Use available document text if it exists. Some registry versions intentionally
# contain metadata only, so title/evidence remain available as fallback.
text = coalesce_columns(
    df,
    [
        "clean_text",
        "normalized_text",
        "raw_text",
        "document_text",
        "text",
        "content",
    ],
)
df["review_text_available"] = text.map(lambda x: bool(clean_string(x)))
df["_review_text"] = (
    df["review_title"].fillna("") + " " +
    df["review_classification_evidence"].fillna("") + " " +
    text.fillna("").astype(str)
).str.lower()

# Join the USMPD event schedule by exact publication date only.
event_date_col = find_col(events, ["Date", "event_date", "event_date_normalized"])
unscheduled_col = find_col(events, ["Unscheduled", "unscheduled_original"])

if event_date_col is None:
    raise KeyError(f"Could not find event date in {EVENTS}: {list(events.columns)}")
if unscheduled_col is None:
    raise KeyError(f"Could not find Unscheduled flag in {EVENTS}: {list(events.columns)}")

event_schedule = pd.DataFrame({
    "publication_date": pd.to_datetime(events[event_date_col], errors="coerce").dt.strftime("%Y-%m-%d"),
    "_unscheduled": pd.to_numeric(events[unscheduled_col], errors="coerce"),
}).dropna(subset=["publication_date"])

schedule_by_date = (
    event_schedule.groupby("publication_date")["_unscheduled"]
    .agg(
        event_count="size",
        unscheduled_count=lambda x: int((x == 1).sum()),
        scheduled_count=lambda x: int((x == 0).sum()),
    )
    .reset_index()
)

df = df.merge(schedule_by_date, on="publication_date", how="left")
df["event_schedule_status"] = "NO_EXACT_DATE_MATCH"
df.loc[df["event_count"].notna(), "event_schedule_status"] = "SCHEDULED"
df.loc[
    (df["event_count"].fillna(0) > 0) &
    (df["unscheduled_count"].fillna(0) > 0),
    "event_schedule_status"
] = "UNSCHEDULED"

# Conservative genre proposals. Topic words alone never determine document role.
def propose_role(row):
    title = clean_string(row["review_title"]).lower()
    body = clean_string(row["_review_text"]).lower()
    date = clean_string(row["publication_date"])
    combined = f"{title} {body}"

    # Administrative notices are identified by their specific purpose, not
    # merely because they mention a future statement or meeting.
    if (
        date == "2013-03-13"
        or has_any(title, [
            r"time changes?",
            r"change in (the )?time",
            r"statement release time",
            r"news conference.*time",
            r"schedule.*fomc statement",
        ])
    ):
        return "ADMINISTRATIVE_COMMUNICATION", "Explicit administrative/timing notice"

    # A distinct supplemental document, not an ordinary statement discussing
    # balance-sheet normalization.
    if has_any(title, [
        r"policy normalization principles and plans",
        r"principles and plans for policy normalization",
    ]):
        return "SUPPLEMENTARY_POLICY_DOCUMENT", "Title identifies a separate normalization document"

    # A statement remains a statement even when it discusses liquidity,
    # emergency actions, or swap facilities.
    statement_signal = has_any(title, [
        r"\bfomc statement\b",
        r"federal open market committee.*statement",
        r"statement.*federal open market committee",
    ])

    if statement_signal:
        return "FOMC_STATEMENT", "Title identifies an FOMC statement"

    # Dedicated liquidity/swap communications only: require explicit
    # announcement language, known dedicated dates, or specific facility names.
    dedicated_liquidity = (
        date in {"2008-03-11", "2010-05-09", "2010-05-10", "2010-12-21"}
        or has_any(title, [
            r"term securities lending facility",
            r"temporary u\.?s\.? dollar liquidity",
            r"dollar liquidity swap",
            r"central bank liquidity swap",
            r"liquidity swap arrangement",
            r"swap arrangement.*bank of japan",
        ])
        or has_any(combined, [
            r"term securities lending facility \(tslf\)",
            r"temporary u\.?s\.? dollar liquidity swap arrangement",
            r"central bank dollar liquidity swap",
        ])
    )

    if dedicated_liquidity:
        return "LIQUIDITY_ANNOUNCEMENT", "Dedicated facility/swap communication candidate"

    # The candidate classifier is retained as evidence but does not override
    # stronger genre evidence or turn topic mentions into a new genre.
    candidate = clean_string(row["review_candidate_classification"]).upper()
    if "FOMC_POLICY_STATEMENT_CANDIDATE" in candidate:
        return "FOMC_STATEMENT", "Conservative proposal from statement candidate label"

    if has_any(title, [
        r"\bfomc\b",
        r"federal open market committee",
    ]):
        return "FOMC_STATEMENT", "Title references FOMC; manual confirmation required"

    return "OTHER_UNRESOLVED", "Insufficient genre evidence; manual review required"

proposals = df.apply(propose_role, axis=1, result_type="expand")
df["document_role_proposed"] = proposals[0]
df["role_proposal_reason"] = proposals[1]

# Schedule status and policy-action context are separate from document genre.
df["policy_action_context_proposed"] = "UNKNOWN"
df.loc[df["event_schedule_status"] == "SCHEDULED", "policy_action_context_proposed"] = "SCHEDULED_EVENT"
df.loc[df["event_schedule_status"] == "UNSCHEDULED", "policy_action_context_proposed"] = "UNSCHEDULED_EVENT"

# Topic flags: descriptive indicators only, not document-role labels.
topic_patterns = {
    "topic_inflation": [
        r"\binflation\b", r"\bprice stability\b", r"\bprices?\b",
        r"\bprice pressures?\b", r"\bconsumer prices?\b",
    ],
    "topic_liquidity": [
        r"\bliquidity\b", r"\bmarket functioning\b",
        r"\bterm securities lending facility\b", r"\bswap lines?\b",
    ],
    "topic_normalization": [
        r"\bnormalization\b", r"\bnormalisation\b",
        r"\bbalance sheet runoff\b", r"\breinvestment\b",
    ],
    "topic_financial_stability": [
        r"\bfinancial stability\b", r"\bfinancial markets?\b",
        r"\bmarket stress\b", r"\bfinancial conditions\b",
    ],
    "topic_employment_growth": [
        r"\bemployment\b", r"\blabor market\b", r"\blabour market\b",
        r"\beconomic growth\b", r"\beconomic activity\b",
    ],
    "topic_forward_guidance": [
        r"\bforward guidance\b", r"\bfor some time\b",
        r"\bremain accommodative\b", r"\bdata dependent\b",
        r"\bexpected to maintain\b",
    ],
}

for col, patterns in topic_patterns.items():
    df[col] = df["_review_text"].map(lambda t: int(has_any(t, patterns)))

# Manual review fields are deliberately blank/pending. Do not treat proposals
# as verified labels in downstream modelling.
df["review_decision"] = "PENDING"
df["reviewed_document_role"] = ""
df["review_notes_user"] = ""

# Helpful review ordering: unresolved first, then date and title.
role_order = {
    "OTHER_UNRESOLVED": 0,
    "LIQUIDITY_ANNOUNCEMENT": 1,
    "ADMINISTRATIVE_COMMUNICATION": 2,
    "SUPPLEMENTARY_POLICY_DOCUMENT": 3,
    "FOMC_STATEMENT": 4,
}
df["_role_order"] = df["document_role_proposed"].map(role_order).fillna(9)
df = df.sort_values(
    ["_role_order", "publication_date", "review_title"],
    na_position="last"
)

# Preserve original source columns plus review fields.
review_columns = [
    "document_id",
    "publication_date",
    "review_title",
    "review_source_type",
    "review_candidate_classification",
    "review_classification_evidence",
    "document_role_proposed",
    "role_proposal_reason",
    "event_schedule_status",
    "event_count",
    "policy_action_context_proposed",
    "review_text_available",
    *topic_patterns.keys(),
    "review_decision",
    "reviewed_document_role",
    "review_notes_user",
]
review_columns = [c for c in review_columns if c in df.columns]

# Include source provenance and original classification fields for auditability.
extra_columns = [
    c for c in [
        "source_record_id", "source_path", "source_filename_date",
        "date_correction_applied", "date_correction_reason",
        "word_count", "quality_status", "text_sha256",
        "classification_candidate", "review_status",
    ]
    if c in df.columns and c not in review_columns
]

df[review_columns + extra_columns].to_csv(OUTPUT, index=False)

audit_rows = [
    ("unique_documents", len(df)),
    ("unique_document_ids", df["document_id"].nunique()),
    ("documents_with_exact_event_date", int(df["event_schedule_status"].ne("NO_EXACT_DATE_MATCH").sum())),
    ("documents_without_exact_event_date", int(df["event_schedule_status"].eq("NO_EXACT_DATE_MATCH").sum())),
    ("documents_with_text_field", int(df["review_text_available"].sum())),
    ("documents_without_text_field", int((~df["review_text_available"]).sum())),
    ("pending_manual_reviews", int(df["review_decision"].eq("PENDING").sum())),
]

for role, count in df["document_role_proposed"].value_counts(dropna=False).items():
    audit_rows.append((f"proposed_role__{role}", int(count)))

for status, count in df["event_schedule_status"].value_counts(dropna=False).items():
    audit_rows.append((f"event_schedule__{status}", int(count)))

for topic in topic_patterns:
    audit_rows.append((f"{topic}__present", int(df[topic].sum())))

pd.DataFrame(audit_rows, columns=["metric", "value"]).to_csv(AUDIT, index=False)

print("=" * 78)
print("DOCUMENT ROLE REVIEW REGISTRY")
print("=" * 78)
print(f"Unique documents: {len(df)}")
print(f"Documents with exact event-date match: {int(df['event_schedule_status'].ne('NO_EXACT_DATE_MATCH').sum())}")
print(f"Documents without exact event-date match: {int(df['event_schedule_status'].eq('NO_EXACT_DATE_MATCH').sum())}")
print(f"Documents with usable text field: {int(df['review_text_available'].sum())}")
print("\nPROPOSED DOCUMENT ROLES")
print(df["document_role_proposed"].value_counts(dropna=False).to_string())
print("\nEVENT SCHEDULE STATUS")
print(df["event_schedule_status"].value_counts(dropna=False).to_string())
print("\nTOPIC FLAGS")
for topic in topic_patterns:
    print(f"{topic}: {int(df[topic].sum())}")
print("\nOutputs:")
print(OUTPUT)
print(AUDIT)
print("\nIMPORTANT: proposed roles are unverified. Complete the manual review columns.")
