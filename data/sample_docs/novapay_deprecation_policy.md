# NovaPay API Deprecation, Lifecycle & Support Policy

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
