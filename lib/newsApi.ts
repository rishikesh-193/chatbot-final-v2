import { classifyArticle, hasUnsafeUrlOrMarkup, type ClassificationDecision } from './chronicles/classifier';
import { isApprovedCategory, normalizeApprovedCategory, type ChroniclesCategory } from './chronicles/categories';
import { computeArticleFingerprint, deduplicateArticles, extractDirectPublisherUrl } from './chronicles/dedup';
import {
  getSnapshotAgeInfo,
  readClassificationCache,
  readPersistentSnapshot,
  writeClassificationCache,
  writePersistentSnapshot,
} from './chronicles/cache';

export type NewsFeedStatus =
  | 'live'
  | 'stale'
  | 'expired_stale'
  | 'empty'
  | 'unavailable'
  | 'misconfigured'
  | 'invalid_payload';

export type EventKind = 'achievement' | 'upcoming_announcement';

export type NewsItem = {
  id: number;
  title: string;
  link: string;
  canonical_url?: string;
  fingerprint?: string;
  summary: string;
  source: string;
  category: ChroniclesCategory;
  image_url: string | null;
  image_width?: number | null;
  image_height?: number | null;
  image_source?: string | null;
  lead_paragraphs?: string[];
  published_at: string;
  event_date?: string | null;
  event_end_date?: string | null;
  registration_deadline?: string | null;
  collected_at?: string | null;
  event_kind?: EventKind;
  origin?: 'worker' | 'cms' | 'cache';
  confidence?: number;
  decision?: ClassificationDecision;
};

export interface NewsFeedResult {
  items: NewsItem[];
  status: NewsFeedStatus;
  lastSuccessfulUpdate: string | null;
  fetchedAt: string;
  isStale: boolean;
  cacheAgeMs?: number | null;
  stats: {
    rawCount: number;
    acceptedCount: number;
    rejectedCount: number;
    deduplicatedCount: number;
  };
  diagnostic?: string;
}

export interface FetchNewsOptions {
  limit?: number;
  newsApiUrl?: string | null;
  timeoutMs?: number;
  maxRetries?: number;
  cacheDir?: string;
  maxStaleAgeMs?: number;
  bypassCache?: boolean;
  fetchImpl?: typeof fetch;
  enableAiClassifier?: boolean;
  groqApiKey?: string;
  groqModel?: string;
}

type RawWorkerItem = {
  id?: unknown;
  title?: unknown;
  link?: unknown;
  summary?: unknown;
  source?: unknown;
  category?: unknown;
  image_url?: unknown;
  image_width?: unknown;
  image_height?: unknown;
  image_source?: unknown;
  lead_paragraphs?: unknown;
  published_at?: unknown;
  event_date?: unknown;
  event_end_date?: unknown;
  registration_deadline?: unknown;
  collected_at?: unknown;
  event_kind?: unknown;
  canonical_url?: unknown;
  fingerprint?: unknown;
  confidence?: unknown;
};

const DEFAULT_TIMEOUT_MS = 6000;
const DEFAULT_MAX_RETRIES = 2;
const RETRY_BASE_DELAY_MS = 250;

const GENERIC_PLACEHOLDER_IMAGE_RE =
  /(cropped-android-chrome|\/theme\/images\/og-image|\/favicon|apple-touch-icon|default-og|placeholder\.(png|jpg|webp|svg)|site-logo|unstop_luma_wp_dp|\/150x150\/|\/32x32\/|J6_coFbogxhRI9iM864NL_liGXvsQp2A)/i;

// Single-flight coalescing map prevents concurrent duplicate Worker requests and
// race conditions writing cache files under burst load.
const inFlightFetches = new Map<string, Promise<NewsFeedResult>>();

export function isVerifiedEventImageUrl(url: unknown): url is string {
  if (!isValidHttpUrl(url)) return false;
  return !GENERIC_PLACEHOLDER_IMAGE_RE.test(url);
}

export function getNewsApiConfig(overrideUrl?: string | null):
  | { ok: true; baseUrl: string; timeoutMs: number }
  | { ok: false; reason: 'misconfigured'; diagnostic: string } {
  const raw = (overrideUrl !== undefined ? (overrideUrl ?? '') : (process.env.NEWS_API_URL ?? '')).trim();
  if (!raw) {
    return {
      ok: false,
      reason: 'misconfigured',
      diagnostic: 'NEWS_API_URL is not configured in environment.',
    };
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    return {
      ok: false,
      reason: 'misconfigured',
      diagnostic: 'NEWS_API_URL is not a valid URL.',
    };
  }

  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return {
      ok: false,
      reason: 'misconfigured',
      diagnostic: 'NEWS_API_URL must use http or https protocol.',
    };
  }

  const envTimeout = Number(process.env.NEWS_API_TIMEOUT_MS);
  const timeoutMs = Number.isFinite(envTimeout) && envTimeout >= 1000 && envTimeout <= 30000
    ? envTimeout
    : DEFAULT_TIMEOUT_MS;

  return {
    ok: true,
    baseUrl: parsed.toString().replace(/\/+$/, ''),
    timeoutMs,
  };
}

function isValidHttpUrl(value: unknown): value is string {
  if (typeof value !== 'string') return false;
  try {
    const u = new URL(value.trim());
    return u.protocol === 'http:' || u.protocol === 'https:';
  } catch {
    return false;
  }
}

function parseIsoTimestamp(value: unknown): string | null {
  if (typeof value !== 'string' || !value.trim()) return null;
  const ms = Date.parse(value);
  if (!Number.isFinite(ms)) return null;
  return new Date(ms).toISOString();
}

export function validateWorkerPayload(payload: unknown):
  | { ok: true; rawItems: RawWorkerItem[]; workerUpdatedAt: string | null }
  | { ok: false; diagnostic: string } {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    return { ok: false, diagnostic: 'Worker response JSON is not an object.' };
  }
  const obj = payload as Record<string, unknown>;
  if (!Array.isArray(obj.items)) {
    return { ok: false, diagnostic: 'Worker response JSON is missing an "items" array.' };
  }

  let workerUpdatedAt: string | null = null;
  if (obj.meta && typeof obj.meta === 'object' && !Array.isArray(obj.meta)) {
    const meta = obj.meta as Record<string, unknown>;
    workerUpdatedAt = parseIsoTimestamp(meta.lastUpdatedAt) || parseIsoTimestamp(meta.lastSuccessAt);
  }

  return {
    ok: true,
    rawItems: obj.items as RawWorkerItem[],
    workerUpdatedAt,
  };
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function isRetryableStatus(status: number): boolean {
  return status === 429 || status >= 500;
}

async function fetchJsonWithRetry(
  url: string,
  timeoutMs: number,
  maxRetries: number,
  fetchImpl: typeof fetch
): Promise<{ ok: true; json: unknown } | { ok: false; reason: 'unavailable' | 'invalid_payload'; diagnostic: string }> {
  let lastError = 'Unknown fetch failure';

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const res = await fetchImpl(url, {
        cache: 'no-store',
        signal: controller.signal,
        headers: {
          Accept: 'application/json',
          'User-Agent': 'MLRIT-Chronicles-Server/2.0',
        },
      });

      clearTimeout(timer);

      if (!res.ok) {
        lastError = `Worker HTTP ${res.status} on ${new URL(url).pathname}`;
        if (isRetryableStatus(res.status) && attempt < maxRetries) {
          await sleep(RETRY_BASE_DELAY_MS * Math.pow(2, attempt));
          continue;
        }
        return { ok: false, reason: 'unavailable', diagnostic: lastError };
      }

      let parsed: unknown;
      try {
        parsed = await res.json();
      } catch {
        return { ok: false, reason: 'invalid_payload', diagnostic: 'Worker returned invalid JSON.' };
      }

      return { ok: true, json: parsed };
    } catch (err) {
      clearTimeout(timer);
      const isAbort = err instanceof Error && err.name === 'AbortError';
      lastError = isAbort
        ? `Worker request timed out after ${timeoutMs}ms`
        : `Worker network error: ${err instanceof Error ? err.message : 'unknown error'}`;

      if (attempt < maxRetries) {
        await sleep(RETRY_BASE_DELAY_MS * Math.pow(2, attempt));
        continue;
      }
      return { ok: false, reason: 'unavailable', diagnostic: lastError };
    }
  }

  return { ok: false, reason: 'unavailable', diagnostic: lastError };
}

function inferEventKind(rawKind: unknown, eventDate: string | null, title: string): EventKind {
  if (rawKind === 'upcoming_announcement' || rawKind === 'achievement') return rawKind;
  if (eventDate) {
    const eventMs = Date.parse(eventDate);
    if (Number.isFinite(eventMs) && eventMs > Date.now() && !/\b(wins?|won|bagged|bags|awarded)\b/i.test(title)) {
      return 'upcoming_announcement';
    }
  }
  return 'achievement';
}

async function normalizeClassifyAndDedup(
  rawItems: RawWorkerItem[],
  options: FetchNewsOptions,
  nowIso: string
): Promise<{
  items: NewsItem[];
  rawCount: number;
  rejectedCount: number;
  deduplicatedCount: number;
}> {
  const accepted: NewsItem[] = [];
  let rejectedCount = 0;

  const enableAi =
    options.enableAiClassifier ?? process.env.CHRONICLES_ENABLE_AI_CLASSIFIER === 'true';
  const groqApiKey = options.groqApiKey ?? process.env.GROQ_API_KEY;
  const groqModel = options.groqModel ?? process.env.CHRONICLES_GROQ_MODEL;

  const classCache = options.bypassCache ? {} : readClassificationCache(options.cacheDir);
  let classCacheDirty = false;

  for (let idx = 0; idx < rawItems.length; idx++) {
    const raw = rawItems[idx];
    if (!raw || typeof raw !== 'object') {
      rejectedCount++;
      continue;
    }

    const title = typeof raw.title === 'string' ? raw.title.trim() : '';
    const link = typeof raw.link === 'string' ? raw.link.trim() : '';
    const summary = typeof raw.summary === 'string' ? raw.summary.trim() : '';
    const source = typeof raw.source === 'string' && raw.source.trim() ? raw.source.trim() : 'News Desk';
    const publishedAt = parseIsoTimestamp(raw.published_at);
    const eventDate = parseIsoTimestamp(raw.event_date);
    const eventEndDate = parseIsoTimestamp(raw.event_end_date);
    const registrationDeadline = parseIsoTimestamp(raw.registration_deadline);
    const collectedAt = parseIsoTimestamp(raw.collected_at) || nowIso;

    if (!title || !isValidHttpUrl(link) || !publishedAt || hasUnsafeUrlOrMarkup({ title, summary, link })) {
      rejectedCount++;
      continue;
    }

    const canonicalUrl =
      typeof raw.canonical_url === 'string' && isValidHttpUrl(raw.canonical_url)
        ? raw.canonical_url
        : extractDirectPublisherUrl(link);
    const fingerprint =
      typeof raw.fingerprint === 'string' && raw.fingerprint
        ? raw.fingerprint
        : computeArticleFingerprint({ title, link, canonical_url: canonicalUrl, published_at: publishedAt });

    const cacheKey = `${fingerprint}:${canonicalUrl}`;
    let decision: ClassificationDecision | null = null;
    let category: ChroniclesCategory | null = null;
    let confidence = typeof raw.confidence === 'number' ? raw.confidence : 0.85;

    const cachedEntry = classCache[cacheKey];
    if (cachedEntry) {
      decision = cachedEntry.decision;
      category = normalizeApprovedCategory(cachedEntry.category);
      confidence = cachedEntry.confidence;
    } else {
      const classification = await classifyArticle(
        {
          title,
          summary,
          source,
          link,
          published_at: publishedAt,
          event_date: eventDate,
          rawCategory: typeof raw.category === 'string' ? raw.category : null,
        },
        {
          enableAi,
          groqApiKey,
          groqModel,
          fetchImpl: options.fetchImpl,
        }
      );
      decision = classification.decision;
      category = classification.category;
      confidence = classification.confidence;

      if (!options.bypassCache) {
        classCache[cacheKey] = {
          decision,
          category,
          confidence,
          reason: classification.reason,
          cachedAt: nowIso,
        };
        classCacheDirty = true;
      }
    }

    if (decision !== 'publish' || !category || !isApprovedCategory(category)) {
      rejectedCount++;
      continue;
    }

    const imageUrl = isVerifiedEventImageUrl(raw.image_url) ? raw.image_url.trim() : null;
    const leadParagraphs = Array.isArray(raw.lead_paragraphs)
      ? raw.lead_paragraphs.filter((p): p is string => typeof p === 'string' && p.trim().length > 0).slice(0, 4)
      : undefined;
    const imageWidth = typeof raw.image_width === 'number' && Number.isFinite(raw.image_width) ? raw.image_width : null;
    const imageHeight = typeof raw.image_height === 'number' && Number.isFinite(raw.image_height) ? raw.image_height : null;
    const imageSource =
      imageUrl && typeof raw.image_source === 'string' && raw.image_source.trim()
        ? raw.image_source.trim()
        : imageUrl
          ? source
          : null;
    const numericId =
      typeof raw.id === 'number' && Number.isFinite(raw.id)
        ? raw.id
        : 100000 + idx;

    accepted.push({
      id: numericId,
      title,
      link,
      canonical_url: canonicalUrl,
      fingerprint,
      summary,
      lead_paragraphs: leadParagraphs,
      source,
      category,
      image_url: imageUrl,
      image_width: imageWidth,
      image_height: imageHeight,
      image_source: imageSource,
      published_at: publishedAt,
      event_date: eventDate,
      event_end_date: eventEndDate,
      registration_deadline: registrationDeadline,
      collected_at: collectedAt,
      event_kind: inferEventKind(raw.event_kind, eventEndDate || eventDate, title),
      origin: 'worker',
      confidence,
      decision,
    });
  }

  if (classCacheDirty && !options.bypassCache) {
    writeClassificationCache(classCache, options.cacheDir);
  }

  const deduped = deduplicateArticles(accepted);
  return {
    items: deduped.items,
    rawCount: rawItems.length,
    rejectedCount,
    deduplicatedCount: deduped.mergedCount,
  };
}

async function fetchEndpointWithCacheInner(
  endpointPath: string,
  cacheFileName: string,
  options: FetchNewsOptions = {}
): Promise<NewsFeedResult> {
  const nowIso = new Date().toISOString();
  const config = getNewsApiConfig(options.newsApiUrl);
  const fetchImpl = options.fetchImpl || fetch;
  const maxRetries = options.maxRetries ?? DEFAULT_MAX_RETRIES;

  const fallbackFromCache = (
    status: Exclude<NewsFeedStatus, 'live' | 'empty' | 'stale' | 'expired_stale'>,
    diagnostic: string
  ): NewsFeedResult => {
    console.error(`[chronicles-news] ${status}: ${diagnostic}`);
    const cached = options.bypassCache
      ? null
      : readPersistentSnapshot<NewsItem>(cacheFileName, options.cacheDir);

    if (cached && cached.items.length > 0) {
      const validCached = cached.items
        .filter((item) => isApprovedCategory(item.category) && !hasUnsafeUrlOrMarkup(item))
        .map((item) => ({
          ...item,
          image_url: isVerifiedEventImageUrl(item.image_url) ? item.image_url : null,
          origin: 'cache' as const,
        }));

      if (validCached.length > 0) {
        const ageInfo = getSnapshotAgeInfo(cached.lastSuccessfulUpdate, options.maxStaleAgeMs);
        return {
          items: validCached,
          status: ageInfo.isExpired ? 'expired_stale' : 'stale',
          lastSuccessfulUpdate: cached.lastSuccessfulUpdate,
          fetchedAt: nowIso,
          isStale: true,
          cacheAgeMs: ageInfo.ageMs,
          stats: {
            rawCount: cached.totalFetched,
            acceptedCount: validCached.length,
            rejectedCount: cached.rejectedCount,
            deduplicatedCount: cached.deduplicatedCount,
          },
          diagnostic,
        };
      }
    }

    return {
      items: [],
      status,
      lastSuccessfulUpdate: null,
      fetchedAt: nowIso,
      isStale: false,
      cacheAgeMs: null,
      stats: { rawCount: 0, acceptedCount: 0, rejectedCount: 0, deduplicatedCount: 0 },
      diagnostic,
    };
  };

  if (!config.ok) {
    const failed = config as { ok: false; reason: 'misconfigured'; diagnostic: string };
    return fallbackFromCache('misconfigured', failed.diagnostic);
  }

  const okConfig = config as { ok: true; baseUrl: string; timeoutMs: number };
  const timeoutMs = options.timeoutMs ?? okConfig.timeoutMs;
  const targetUrl = `${okConfig.baseUrl}${endpointPath}`;
  const fetched = await fetchJsonWithRetry(targetUrl, timeoutMs, maxRetries, fetchImpl);
  if (!fetched.ok) {
    const failedFetch = fetched as { ok: false; reason: 'unavailable' | 'invalid_payload'; diagnostic: string };
    return fallbackFromCache(failedFetch.reason, failedFetch.diagnostic);
  }

  const validated = validateWorkerPayload((fetched as { ok: true; json: unknown }).json);
  if (!validated.ok) {
    const failedVal = validated as { ok: false; diagnostic: string };
    return fallbackFromCache('invalid_payload', failedVal.diagnostic);
  }

  const okVal = validated as { ok: true; rawItems: RawWorkerItem[]; workerUpdatedAt: string | null };
  const processed = await normalizeClassifyAndDedup(okVal.rawItems, options, nowIso);
  const effectiveUpdatedAt = okVal.workerUpdatedAt || nowIso;

  if (processed.items.length === 0) {
    const diagnostic =
      processed.rawCount === 0
        ? 'Worker feed returned zero items.'
        : `Worker returned ${processed.rawCount} items, none matched the six approved institutional categories.`;
    console.warn(`[chronicles-news] empty feed (${endpointPath}): ${diagnostic}`);

    return {
      items: [],
      status: 'empty',
      lastSuccessfulUpdate: effectiveUpdatedAt,
      fetchedAt: nowIso,
      isStale: false,
      cacheAgeMs: 0,
      stats: {
        rawCount: processed.rawCount,
        acceptedCount: 0,
        rejectedCount: processed.rejectedCount,
        deduplicatedCount: processed.deduplicatedCount,
      },
      diagnostic,
    };
  }

  if (!options.bypassCache) {
    writePersistentSnapshot<NewsItem>(
      cacheFileName,
      {
        items: processed.items,
        lastSuccessfulUpdate: effectiveUpdatedAt,
        sourceUrl: okConfig.baseUrl,
        totalFetched: processed.rawCount,
        acceptedCount: processed.items.length,
        rejectedCount: processed.rejectedCount,
        deduplicatedCount: processed.deduplicatedCount,
      },
      options.cacheDir
    );
  }

  return {
    items: processed.items,
    status: 'live',
    lastSuccessfulUpdate: effectiveUpdatedAt,
    fetchedAt: nowIso,
    isStale: false,
    cacheAgeMs: 0,
    stats: {
      rawCount: processed.rawCount,
      acceptedCount: processed.items.length,
      rejectedCount: processed.rejectedCount,
      deduplicatedCount: processed.deduplicatedCount,
    },
  };
}

async function fetchEndpointWithCache(
  endpointPath: string,
  cacheFileName: string,
  options: FetchNewsOptions = {}
): Promise<NewsFeedResult> {
  // Coalesce concurrent identical production requests (skip coalescing when mocked fetchImpl is passed in tests)
  if (!options.fetchImpl) {
    const key = `${options.newsApiUrl ?? process.env.NEWS_API_URL ?? ''}|${endpointPath}|${options.cacheDir ?? ''}`;
    const existing = inFlightFetches.get(key);
    if (existing) return existing;

    const promise = fetchEndpointWithCacheInner(endpointPath, cacheFileName, options).finally(() => {
      inFlightFetches.delete(key);
    });
    inFlightFetches.set(key, promise);
    return promise;
  }

  return fetchEndpointWithCacheInner(endpointPath, cacheFileName, options);
}

export async function getLiveNewsWithStatus(
  limit = 30,
  options: FetchNewsOptions = {}
): Promise<NewsFeedResult> {
  const safeLimit = Math.max(1, Math.min(100, Math.floor(limit)));
  const res = await fetchEndpointWithCache(
    `/api/news?limit=${safeLimit}`,
    'live-news.json',
    options
  );
  return {
    ...res,
    items: res.items.slice(0, safeLimit),
  };
}

export async function getArchivedNewsWithStatus(
  limit = 60,
  options: FetchNewsOptions = {}
): Promise<NewsFeedResult> {
  const safeLimit = Math.max(1, Math.min(120, Math.floor(limit)));
  const res = await fetchEndpointWithCache(
    `/api/archive?limit=${safeLimit}`,
    'archive-news.json',
    options
  );
  return {
    ...res,
    items: res.items.slice(0, safeLimit),
  };
}

export async function getLiveNews(limit = 12): Promise<NewsItem[]> {
  const res = await getLiveNewsWithStatus(limit);
  return res.items;
}

export async function getArchivedNews(limit = 60): Promise<NewsItem[]> {
  const res = await getArchivedNewsWithStatus(limit);
  return res.items;
}

export function formatNewsDate(iso: string): string {
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    return d.toLocaleDateString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      timeZone: 'Asia/Kolkata',
    });
  } catch {
    return '';
  }
}

export function formatNewsTimestampIST(iso: string | null | undefined): string {
  if (!iso) return 'Unavailable';
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return 'Unavailable';
    return `${d.toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
      timeZone: 'Asia/Kolkata',
    })} IST`;
  } catch {
    return 'Unavailable';
  }
}
