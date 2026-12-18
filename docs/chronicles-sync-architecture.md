# MLRIT Chronicles — Editorial Management & D1 ↔ PostgreSQL Synchronization

## 1. Single Publishing Source of Truth

The Chronicles editorial system splits ingestion from editorial authority cleanly:

- **Cloudflare D1 (`services/chronicles-worker/`)** is the **automated discovery & ingestion buffer**. It collects external press/RSS/hackathon candidates on schedule, enforces the 6 approved categories + deduplication + prompt-injection guardrails, holds ambiguous/low-confidence candidates in `review`, and serves verified public candidates via `GET /api/news` and `GET /api/archive`.
- **Payload CMS PostgreSQL (`payload/collections/ChroniclesNews.ts`, collection slug `chronicles-news`)** is the **authoritative editorial source of truth** for moderation, overrides, featuring, archiving, suppression, and official campus submissions (`origin = 'official_submission'`).

### Precedence Rules During Website Rendering (`mergeEditorialAndWorkerFeeds`)

1. Any article whose `status` in PostgreSQL is `rejected` suppresses matching Worker items (`canonicalUrl`, `sourceUrl`, or `fingerprint`).
2. Any article whose `status` in PostgreSQL is `pending_review` is never auto-published on `/chronicles`.
3. Any `approved`, `published`, or `official_submission` document in PostgreSQL overrides matching Worker items (updated title, corrected category, cover featuring via `featuredOnCover`, verified `viewsCount`) and triggers `revalidatePath('/chronicles')` immediately on save.
4. Worker items not overridden or suppressed by PostgreSQL publish automatically only when classification confidence meets threshold (`decision === 'publish'`) and belong to one of the 6 approved categories.

## 2. Role-Based Access Control (RBAC)

Reuses Payload's existing `Users` authentication and role split:
- `owner` accounts have full access to `ChroniclesNews` and can grant/revoke editor access.
- `editor` accounts gain `ChroniclesNews` access ONLY when either `canEditChronicles === true` or `'chronicles/overview'` is in their allowed `sections` list (`lib/content/visibility.ts` + `payload/access.ts`).
- Unauthenticated public requests to `/api/chronicles-news` can only read `approved`, `published`, and `archived` items; `pending_review`, `rejected`, and moderation states stay private to authorized editors.

## 3. Keeping D1 and PostgreSQL Synchronized

- **Worker → CMS (Automated Candidates):** When `MLRIT_OFFICIAL_NEWS_FEED_URL` / sync webhook is enabled cleanly, uncertain (`needs_review = 1`) or candidate items upsert into Payload via `canonicalUrl` / `fingerprint` idempotency keys with `origin = 'automated_worker'`.
- **CMS → Worker (Official Campus Submissions & Overrides):** Official institutional announcements published in Payload (`origin = 'official_submission'`) expose a clean public JSON feed at `/api/chronicles-news?where[status][equals]=published`, which the replacement Worker optionally ingests via `MLRIT_OFFICIAL_NEWS_FEED_URL` so both systems converge without dual-write race conditions.
