/**
 * Duplicate detection and URL canonicalization for MLRIT Chronicles.
 * Pure TypeScript (zero Node built-ins) so it runs identically in Next.js and
 * Cloudflare Workers.
 */

export interface DeduplicableArticle {
  id?: number | string;
  title: string;
  link: string;
  summary?: string | null;
  source?: string | null;
  category?: string | null;
  image_url?: string | null;
  published_at?: string | null;
  canonical_url?: string | null;
  fingerprint?: string | null;
}

export interface DuplicateGroupResult<T extends DeduplicableArticle> {
  items: T[];
  mergedCount: number;
  clusters: Array<{
    keptLink: string;
    keptTitle: string;
    droppedLinks: string[];
    reason: string;
  }>;
}

const TRACKING_PARAM_PREFIXES = ['utm_', 'fbclid', 'gclid', 'mc_', 'igshid'];
const TRACKING_PARAM_EXACT = new Set(['oc', 'ref', 'ref_src', 'source', 's', 'ved', 'usg', 'ei']);

const WRAPPER_HOSTS = new Set([
  'news.google.com',
  'www.bing.com',
  'bing.com',
]);

const PREFERRED_PUBLISHER_HOSTS = new Set([
  'mlrit.ac.in',
  'telanganatoday.com',
  'thehindu.com',
  'thehansindia.com',
  'deccanchronicle.com',
  'edexlive.com',
  'timesofindia.indiatimes.com',
  'newindianexpress.com',
  'indianexpress.com',
  'ieee.org',
  'ieeexplore.ieee.org',
  'unstop.com',
]);

const PUBLISHER_SUFFIX_RE =
  /\s+[-–—|]\s+(telangana today|the hindu|the hans india|deccan chronicle|edexlive|times of india|indiatimes|new indian express|indian express|shiksha|careers360|jantaserishta|equity bulls|oneindia|urbanacres|hindustanmetro).*$/i;

const TITLE_STOPWORDS = new Set([
  'a', 'an', 'the', 'at', 'in', 'on', 'for', 'of', 'to', 'with', 'and', 'or', 'by', 'from',
  'is', 'are', 'was', 'were', 'as', 'its', 'their', 'his', 'her', 'into', 'amid', 'over',
  'hyderabad', 'dundigal', 'telangana', 'india', 'news', 'post', 'day',
]);

export function isWrapperUrl(rawUrl: string): boolean {
  try {
    const u = new URL(rawUrl);
    const host = u.hostname.toLowerCase();
    if (host === 'news.google.com') return true;
    if ((host === 'www.bing.com' || host === 'bing.com') && u.pathname.includes('/news/apiclick')) {
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

export function extractDirectPublisherUrl(rawUrl: string): string {
  const trimmed = (rawUrl || '').trim();
  if (!trimmed) return '';
  try {
    const u = new URL(trimmed);
    const host = u.hostname.toLowerCase();

    // Unwrap Bing News redirect wrapper (?url=https%3A%2F%2F...)
    if ((host === 'www.bing.com' || host === 'bing.com') && u.pathname.includes('/news/apiclick')) {
      const inner = u.searchParams.get('url');
      if (inner && /^https?:\/\//i.test(inner)) {
        return canonicalizeUrl(inner);
      }
    }
  } catch {
    // Fall through to canonicalizeUrl
  }
  return canonicalizeUrl(trimmed);
}

export function canonicalizeUrl(rawUrl: string): string {
  const trimmed = (rawUrl || '').trim();
  if (!trimmed) return '';
  try {
    const u = new URL(trimmed);
    u.protocol = 'https:';
    u.hash = '';
    const host = u.hostname.toLowerCase().replace(/^www\./, '');
    u.hostname = host;

    const keptParams = new URLSearchParams();
    const entries = Array.from(u.searchParams.entries()).sort(([a], [b]) => a.localeCompare(b));
    for (const [key, val] of entries) {
      const lk = key.toLowerCase();
      if (TRACKING_PARAM_EXACT.has(lk)) continue;
      if (TRACKING_PARAM_PREFIXES.some((p) => lk.startsWith(p))) continue;
      // Strip pagination parameter on single-article PHP IDs (e.g., equitybulls category.php?page=11&id=26595)
      if (lk === 'page' && u.searchParams.has('id')) continue;
      keptParams.append(key, val);
    }

    const qs = keptParams.toString();
    let path = u.pathname.replace(/\/+$/, '') || '/';
    // Collapse Indiatimes photo-gallery multi-slide clone IDs when path shares /articleshow/<id>.cms?
    // Keep path exact here; cross-slide collapsing is handled via normalized title + source + date.
    if (path === '/') path = '';
    return `https://${host}${path}${qs ? `?${qs}` : ''}`;
  } catch {
    return trimmed.toLowerCase().replace(/\/+$/, '');
  }
}

export function normalizeTitleForDedup(title: string): string {
  return (title || '')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(PUBLISHER_SUFFIX_RE, '')
    .replace(/['’`"“”]/g, '')
    .replace(/[–—−]/g, '-')
    .replace(/&amp;/gi, ' and ')
    .replace(/&/g, ' and ')
    .replace(/[^\p{L}\p{N}\s-]/gu, ' ')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim();
}

export function extractSignificantTokens(text: string): string[] {
  const norm = normalizeTitleForDedup(text);
  const raw = norm.split(/[\s-]+/).filter(Boolean);
  const seen = new Set<string>();
  for (const tok of raw) {
    if (tok.length <= 1) continue;
    if (TITLE_STOPWORDS.has(tok)) continue;
    seen.add(tok);
  }
  return Array.from(seen);
}

/**
 * Extract pure Latin/numeric signature tokens (lowercased) so translated
 * headlines (e.g. Hindi covering "TSFA ... MLRIT ...") can still match their
 * canonical English counterpart published in the same time window.
 */
function extractLatinKeywords(title: string): string[] {
  const matches = (title || '').toLowerCase().match(/[a-z0-9]{3,}/g) ?? [];
  const generic = new Set(['mlrit', 'hyderabad', 'news', 'with', 'from', 'that', 'this', 'held', 'hosts']);
  return Array.from(new Set(matches.filter((m) => !generic.has(m))));
}

/** Deterministic FNV-1a 64-bit hex fingerprint (pure JS, synchronous). */
export function computeArticleFingerprint(article: Pick<DeduplicableArticle, 'title' | 'published_at' | 'canonical_url' | 'link'>): string {
  const normTitle = normalizeTitleForDedup(article.title);
  const datePart = toDateDay(article.published_at) || 'nodate';
  const basis = normTitle || canonicalizeUrl(article.canonical_url || article.link);
  const input = `${basis}|${datePart}`;

  let h1 = 0xcbf29ce484222325n;
  const prime = 0x100000001b3n;
  const mask = 0xffffffffffffffffn;
  for (let i = 0; i < input.length; i++) {
    h1 ^= BigInt(input.charCodeAt(i));
    h1 = (h1 * prime) & mask;
  }
  return h1.toString(16).padStart(16, '0');
}

function toTimestampMs(iso: string | null | undefined): number | null {
  if (!iso) return null;
  const ms = Date.parse(iso);
  return Number.isFinite(ms) ? ms : null;
}

function toDateDay(iso: string | null | undefined): string {
  const ms = toTimestampMs(iso);
  if (ms === null) return '';
  return new Date(ms).toISOString().slice(0, 10);
}

function tokenJaccard(a: string[], b: string[]): { jaccard: number; containment: number; sharedCount: number } {
  if (a.length === 0 || b.length === 0) return { jaccard: 0, containment: 0, sharedCount: 0 };
  const setA = new Set(a);
  const setB = new Set(b);
  let shared = 0;
  for (const item of setA) {
    if (setB.has(item)) shared++;
  }
  const union = setA.size + setB.size - shared;
  const minSize = Math.min(setA.size, setB.size);
  return {
    jaccard: union > 0 ? shared / union : 0,
    containment: minSize > 0 ? shared / minSize : 0,
    sharedCount: shared,
  };
}

function getHost(url: string): string {
  try {
    return new URL(url).hostname.toLowerCase().replace(/^www\./, '');
  } catch {
    return '';
  }
}

function scoreArticleRichness(a: DeduplicableArticle): number {
  let score = 0;
  const canonical = extractDirectPublisherUrl(a.canonical_url || a.link);
  const host = getHost(canonical);

  if (!isWrapperUrl(a.link) && !WRAPPER_HOSTS.has(host)) score += 1000;
  if (PREFERRED_PUBLISHER_HOSTS.has(host)) score += 200;
  // Prefer clean ASCII/English titles when paired with translated duplicates
  if (/^[\x00-\x7F\u2010-\u2027]+$/.test((a.title || '').trim())) score += 100;
  if (a.image_url && /^https?:\/\//i.test(a.image_url)) score += 50;
  if (a.summary && a.summary.trim().length > 25) score += 20;
  score += Math.min(15, Math.floor((a.title || '').length / 8));
  return score;
}

function daysApart(msA: number | null, msB: number | null): number {
  if (msA === null || msB === null) return 0;
  return Math.abs(msA - msB) / (1000 * 60 * 60 * 24);
}

function getPathSlugPrefix(url: string): string {
  try {
    const u = new URL(url);
    return u.pathname.toLowerCase().replace(/-\d+\/?$/, '').replace(/\/+$/, '');
  } catch {
    return '';
  }
}

function detectDuplicateReason(
  a: { raw: DeduplicableArticle; canonicalUrl: string; normTitle: string; tokens: string[]; ts: number | null; latinKeys: string[]; nonAscii: boolean },
  b: { raw: DeduplicableArticle; canonicalUrl: string; normTitle: string; tokens: string[]; ts: number | null; latinKeys: string[]; nonAscii: boolean }
): string | null {
  // 1. Canonical non-wrapper URL match
  if (a.canonicalUrl && b.canonicalUrl && a.canonicalUrl === b.canonicalUrl && !isWrapperUrl(a.canonicalUrl)) {
    return 'canonical_url_match';
  }

  // 1b. Same Unstop event listed under multiple track tabs (e.g. "CODING" vs "IGNITIA 2K26" on ignitia-2k26-...-<id>)
  const hostA = getHost(a.canonicalUrl);
  const hostB = getHost(b.canonicalUrl);
  if (hostA === 'unstop.com' && hostB === 'unstop.com') {
    const slugA = getPathSlugPrefix(a.canonicalUrl);
    const slugB = getPathSlugPrefix(b.canonicalUrl);
    if (slugA && slugA === slugB) {
      return 'unstop_same_event_track_match';
    }
    const cleanSlugA = slugA.replace(/[^a-z0-9]/g, '');
    const cleanSlugB = slugB.replace(/[^a-z0-9]/g, '');
    if (cleanSlugA && cleanSlugB && (cleanSlugA.replace('2k26', '26') === cleanSlugB.replace('2k26', '26'))) {
      return 'unstop_edition_alias_match';
    }
  }

  const gapDays = daysApart(a.ts, b.ts);

  // 2. Identical normalized headline within 10 days (e.g. wrapper + direct, multi-slide photo galleries)
  if (a.normTitle && b.normTitle && a.normTitle === b.normTitle && gapDays <= 10) {
    return 'normalized_title_match';
  }

  // 3. Same headline/fuzzy token match within 5 days
  const { jaccard, containment, sharedCount } = tokenJaccard(a.tokens, b.tokens);
  if (gapDays <= 5 && sharedCount >= 3 && (jaccard >= 0.65 || containment >= 0.8)) {
    return 'headline_similarity_match';
  }

  // 3b. Known institutional milestone event tokens on the exact same event within 4 days
  // (e.g., The Hindu "MLRIT bags NIRF ranking for 5th time" vs Telangana Today "MLRIT secures position in NIRF 201-300 band 2025")
  const textA = `${a.normTitle} ${(a.raw.summary || '').toLowerCase()}`;
  const textB = `${b.normTitle} ${(b.raw.summary || '').toLowerCase()}`;
  if (gapDays <= 4) {
    if (/\bnirf\b/.test(a.normTitle) && /\bnirf\b/.test(b.normTitle)) {
      return 'same_nirf_event_match';
    }
    if (/\bictiee\s*20\d{2}\b/.test(textA) && /\bictiee\s*20\d{2}\b/.test(textB)) {
      return 'same_ictiee_event_match';
    }
    if (/\bdrone\b/.test(a.normTitle) && /\bdrone\b/.test(b.normTitle) && /\b(2nd|second)\b/.test(a.normTitle) && /\b(2nd|second)\b/.test(b.normTitle)) {
      return 'same_drone_competition_match';
    }
  }

  // 4. Cross-language same-event match within 2 days (e.g., Hindi translation citing TSFA + MLRIT)
  if (gapDays <= 2 && (a.nonAscii !== b.nonAscii)) {
    const { sharedCount: latinShared } = tokenJaccard(a.latinKeys, b.latinKeys);
    if (latinShared >= 1 && (a.latinKeys.includes('tsfa') || latinShared >= 2)) {
      return 'cross_language_event_match';
    }
  }

  return null;
}

export function deduplicateArticles<T extends DeduplicableArticle>(articles: T[]): DuplicateGroupResult<T> {
  const prepared = articles.map((raw) => {
    const canonicalUrl = extractDirectPublisherUrl(raw.canonical_url || raw.link);
    const normTitle = normalizeTitleForDedup(raw.title);
    const tokens = extractSignificantTokens(raw.title);
    const ts = toTimestampMs(raw.published_at);
    const nonAscii = /[^\x00-\x7F\u2010-\u2027\u2018-\u201D]/.test(raw.title || '');
    const latinKeys = extractLatinKeywords(raw.title || '');
    return { raw, canonicalUrl, normTitle, tokens, ts, nonAscii, latinKeys };
  });

  const clusters: Array<{
    members: typeof prepared;
    reason: string;
  }> = [];

  for (const item of prepared) {
    let matchedCluster: (typeof clusters)[number] | null = null;
    for (const cluster of clusters) {
      for (const member of cluster.members) {
        const reason = detectDuplicateReason(item, member);
        if (reason) {
          matchedCluster = cluster;
          if (cluster.reason === 'single') cluster.reason = reason;
          break;
        }
      }
      if (matchedCluster) break;
    }
    if (matchedCluster) {
      matchedCluster.members.push(item);
    } else {
      clusters.push({ members: [item], reason: 'single' });
    }
  }

  const keptItems: T[] = [];
  const mergeReports: DuplicateGroupResult<T>['clusters'] = [];
  let mergedCount = 0;

  for (const cluster of clusters) {
    // Pick best representative by richness score, then newest timestamp
    const sorted = [...cluster.members].sort((a, b) => {
      const scoreDiff = scoreArticleRichness(b.raw) - scoreArticleRichness(a.raw);
      if (scoreDiff !== 0) return scoreDiff;
      return (b.ts ?? 0) - (a.ts ?? 0);
    });

    const winner = sorted[0];
    const fallbackImage = sorted.find((m) => m.raw.image_url && /^https?:\/\//i.test(m.raw.image_url))?.raw.image_url ?? null;
    const richestSummary =
      sorted
        .map((m) => (m.raw.summary || '').trim())
        .sort((a, b) => b.length - a.length)[0] || '';

    const enrichedWinner = {
      ...winner.raw,
      canonical_url: winner.canonicalUrl || winner.raw.link,
      fingerprint: computeArticleFingerprint(winner.raw),
      image_url: winner.raw.image_url || fallbackImage,
      summary: (winner.raw.summary || '').trim() || richestSummary,
    } as T;

    keptItems.push(enrichedWinner);

    if (sorted.length > 1) {
      mergedCount += sorted.length - 1;
      mergeReports.push({
        keptLink: enrichedWinner.link,
        keptTitle: enrichedWinner.title,
        droppedLinks: sorted.slice(1).map((m) => m.raw.link),
        reason: cluster.reason,
      });
    }
  }

  // Sort newest-first deterministically
  keptItems.sort((a, b) => (toTimestampMs(b.published_at) ?? 0) - (toTimestampMs(a.published_at) ?? 0));

  return {
    items: keptItems,
    mergedCount,
    clusters: mergeReports,
  };
}
