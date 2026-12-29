"""Generate multi-format sample documents for the NovaPay API corpus.

Formats created:
1. novapay_release_notes_v1_to_v3.pdf  (multi-page PDF via reportlab)
2. novapay_migration_guide_v3.docx     (Word document via python-docx)
3. novapay_security_advisories.txt     (plain text advisory bulletin)
4. novapay_deprecation_policy.md       (Markdown lifecycle & SLA policy)
"""

from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "sample_docs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def build_release_notes_pdf() -> Path:
    pdf_path = OUT_DIR / "novapay_release_notes_v1_to_v3.pdf"
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Title"], fontSize=20, spaceAfter=14, textColor=colors.HexColor("#1e293b")
    )
    h2_style = ParagraphStyle(
        "H2", parent=styles["Heading2"], fontSize=13, spaceBefore=12, spaceAfter=6, textColor=colors.HexColor("#0f172a")
    )
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=10, leading=14, spaceAfter=8)

    story = []

    # Page 1: Overview & v1.0
    story.append(Paragraph("NovaPay Platform API — Release Notes (v1.0 to v3.2)", title_style))
    story.append(Paragraph("Document Category: Release Notes | Audience: Backend & Integration Engineers | Last Updated: 2026-10-15", body))
    story.append(Spacer(1, 8))
    story.append(Paragraph("1. Version 1.0 Baseline (Released 2023-03-10)", h2_style))
    story.append(Paragraph(
        "NovaPay API v1.0 introduced core REST payment endpoints for charges, refunds, and merchant balance lookups. "
        "Authentication used a static query parameter (?api_key=YOUR_KEY) or legacy header X-NP-Key. "
        "Rate limits were fixed globally at 120 requests per minute per merchant account with no burst allowance. "
        "When the limit was exceeded, v1.0 returned HTTP 429 with error code E4290 and no Retry-After header.",
        body,
    ))
    story.append(Paragraph(
        "Webhook delivery in v1.0 signed payloads using HMAC-SHA1 placed in the X-NovaPay-Sig header. "
        "Webhook retries ran only twice (at +5 minutes and +30 minutes) before marking the event as permanently failed. "
        "All monetary amounts in v1.0 were accepted as floating-point numbers (e.g., 19.99), which occasionally caused "
        "rounding discrepancies during partial multi-currency refunds.",
        body,
    ))
    story.append(Paragraph("Key v1.0 Endpoints:", h2_style))
    t1 = Table(
        [
            ["Endpoint", "Method", "Status in v3.x"],
            ["/v1/charge", "POST", "Removed (use /v3/payments)"],
            ["/v1/refund", "POST", "Removed (use /v3/payments/{id}/refunds)"],
            ["/v1/merchant/balance", "GET", "Removed (use /v3/accounts/balance)"],
            ["/v1/hooks/test", "POST", "Removed (use /v3/webhooks/ping)"],
        ],
        colWidths=[2.3 * inch, 1.0 * inch, 3.2 * inch],
    )
    t1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t1)
    story.append(PageBreak())

    # Page 2: v2.0 & v2.4
    story.append(Paragraph("2. Version 2.0 Major Release (Released 2024-06-01)", h2_style))
    story.append(Paragraph(
        "NovaPay API v2.0 standardized resource naming and removed query-string authentication. "
        "Integrations were required to send Bearer tokens via Authorization: Bearer <token>. "
        "Monetary amounts switched from floating-point values to integer minor units (for example, 1999 cents for $19.99 USD). "
        "Idempotency support was added via the optional Idempotency-Key header valid for 12 hours.",
        body,
    ))
    story.append(Paragraph(
        "Webhook signing upgraded from HMAC-SHA1 to HMAC-SHA256 in the X-NovaPay-Signature-V2 header. "
        "Rate limits moved to tier-based quotas: Standard (300 req/min), Growth (1,200 req/min), and Enterprise (5,000 req/min). "
        "Exceeding a tier quota returned HTTP 429 with error code E4291 and a Retry-After header expressed in seconds.",
        body,
    ))
    story.append(Paragraph("3. Version 2.4 Update (Released 2025-02-18)", h2_style))
    story.append(Paragraph(
        "Version 2.4 introduced soft deprecation warnings for X-NovaPay-Signature-V2 via the Deprecation HTTP response header. "
        "It also added regional settlement routing for EU and India corridors (settlement_region field on /v2/payouts). "
        "Version 2.4 introduced a breaking fix for duplicate webhook events: event_id format changed from numeric integers "
        "to UUIDv4 strings when header X-NovaPay-Event-Format: uuid was enabled.",
        body,
    ))
    story.append(PageBreak())

    # Page 3: v3.0 & v3.2
    story.append(Paragraph("4. Version 3.0 Breaking Release (Released 2026-01-15)", h2_style))
    story.append(Paragraph(
        "NovaPay API v3.0 consolidates charges, authorizations, and captures under the unified /v3/payments resource. "
        "Breaking change: static long-lived API keys are no longer accepted on /v3/* endpoints. Clients must authenticate "
        "using short-lived OAuth2 Client Credentials JWTs passed in Authorization: Bearer <jwt> with a maximum lifetime of 60 minutes, "
        "plus the mandatory X-NovaPay-Client-Id header.",
        body,
    ))
    story.append(Paragraph(
        "Breaking change: Idempotency-Key is now MANDATORY on all POST and PATCH requests under /v3/payments and /v3/payouts. "
        "Omitting Idempotency-Key returns HTTP 400 with error code E4007 (missing_idempotency_key). "
        "The idempotency window expanded from 12 hours (v2.x) to 24 hours (v3.x).",
        body,
    ))
    story.append(Paragraph(
        "Breaking change: Webhook signatures in v3.0 require X-NovaPay-Signature-V3 using HMAC-SHA256 with a timestamped payload "
        "format (t=<unix_ts>,v1=<hex_digest>). Receiving servers must reject signatures older than 300 seconds to prevent replay attacks. "
        "Webhook retry schedules expanded to exponential backoff across 6 attempts over 24 hours.",
        body,
    ))
    story.append(Paragraph("5. Version 3.2 Minor Release (Released 2026-09-04)", h2_style))
    story.append(Paragraph(
        "Version 3.2 updated rate limits and pagination rules. Standard tier increased from 300 req/min to 600 req/min, "
        "Growth increased from 1,200 req/min to 2,500 req/min, and Enterprise supports custom burst quotas up to 10,000 req/min. "
        "Offset pagination (?page=2&limit=50) was deprecated in favor of cursor pagination (?cursor=<opaque>&limit=50) and returns "
        "warning code W204 when offset parameters are supplied.",
        body,
    ))
    story.append(Paragraph(
        "Version 3.2 also standardized error envelopes across all endpoints to include request_id, error_code, message, doc_url, "
        "and api_version fields. Note that error code E4291 (tier quota exceeded) continues to be returned for HTTP 429, while "
        "a new code E4295 indicates account-level burst protection throttling.",
        body,
    ))

    doc.build(story)
    return pdf_path


def build_migration_guide_docx() -> Path:
    docx_path = OUT_DIR / "novapay_migration_guide_v3.docx"
    doc = Document()
    doc.add_heading("NovaPay API v2.x to v3.x Migration Guide", level=1)
    doc.add_paragraph("Document Category: Migration Guide | Target Version: v3.0 – v3.2 | Owner: Developer Platform Team")

    doc.add_heading("1. Pre-Migration Checklist", level=2)
    doc.add_paragraph(
        "Before switching production traffic from NovaPay API v2.x to v3.x, verify that your runtime uses Python 3.10+, "
        "Node.js 18+, or Go 1.21+ with TLS 1.2 or higher. Older SDK versions below novapay-python 3.0.0 and @novapay/node 3.0.0 "
        "cannot automatically refresh 60-minute OAuth2 JWT tokens or attach mandatory Idempotency-Key headers."
    )

    doc.add_heading("2. Authentication Migration (v2 Bearer Key to v3 OAuth2 JWT)", level=2)
    doc.add_paragraph(
        "In v2.x, clients passed a static API key in Authorization: Bearer <static_key>. In v3.x, static API keys are rejected "
        "with HTTP 401 and error code E4012 (legacy_key_not_supported). Exchange your client credentials at POST /v3/oauth/token "
        "with grant_type=client_credentials to obtain a short-lived JWT valid for 3600 seconds (60 minutes). Every v3 API call must "
        "include both Authorization: Bearer <jwt> and X-NovaPay-Client-Id: <client_id>."
    )

    doc.add_heading("3. Endpoint & Payload Changes", level=2)
    table = doc.add_table(rows=5, cols=3)
    table.style = "Table Grid"
    headers = ["v2.x Endpoint / Field", "v3.x Replacement", "Notes"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    rows_data = [
        ("POST /v2/charges", "POST /v3/payments", "Adds capture_mode ('auto' or 'manual'); Idempotency-Key mandatory."),
        ("POST /v2/refunds", "POST /v3/payments/{id}/refunds", "Amount must be integer minor units; currency must match payment."),
        ("GET /v2/transactions?page=N", "GET /v3/payments?cursor=C", "Offset pagination deprecated in v3.2 (triggers warning W204)."),
        ("event_id (numeric integer)", "event_id (UUIDv4 string)", "All webhook events now emit UUIDv4 identifiers."),
    ]
    for r_idx, row in enumerate(rows_data, start=1):
        for c_idx, val in enumerate(row):
            table.rows[r_idx].cells[c_idx].text = val

    doc.add_heading("4. Idempotency-Key Requirements", level=2)
    doc.add_paragraph(
        "All mutating payment and payout requests (POST and PATCH on /v3/payments and /v3/payouts) require a unique "
        "Idempotency-Key header up to 128 ASCII characters (UUIDv4 recommended). Reusing the same key with a different JSON payload "
        "returns HTTP 409 error code E4093 (idempotency_payload_mismatch). Missing keys return HTTP 400 error code E4007. "
        "Cached idempotency records are retained for 24 hours in v3.x compared to 12 hours in v2.x."
    )

    doc.add_heading("5. Webhook Signature Verification Upgrade", level=2)
    doc.add_paragraph(
        "Replace X-NovaPay-Signature-V2 verification with X-NovaPay-Signature-V3. Parse the header into timestamp t and digest v1 "
        "(format: t=<unix_timestamp>,v1=<hmac_sha256_hex>). Reconstruct the signed string as '<t>.<raw_request_body>' and compute "
        "HMAC-SHA256 using your webhook signing secret. Compare digests using a constant-time comparison function and reject any "
        "webhook where |now - t| > 300 seconds."
    )

    doc.add_heading("6. Error Code Reference (Common Migration Errors)", level=2)
    doc.add_paragraph(
        "E4007 (HTTP 400): Missing mandatory Idempotency-Key header on v3 POST/PATCH payment or payout requests.\n"
        "E4012 (HTTP 401): Static v2 API key sent to a v3 endpoint; switch to OAuth2 JWT + X-NovaPay-Client-Id.\n"
        "E4093 (HTTP 409): Idempotency-Key reused with a modified request body within the 24-hour window.\n"
        "E4291 (HTTP 429): Tier rate-limit quota exceeded; respect the Retry-After header in seconds.\n"
        "E4295 (HTTP 429): Account-level burst protection triggered (introduced in v3.2).\n"
        "W204 (Warning Header): Deprecated offset pagination parameter used on v3.2 list endpoints."
    )

    doc.save(str(docx_path))
    return docx_path


def build_security_advisories_txt() -> Path:
    txt_path = OUT_DIR / "novapay_security_advisories.txt"
    content = """NOVAPAY SECURITY ADVISORIES BULLETIN
Document Category: Security Advisory | Scope: API v1.x, v2.x, v3.x
Last Updated: 2026-10-20

--------------------------------------------------------------------
ADVISORY: CVE-2025-4189 (CRITICAL) — Static API Key Leakage via Logs
Affected Versions: NovaPay API v1.0 – v1.9, SDK novapay-python < 2.2.0
Published: 2025-07-11
Summary:
Passing ?api_key= as a URL query parameter caused merchant API keys to be
recorded verbatim in reverse proxy access logs, CDN logs, and HTTP Referer
headers. This affects all v1.x integrations still using query-string auth.
Remediation:
1. Disable query-string authentication immediately in the Merchant Console.
2. Rotate any key used with v1.x before 2025-08-31.
3. Migrate to v3.x OAuth2 Client Credentials JWTs (60-minute expiry).

--------------------------------------------------------------------
ADVISORY: CVE-2025-6802 (HIGH) — Webhook Replay via Unbound Timestamp
Affected Versions: NovaPay API v2.0 – v2.4 (X-NovaPay-Signature-V2)
Published: 2025-11-03
Summary:
The v2 webhook header X-NovaPay-Signature-V2 computed HMAC-SHA256 only over
the raw JSON body without binding a timestamp. Attackers who captured a valid
webhook payload could replay it indefinitely against endpoints that lacked
deduplication on event_id.
Remediation:
Upgrade to X-NovaPay-Signature-V3 (released in v3.0), which signs the string
"<unix_ts>.<raw_body>" and enforces a 300-second replay tolerance window.
If temporarily remaining on v2.4, enable strict deduplication on event_id
and migrate event_id parsers to UUIDv4.

--------------------------------------------------------------------
ADVISORY: TLS-2026-01 — End of TLS 1.0 and TLS 1.1 Support
Affected Versions: All NovaPay API versions (v1.x, v2.x, v3.x)
Effective Date: 2026-04-01
Summary:
As of April 1, 2026, all NovaPay edge gateways reject connections using
TLS 1.0 and TLS 1.1. Only TLS 1.2 (minimum) and TLS 1.3 (recommended) are
accepted. Clients using older cipher suites will fail during the TLS handshake.

--------------------------------------------------------------------
ADVISORY: TOKEN-2026-04 — Mandatory Webhook Signing Secret Rotation
Affected Versions: NovaPay API v2.x and v3.x
Published: 2026-08-14
Summary:
Webhook signing secrets older than 180 days must be rotated using dual-secret
rollover in the Merchant Console. Dual-secret mode keeps both the previous
and newly generated secret active for 48 hours so zero webhooks are dropped
during deployment.
"""
    txt_path.write_text(content, encoding="utf-8")
    return txt_path


def build_deprecation_policy_md() -> Path:
    md_path = OUT_DIR / "novapay_deprecation_policy.md"
    content = """# NovaPay API Deprecation, Lifecycle & Support Policy

**Document Category:** Policy  
**Applies To:** API v1.x, v2.x, v3.x  
**Effective Date:** 2026-01-15  

## 1. Version Lifecycle Stages

Every major NovaPay API version progresses through four stages:

1. **General Availability (GA):** Actively developed, receives new features, security patches, and full SLA coverage.
2. **Maintenance Mode:** Receives only critical security and bug fixes; no new features added.
3. **Deprecated:** Still operational, emits `Deprecation: true` and `Sunset: <HTTP-date>` headers. Merchants receive email reminders 180, 90, 30, and 7 days before sunset.
4. **End-of-Life (EOL / Sunset):** Requests return `HTTP 410 Gone` with error code `E4100`.

## 2. Official Sunset Schedule

| API Version | Status | Deprecation Announced | End-of-Life (Sunset) Date | Notes |
| --- | --- | --- | --- | --- |
| v1.x | End-of-Life (EOL) | 2024-06-01 | 2025-12-31 | Shut down; returns HTTP 410 (`E4100`). |
| v2.x (v2.0 – v2.4) | Deprecated | 2026-01-15 | 2027-06-30 | Maintenance security patches only until sunset. |
| v3.x (v3.0 – v3.2) | General Availability | — | Active (no sunset set) | Recommended for all new integrations. |

## 3. SLA & Support Windows

- **Standard Tier:** 99.9% monthly uptime SLA; email support during business hours (24-hour first response).
- **Growth Tier:** 99.95% monthly uptime SLA; priority support (4-hour first response).
- **Enterprise Tier:** 99.99% monthly uptime SLA; 24/7 dedicated Slack/on-call escalation (30-minute critical response).
- **Legacy v2.x Exception:** Starting 2027-01-01, latency SLAs are waived for traffic still targeting `/v2/*` endpoints, although security patches continue until the 2027-06-30 sunset.

## 4. Frequently Asked Questions

**Can merchants request a v2.x sunset extension past June 30, 2027?**  
Enterprise Tier merchants with signed migration plans may request a single 90-day extension (ending September 30, 2027) by submitting a waiver at least 60 days before the sunset date. Standard and Growth tiers are not eligible for extensions.

**What happens to stored webhooks if our endpoint returns HTTP 500 during migration?**  
On v3.x, failed webhooks are retried with exponential backoff across 6 attempts over 24 hours. After 24 hours, events enter the Dead-Letter Queue (DLQ) and remain manually replayable for 14 days via the Merchant Console.

**Does NovaPay deprecate minor versions independently?**  
No. Deprecation and sunset dates apply at the major version level (v1.x, v2.x, v3.x). However, individual features such as offset pagination in v3.2 may emit non-breaking warning headers (e.g., `W204`) ahead of a future major release.
"""
    md_path.write_text(content, encoding="utf-8")
    return md_path


if __name__ == "__main__":
    created = [
        build_release_notes_pdf(),
        build_migration_guide_docx(),
        build_security_advisories_txt(),
        build_deprecation_policy_md(),
    ]
    for p in created:
        print(f"Created: {p} ({p.stat().st_size:,} bytes)")
