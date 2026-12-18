import { classifyArticle } from './classifier';
import { deduplicateArticles, extractDirectPublisherUrl, computeArticleFingerprint, isWrapperUrl } from './dedup';
import { buildDiscoveryQueries, enrichAcceptedArticles, fetchDiscoverySource, type DiscoveredArticleInput } from './sources';
import { D1ChroniclesStore, type ChroniclesStore, type D1LikeDatabase, type StoredArticleRow } from './storage';
import { APPROVED_CHRONICLES_CATEGORIES } from './taxonomy';

export interface WorkerEnv {
  DB: D1LikeDatabase;
  CURRENT_ISSUE_SIZE?: string;
  CURRENT_ISSUE_MAX_AGE_DAYS?: string;
  ENABLE_AI_CLASSIFIER?: string;
  CHRONICLES_GROQ_MODEL?: string;
  MLRIT_OFFICIAL_NEWS_FEED_URL?: string;
  GROQ_API_KEY?: string;
  ADMIN_SYNC_TOKEN?: string;
}

export interface IngestionSummary {
  runId: string;
  ranAt: string;
  durationMs: number;
  outboundRequests: number;
  sourcesChecked: number;
  sourcesSucceeded: number;
  fetchedTotal: number;
  acceptedCount: number;
  reviewCount: number;
  rejectedCount: number;
  deduplicatedCount: number;
  archivedRotated: number;
  wrappersWithheld: number;
  blockedPublishers: string[];
}

function parseParagraphsJson(raw: string | null | undefined): string[] {
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed)
      ? parsed.filter((p): p is string => typeof p === 'string' && p.trim().length > 0)
      : [];
  } catch {
    return [];
  }
}

function serializePublicItem(row: StoredArticleRow) {
  return {
    id: row.id,
    title: row.title,
    link: row.link,
    summary: row.summary,
    lead_paragraphs: parseParagraphsJson(row.lead_paragraphs_json),
    source: row.source,
    category: row.category,
    image_url: row.image_url,
    image_width: row.image_width ?? null,
    image_height: row.image_height ?? null,
    image_source: row.image_source ?? null,
    published_at: row.published_at,
    event_date: row.event_date,
    event_end_date: row.event_end_date,
    registration_deadline: row.registration_deadline,
    collected_at: row.collected_at,
    event_kind: row.event_kind,
    canonical_url: row.canonical_url,
    fingerprint: row.fingerprint,
    confidence: row.confidence,
  };
}

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  });
}

export async function runIngestionCycle(
  store: ChroniclesStore,
  env: Partial<WorkerEnv>,
  fetchImpl: typeof fetch = fetch
): Promise<IngestionSummary> {
  const startedMs = Date.now();
  const ranAt = new Date(startedMs).toISOString();
  const runId = `run-${startedMs}`;
  const specs = buildDiscoveryQueries(env.MLRIT_OFFICIAL_NEWS_FEED_URL);
  const currentIssueSize = Math.max(10, Math.min(60, Number(env.CURRENT_ISSUE_SIZE) || 30));
  const maxAgeDays = Math.max(7, Math.min(365, Number(env.CURRENT_ISSUE_MAX_AGE_DAYS) || 60));

  const outcomes = await Promise.all(specs.map((spec) => fetchDiscoverySource(spec, fetchImpl)));

  let sourcesSucceeded = 0;
  let fetchedTotal = 0;
  let rejectedCount = 0;
  let reviewCount = 0;
  let outboundRequests = 0;

  const candidateRows: Array<
    DiscoveredArticleInput & {
      category: NonNullable<Awaited<ReturnType<typeof classifyArticle>>['category']>;
      decision: 'publish' | 'review';
      confidence: number;
      needsReview: boolean;
      canonical_url?: string;
      fingerprint?: string;
    }
  > = [];

  for (const outcome of outcomes) {
    outboundRequests += outcome.outboundRequests;
    if (outcome.ok) sourcesSucceeded++;
    fetchedTotal += outcome.items.length;

    let srcAccepted = 0;
    let srcReview = 0;
    let srcRejected = 0;

    for (const item of outcome.items) {
      const classification = await classifyArticle(
        {
          title: item.title,
          summary: item.summary,
          source: item.source,
          link: item.link,
          published_at: item.published_at,
          event_date: item.event_date,
        },
        {
          enableAi: env.ENABLE_AI_CLASSIFIER === 'true',
          groqApiKey: env.GROQ_API_KEY,
          groqModel: env.CHRONICLES_GROQ_MODEL,
          fetchImpl,
        }
      );

      if (classification.decision === 'reject' || !classification.category) {
        rejectedCount++;
        srcRejected++;
        continue;
      }

      if (classification.decision === 'review') {
        reviewCount++;
        srcReview++;
      } else {
        srcAccepted++;
      }

      candidateRows.push({
        ...item,
        category: classification.category,
        decision: classification.decision,
        confidence: classification.confidence,
        needsReview: classification.needsReview,
      });
    }

    await store.recordSourceRun({
      runId,
      sourceId: outcome.sourceId,
      sourceLabel: outcome.sourceLabel,
      ok: outcome.ok,
      httpStatus: outcome.httpStatus,
      fetchedCount: outcome.items.length,
      acceptedCount: srcAccepted,
      reviewCount: srcReview,
      rejectedCount: srcRejected,
      errorMessage: outcome.errorMessage ?? null,
      ranAt,
    });
  }

  const deduped = deduplicateArticles(candidateRows);
  const enriched = await enrichAcceptedArticles(deduped.items, {
    fetchImpl,
    enableAi: env.ENABLE_AI_CLASSIFIER === 'true',
    groqApiKey: env.GROQ_API_KEY,
    groqModel: env.CHRONICLES_GROQ_MODEL,
  });
  outboundRequests += enriched.extraRequests;

  let acceptedCount = 0;

  for (const art of enriched.items) {
    const canonicalUrl = art.canonical_url || extractDirectPublisherUrl(art.link);
    const fingerprint = art.fingerprint || computeArticleFingerprint({ ...art, canonical_url: canonicalUrl });
    const unresolvedWrapper = isWrapperUrl(art.link);
    const finalDecision = unresolvedWrapper ? 'review' : art.decision;
    const finalNeedsReview = unresolvedWrapper ? true : art.needsReview;
    const rejectionReason = unresolvedWrapper ? 'unresolved_wrapper_url' : null;

    await store.upsertArticle({
      title: art.title,
      link: art.link,
      canonical_url: canonicalUrl,
      fingerprint,
      summary: art.summary,
      lead_paragraphs: art.lead_paragraphs,
      source: art.source,
      category: art.category,
      image_url: art.image_url,
      image_width: art.image_width ?? null,
      image_height: art.image_height ?? null,
      image_source: art.image_source ?? null,
      published_at: art.published_at,
      event_date: art.event_date,
      event_end_date: art.event_end_date,
      registration_deadline: art.registration_deadline,
      collected_at: art.collected_at,
      event_kind: art.event_kind,
      decision: finalDecision,
      confidence: art.confidence,
      needsReview: finalNeedsReview,
      rejectionReason,
    });
    if (finalDecision === 'publish') acceptedCount++;
  }

  const wrappersWithheld = await store.withholdUnresolvedWrapperRows();
  const archivedRotated = await store.rotateArchive(currentIssueSize, maxAgeDays);
  const durationMs = Date.now() - startedMs;

  const curTelemetry = await store.getTelemetry();
  if (sourcesSucceeded === 0) {
    await store.updateTelemetry({
      lastRunAt: ranAt,
      consecutiveFailures: curTelemetry.consecutiveFailures + 1,
      lastDurationMs: durationMs,
      lastOutboundRequests: outboundRequests,
      lastError: 'All discovery sources failed during scheduled run.',
    });
  } else {
    await store.updateTelemetry({
      lastRunAt: ranAt,
      lastSuccessAt: ranAt,
      consecutiveFailures: 0,
      lastDurationMs: durationMs,
      lastOutboundRequests: outboundRequests,
      lastError: null,
    });
  }

  return {
    runId,
    ranAt,
    durationMs,
    outboundRequests,
    sourcesChecked: outcomes.length,
    sourcesSucceeded,
    fetchedTotal,
    acceptedCount,
    reviewCount,
    rejectedCount,
    deduplicatedCount: deduped.mergedCount,
    archivedRotated,
    wrappersWithheld,
    blockedPublishers: enriched.blockedPublishers,
  };
}

export async function handleWorkerRequest(
  request: Request,
  store: ChroniclesStore,
  env: Partial<WorkerEnv>,
  fetchImpl: typeof fetch = fetch
): Promise<Response> {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, '') || '/';

  if (request.method === 'GET' && path === '/api/news') {
    const rawLimit = Number(url.searchParams.get('limit') ?? 30);
    const limit = Number.isFinite(rawLimit) ? Math.max(1, Math.min(100, Math.floor(rawLimit))) : 30;
    const categoryParam = url.searchParams.get('category');

    const rows = await store.getCurrentNews(limit);
    const filtered = categoryParam ? rows.filter((r) => r.category === categoryParam) : rows;
    const telemetry = await store.getTelemetry();

    const categoryCounts: Record<string, number> = {};
    for (const c of APPROVED_CHRONICLES_CATEGORIES) categoryCounts[c] = 0;
    for (const r of filtered) categoryCounts[r.category] = (categoryCounts[r.category] || 0) + 1;

    return jsonResponse({
      items: filtered.map(serializePublicItem),
      meta: {
        lastUpdatedAt: telemetry.lastSuccessAt,
        count: filtered.length,
        categories: categoryCounts,
      },
    });
  }

  if (request.method === 'GET' && path === '/api/archive') {
    const rawLimit = Number(url.searchParams.get('limit') ?? 60);
    const limit = Number.isFinite(rawLimit) ? Math.max(1, Math.min(120, Math.floor(rawLimit))) : 60;
    const rows = await store.getArchivedNews(limit);
    const telemetry = await store.getTelemetry();

    return jsonResponse({
      items: rows.map(serializePublicItem),
      meta: {
        lastUpdatedAt: telemetry.lastSuccessAt,
        count: rows.length,
      },
    });
  }

  if (request.method === 'GET' && path === '/api/health') {
    const [telemetry, statusCounts, recentRuns] = await Promise.all([
      store.getTelemetry(),
      store.countByStatus(),
      store.getRecentSourceRuns(10),
    ]);

    const degraded = telemetry.consecutiveFailures >= 3;
    return jsonResponse(
      {
        ok: !degraded,
        status: degraded ? 'degraded' : 'healthy',
        telemetry,
        counts: statusCounts,
        recentRuns,
      },
      degraded ? 503 : 200
    );
  }

  if (request.method === 'POST' && path === '/api/refresh') {
    const expectedToken = (env.ADMIN_SYNC_TOKEN || '').trim();
    const authHeader = request.headers.get('Authorization') || '';
    if (!expectedToken || authHeader !== `Bearer ${expectedToken}`) {
      return jsonResponse({ error: 'Unauthorized' }, 401);
    }
    const summary = await runIngestionCycle(store, env, fetchImpl);
    return jsonResponse({ ok: true, summary });
  }

  return jsonResponse({ error: 'Not found' }, 404);
}

const worker = {
  async fetch(request: Request, env: WorkerEnv): Promise<Response> {
    const store = new D1ChroniclesStore(env.DB);
    return handleWorkerRequest(request, store, env);
  },

  async scheduled(_controller: unknown, env: WorkerEnv): Promise<void> {
    const store = new D1ChroniclesStore(env.DB);
    await runIngestionCycle(store, env);
  },
};

export default worker;
