# MLRIT Chronicles Replacement Worker Prototype

Isolated Cloudflare Worker (`services/chronicles-worker/`) replacing the legacy external scraper Worker. **Not deployed automatically.**

## Capabilities

- **Category-Aligned Discovery (`src/sources.ts`)**: Queries Google News RSS, Bing News RSS, Unstop public hackathons feed, and an optional official MLRIT CMS JSON feed (`MLRIT_OFFICIAL_NEWS_FEED_URL`) across all six approved categories:
  1. `Institutional Awards`
  2. `Student Achievements`
  3. `Industry Partnerships`
  4. `Hackathons`
  5. `Academic Conferences`
  6. `Sports Achievements`
- **Strict Classification & Guardrails (`src/classifier.ts`)**:
  - Enforces primary-campus (`MLRIT`) relevance while rejecting second-campus-only (`MLRITM`/`MLRS`) collisions and unrelated college items.
  - Rejects directory/cutoff/fee/course spam (`shiksha.com`, `careers360.com`, admission listings, advertorials).
  - Blocks prompt-injection payloads with delimited untrusted text checks.
  - Optional Groq classification (`ENABLE_AI_CLASSIFIER=true` + Worker secret `GROQ_API_KEY`) with strict JSON schema validation and automatic deterministic fallback.
  - Low-confidence/ambiguous matches route to `status = 'review'` (`needs_review = 1`) rather than auto-publishing.
- **Deduplication (`src/dedup.ts`)**:
  - Canonicalizes URLs, strips tracking params, unwraps Bing redirects, flags Google News wrappers cleanly, detects headline/fuzzy & cross-language duplicates, and computes deterministic 64-bit FNV-1a fingerprints.
- **Backward-Compatible HTTP Contract (`src/index.ts`)**:
  - `GET /api/news?limit=30` → `{ items, meta }`
  - `GET /api/archive?limit=60` → `{ items, meta }`
  - `GET /api/health` → ingestion telemetry, per-status counts, and recent `source_runs`
  - `POST /api/refresh` → bearer-authenticated manual sync (`ADMIN_SYNC_TOKEN`)
- **D1 Schema (`migrations/0001_init.sql`)**:
  - Database-level `CHECK` constraint guaranteeing only the 6 approved categories and valid workflow statuses can exist in D1.

## Local Verification (No Deployment Required)

```bash
cd services/chronicles-worker
npm run typecheck
npm test
```

## Future Deployment Checklist (Requires Approval)

1. Copy `wrangler.toml.example` → `wrangler.toml` and fill a newly created Cloudflare D1 `database_id`.
2. Apply migration: `wrangler d1 migrations apply mlrit-chronicles-v2 --remote`.
3. Set secrets safely via Wrangler CLI (`wrangler secret put GROQ_API_KEY`, `wrangler secret put ADMIN_SYNC_TOKEN`).
4. Deploy Worker explicitly when approved and point Next.js `NEWS_API_URL` at the verified Worker URL.
