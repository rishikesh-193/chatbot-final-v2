import type { NewsItem } from './newsApi';
import { formatNewsDate } from './newsApi';
import { isApprovedCategory, type ChroniclesCategory } from './chronicles/categories';
import { deduplicateArticles, normalizeTitleForDedup } from './chronicles/dedup';
import {
  LEAD as STATIC_LEAD,
  LEAD_BODY as STATIC_LEAD_BODY,
  MID_STORIES as STATIC_MID_STORIES,
  ARCHIVE as STATIC_ARCHIVE,
  MOST_READ as STATIC_MOST_READ,
  IN_BRIEF as STATIC_IN_BRIEF,
  PHOTO_ESSAY as STATIC_PHOTO_ESSAY,
  type Story,
  type BriefItem,
  type PhotoEssayItem,
} from './chronicles';

export const LEAD_SIZE = 1;
export const RECENT_SIZE = 3;
export const TIER_SIZE = 26;
export const ARCHIVE_SIZE = 24;
export const LIVE_FEED_SIZE = LEAD_SIZE + RECENT_SIZE + TIER_SIZE;

export const DEFAULT_LIVE_WIRE_MAX_AGE_DAYS = 30;
export const DEFAULT_CURRENT_ISSUE_MAX_AGE_DAYS = 60;

export interface FreshnessPolicy {
  liveWireMaxAgeDays: number;
  currentIssueMaxAgeDays: number;
}

export type EditorialHighlightRecord = NewsItem & {
  featuredOnCover?: boolean;
  featuredRank?: number | null;
  viewsCount?: number | null;
  editorialStatus?: 'approved' | 'published' | 'rejected' | 'archived' | 'pending_review';
};

export function getFreshnessPolicy(override?: Partial<FreshnessPolicy>): FreshnessPolicy {
  const envLiveWire = Number(process.env.CHRONICLES_LIVE_WIRE_MAX_AGE_DAYS);
  const envCurrent = Number(process.env.CHRONICLES_CURRENT_ISSUE_MAX_AGE_DAYS);
  const liveWireMaxAgeDays =
    override?.liveWireMaxAgeDays ??
    (Number.isFinite(envLiveWire) && envLiveWire > 0 ? envLiveWire : DEFAULT_LIVE_WIRE_MAX_AGE_DAYS);
  const currentIssueMaxAgeDays =
    override?.currentIssueMaxAgeDays ??
    (Number.isFinite(envCurrent) && envCurrent > 0
      ? Math.max(liveWireMaxAgeDays, envCurrent)
      : Math.max(liveWireMaxAgeDays, DEFAULT_CURRENT_ISSUE_MAX_AGE_DAYS));
  return { liveWireMaxAgeDays, currentIssueMaxAgeDays };
}

function truncateToWords(text: string, maxWords: number): string {
  const clean = (text || '').replace(/\s+/g, ' ').trim();
  if (!clean) return '';
  const words = clean.split(' ');
  if (words.length <= maxWords) return clean;
  const sliced = words.slice(0, maxWords).join(' ');
  const lastStop = Math.max(sliced.lastIndexOf('.'), sliced.lastIndexOf('!'), sliced.lastIndexOf('?'));
  if (lastStop > sliced.length * 0.55) {
    return sliced.slice(0, lastStop + 1).trim();
  }
  return `${sliced.replace(/[,:;–—-]+$/, '')}…`;
}

function cleanNonEchoSummary(title: string, summary: string, source?: string): string {
  let clean = (summary || '').replace(/\s+/g, ' ').trim();
  if (!clean) return '';
  if (source) {
    const srcRe = new RegExp(`^${source.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*[—–:-]\\s*`, 'i');
    clean = clean.replace(srcRe, '').trim();
  }
  clean = clean.replace(/^(hyderabad|dundigal|bengaluru|chennai)\s*:\s*/i, '').trim();
  const normT = normalizeTitleForDedup(title);
  const normS = normalizeTitleForDedup(clean);
  if (!normS || normS === normT) return '';
  if (normT && normS.startsWith(normT) && clean.length - title.length < 30) return '';
  return clean;
}

export function toStory(item: NewsItem & { viewsCount?: number | null }): Story {
  const pubFormatted = formatNewsDate(item.published_at);
  const regFormatted = item.registration_deadline ? formatNewsDate(item.registration_deadline) : '';
  const eventStartFormatted = item.event_date ? formatNewsDate(item.event_date) : '';
  const eventEndFormatted = item.event_end_date ? formatNewsDate(item.event_end_date) : '';

  const eventRange =
    eventStartFormatted && eventEndFormatted && eventStartFormatted !== eventEndFormatted
      ? `${eventStartFormatted} – ${eventEndFormatted}`
      : eventStartFormatted;

  const eventBadge =
    item.event_kind === 'upcoming_announcement' ? 'Upcoming Event · ' : '';
  const regClause =
    regFormatted && regFormatted !== pubFormatted ? ` · Reg Closed ${regFormatted}` : '';
  const eventClause =
    eventRange && eventRange !== pubFormatted ? ` · Event ${eventRange}` : '';

  const cleanedSummary = cleanNonEchoSummary(item.title, item.summary, item.source);
  const leadParagraphs = Array.isArray(item.lead_paragraphs) && item.lead_paragraphs.length > 0
    ? item.lead_paragraphs
    : cleanedSummary
      ? [cleanedSummary]
      : [];

  return {
    section: item.category,
    title: item.title,
    dek: truncateToWords(cleanedSummary || leadParagraphs[0] || '', 55),
    briefDek: truncateToWords(cleanedSummary || leadParagraphs[0] || '', 26),
    leadParagraphs,
    sourceName: item.source,
    href: item.link,
    img: item.image_url || undefined,
    imageSource: item.image_source ?? (item.image_url ? item.source : null),
    meta: `${eventBadge}${item.source} · Published ${pubFormatted}${regClause}${eventClause}`,
    publishedAt: item.published_at,
    eventDate: item.event_date ?? null,
    eventEndDate: item.event_end_date ?? null,
    registrationDeadline: item.registration_deadline ?? null,
    collectedAt: item.collected_at ?? null,
    eventKind: item.event_kind ?? 'achievement',
    viewsCount: item.viewsCount ?? null,
  };
}

/**
 * Combines Worker items with Payload CMS editorial items using strict
 * single-source-of-truth precedence:
 * - Rejected CMS records suppress matching Worker items (canonical URL, URL,
 *   fingerprint, or normalized headline).
 * - Pending review and approved-but-unpublished records MUST NOT appear publicly.
 * - Only `status === 'published'` CMS records enter current news (`archived` stays archived).
 */
export function mergeEditorialAndWorkerFeeds(
  workerItems: NewsItem[],
  editorialItems: EditorialHighlightRecord[] = [],
  suppressedFingerprintsOrUrls: Set<string> = new Set(),
  suppressedNormalizedTitles: Set<string> = new Set()
): { current: EditorialHighlightRecord[]; rejectedCount: number } {
  const suppressed = new Set(suppressedFingerprintsOrUrls);
  const suppressedTitles = new Set(suppressedNormalizedTitles);
  const activeEditorial: EditorialHighlightRecord[] = [];
  let rejectedCount = 0;

  for (const ed of editorialItems) {
    if (!isApprovedCategory(ed.category)) {
      rejectedCount++;
      continue;
    }
    if (ed.editorialStatus === 'rejected') {
      rejectedCount++;
      if (ed.canonical_url) suppressed.add(ed.canonical_url);
      if (ed.link) suppressed.add(ed.link);
      if (ed.fingerprint) suppressed.add(ed.fingerprint);
      if (ed.title) suppressedTitles.add(normalizeTitleForDedup(ed.title));
      continue;
    }
    if (ed.editorialStatus === 'pending_review' || ed.editorialStatus === 'approved' || ed.editorialStatus === 'archived') {
      continue;
    }
    if (ed.editorialStatus === 'published' || !ed.editorialStatus) {
      activeEditorial.push(ed);
    }
  }

  const filteredWorker = workerItems.filter((item) => {
    if (!isApprovedCategory(item.category)) return false;
    if (item.canonical_url && suppressed.has(item.canonical_url)) return false;
    if (suppressed.has(item.link)) return false;
    if (item.fingerprint && suppressed.has(item.fingerprint)) return false;
    if (suppressedTitles.has(normalizeTitleForDedup(item.title))) return false;
    return true;
  });

  const combined = deduplicateArticles([...activeEditorial, ...filteredWorker]).items as EditorialHighlightRecord[];

  const editorialByKey = new Map<string, EditorialHighlightRecord>();
  for (const ed of activeEditorial) {
    if (ed.canonical_url) editorialByKey.set(ed.canonical_url, ed);
    if (ed.fingerprint) editorialByKey.set(ed.fingerprint, ed);
    editorialByKey.set(ed.link, ed);
  }

  const merged = combined.map((item) => {
    const match =
      (item.canonical_url && editorialByKey.get(item.canonical_url)) ||
      (item.fingerprint && editorialByKey.get(item.fingerprint)) ||
      editorialByKey.get(item.link);
    if (!match) return item;
    return {
      ...item,
      featuredOnCover: Boolean(match.featuredOnCover),
      featuredRank: match.featuredRank ?? null,
      viewsCount: match.viewsCount ?? null,
      origin: match.origin || item.origin,
    };
  });

  merged.sort((a, b) => {
    if (Boolean(a.featuredOnCover) !== Boolean(b.featuredOnCover)) {
      return a.featuredOnCover ? -1 : 1;
    }
    return Date.parse(b.published_at) - Date.parse(a.published_at);
  });

  return { current: merged, rejectedCount };
}

function getEffectiveAgeDays(item: NewsItem, nowMs: number): number {
  const pubMs = Date.parse(item.published_at);
  const ageMs = Number.isFinite(pubMs) ? Math.max(0, nowMs - pubMs) : Number.MAX_SAFE_INTEGER;
  return ageMs / (1000 * 60 * 60 * 24);
}

/**
 * Enforces configurable age-based freshness policy:
 * - `liveWire`: published within `liveWireMaxAgeDays` (default 30 days)
 * - `currentIssue`: published within `currentIssueMaxAgeDays` (default 60 days)
 * - `historicalArchive`: older than `currentIssueMaxAgeDays` plus Worker/CMS archive items
 */
export function partitionByFreshness(
  currentCandidates: EditorialHighlightRecord[],
  archivedCandidates: EditorialHighlightRecord[] = [],
  policyOverride?: Partial<FreshnessPolicy>,
  nowMs = Date.now()
): {
  liveWire: EditorialHighlightRecord[];
  currentIssue: EditorialHighlightRecord[];
  historicalArchive: EditorialHighlightRecord[];
  policy: FreshnessPolicy;
} {
  const policy = getFreshnessPolicy(policyOverride);
  const liveWire: EditorialHighlightRecord[] = [];
  const currentIssue: EditorialHighlightRecord[] = [];
  const agedOut: EditorialHighlightRecord[] = [];

  for (const item of currentCandidates) {
    if (!isApprovedCategory(item.category)) continue;
    const ageDays = getEffectiveAgeDays(item, nowMs);
    if (ageDays <= policy.liveWireMaxAgeDays) {
      liveWire.push(item);
    }
    if (ageDays <= policy.currentIssueMaxAgeDays) {
      currentIssue.push(item);
    } else {
      agedOut.push(item);
    }
  }

  const historicalArchive = deduplicateArticles([
    ...agedOut,
    ...archivedCandidates.filter((a) => isApprovedCategory(a.category)),
  ]).items as EditorialHighlightRecord[];

  return { liveWire, currentIssue, historicalArchive, policy };
}

export function buildLeadStory(
  currentIssueNews: NewsItem[],
  allowStaticFallback = true
): { story: Story | null; body: string[]; isFallback: boolean } {
  const valid = currentIssueNews.filter((item) => isApprovedCategory(item.category));
  if (valid.length === 0) {
    if (!allowStaticFallback) return { story: null, body: [], isFallback: false };
    return { story: STATIC_LEAD, body: STATIC_LEAD_BODY, isFallback: true };
  }
  const leadItem = valid[0];
  const story = toStory(leadItem);
  const paras = story.leadParagraphs ?? [];

  // Use first paragraph as editorial standfirst (or trimmed 35w deck) and render
  // full multi-paragraph body in the broadsheet columns below without duplicating prose.
  let dek = story.dek || '';
  let body: string[] = [];
  if (paras.length >= 2) {
    dek = truncateToWords(paras[0], 38);
    body = paras.slice(1);
  } else if (paras.length === 1 && paras[0].split(/\s+/).length > 45) {
    const sentences = paras[0].split(/(?<=[.!?])\s+(?=[A-Z])/);
    if (sentences.length >= 2) {
      dek = sentences[0];
      body = [sentences.slice(1).join(' ')];
    }
  }

  return {
    story: { ...story, dek },
    body,
    isFallback: false,
  };
}

export function buildRecentStories(
  currentIssueNews: NewsItem[],
  allowStaticFallback = true
): Story[] {
  const valid = currentIssueNews.filter((item) => isApprovedCategory(item.category));
  if (valid.length === 0) {
    return allowStaticFallback ? STATIC_MID_STORIES : [];
  }
  return valid.slice(LEAD_SIZE, LEAD_SIZE + RECENT_SIZE).map(toStory);
}

export function buildTierStories(currentIssueNews: NewsItem[]): Story[] {
  const valid = currentIssueNews.filter((item) => isApprovedCategory(item.category));
  return valid.slice(LEAD_SIZE + RECENT_SIZE, LEAD_SIZE + RECENT_SIZE + TIER_SIZE).map(toStory);
}

export function buildTickerHeadlines(
  liveWireNews: NewsItem[],
  hasLiveFeed: boolean
): Array<{ title: string; category: ChroniclesCategory }> {
  const valid = liveWireNews.filter((item) => isApprovedCategory(item.category));
  if (valid.length > 0) {
    return valid.slice(0, 10).map((item) => ({
      title: item.title,
      category: item.category,
    }));
  }
  if (hasLiveFeed) {
    return [];
  }
  return STATIC_IN_BRIEF.map((b) => ({
    title: `${b.lead} — ${b.body.replace(/^[^—]+—\s*/, '')}`,
    category: b.category,
  }));
}

export function buildInBrief(
  currentIssueNews: NewsItem[],
  hasLiveFeed = false
): BriefItem[] {
  const valid = currentIssueNews.filter((item) => isApprovedCategory(item.category));
  if (valid.length === 0) return hasLiveFeed ? [] : STATIC_IN_BRIEF;

  return valid.slice(0, 6).map((item) => {
    const shortDate = (() => {
      try {
        return new Date(item.published_at).toLocaleDateString('en-IN', {
          day: '2-digit',
          month: 'short',
          timeZone: 'Asia/Kolkata',
        });
      } catch {
        return '';
      }
    })();
    const cleanedDigest = cleanNonEchoSummary(
      item.title,
      item.lead_paragraphs?.[0] || item.summary,
      item.source
    );
    const briefDigest = truncateToWords(cleanedDigest, 26);
    const headlineShort = truncateToWords(item.title, 12);
    return {
      date: shortDate,
      category: item.category,
      lead: headlineShort,
      body: briefDigest || item.source,
      href: item.link,
    };
  });
}

export function buildHighlightsRail(
  currentIssueNews: EditorialHighlightRecord[],
  historicalArchiveNews: EditorialHighlightRecord[] = []
): {
  heading: string;
  sublabel: string;
  hasVerifiedMetrics: boolean;
  stories: Story[];
} {
  const pool: EditorialHighlightRecord[] = [...currentIssueNews, ...historicalArchiveNews].filter(
    (item) => isApprovedCategory(item.category)
  );
  const withViews = pool.filter(
    (item) => typeof item.viewsCount === 'number' && Number.isFinite(item.viewsCount) && item.viewsCount > 0
  );

  if (withViews.length >= 3) {
    const sorted = deduplicateArticles(
      [...withViews].sort((a, b) => (b.viewsCount ?? 0) - (a.viewsCount ?? 0))
    ).items.slice(0, 5);
    return {
      heading: 'Most Read',
      sublabel: 'Verified readership metrics',
      hasVerifiedMetrics: true,
      stories: sorted.map(toStory),
    };
  }

  if (pool.length > 0) {
    const picks: NewsItem[] = [];
    const seenCat = new Set<string>();
    const seenHref = new Set<string>();

    for (const item of pool) {
      if (!seenCat.has(item.category)) {
        picks.push(item);
        seenCat.add(item.category);
        seenHref.add(item.link);
      }
      if (picks.length >= 5) break;
    }
    for (const item of pool) {
      if (picks.length >= 5) break;
      if (!seenHref.has(item.link)) {
        picks.push(item);
        seenHref.add(item.link);
      }
    }

    return {
      heading: 'Editorial Highlights',
      sublabel: 'Curated across all 6 categories',
      hasVerifiedMetrics: false,
      stories: picks.map(toStory),
    };
  }

  return {
    heading: 'Editorial Highlights',
    sublabel: 'Verified institutional record',
    hasVerifiedMetrics: false,
    stories: STATIC_MOST_READ,
  };
}

export function buildPhotoEssay(
  liveNews: NewsItem[],
  archivedNews: NewsItem[] = [],
  excludeLinks: Set<string> = new Set()
): PhotoEssayItem[] {
  const pool = [...liveNews, ...archivedNews].filter(
    (item) =>
      isApprovedCategory(item.category) &&
      typeof item.image_url === 'string' &&
      /^https?:\/\//i.test(item.image_url)
  );

  const uniqueAll = deduplicateArticles(pool).items;
  const freshVisuals = uniqueAll.filter((item) => !excludeLinks.has(item.link));
  const ordered = [...freshVisuals, ...uniqueAll.filter((item) => excludeLinks.has(item.link))];

  const picks: PhotoEssayItem[] = [];
  const seenImg = new Set<string>();
  const seenCat = new Set<string>();

  // First pass: diverse categories + distinct photo URLs (preferring stories not repeated in Cover/Recent)
  for (const item of ordered) {
    if (picks.length >= 3) break;
    if (!item.image_url || seenImg.has(item.image_url) || seenCat.has(item.category)) continue;
    seenImg.add(item.image_url);
    seenCat.add(item.category);
    picks.push({
      tag: `${formatNewsDate(item.published_at)} · Photo: ${item.image_source || item.source}`,
      category: item.category,
      title: item.title,
      href: item.link,
      img: item.image_url,
    });
  }

  // Second pass: remaining distinct photo URLs
  for (const item of ordered) {
    if (picks.length >= 3) break;
    if (!item.image_url || seenImg.has(item.image_url)) continue;
    seenImg.add(item.image_url);
    picks.push({
      tag: `${formatNewsDate(item.published_at)} · Photo: ${item.image_source || item.source}`,
      category: item.category,
      title: item.title,
      href: item.link,
      img: item.image_url,
    });
  }

  // Fill any remaining slots (< 3 dynamic photos) with genuine archived campus event photos
  for (const fallback of STATIC_PHOTO_ESSAY) {
    if (picks.length >= 3) break;
    if (!seenImg.has(fallback.img)) {
      seenImg.add(fallback.img);
      picks.push(fallback);
    }
  }

  return picks;
}

export function buildArchiveStories(
  archivedNews: NewsItem[],
  excludeLinks: Set<string> = new Set(),
  hasLiveFeed = false
): Story[] {
  const valid = archivedNews.filter(
    (item) => isApprovedCategory(item.category) && !excludeLinks.has(item.link)
  );
  if (valid.length === 0) return hasLiveFeed ? [] : STATIC_ARCHIVE;
  return deduplicateArticles(valid).items.slice(0, ARCHIVE_SIZE).map(toStory);
}
