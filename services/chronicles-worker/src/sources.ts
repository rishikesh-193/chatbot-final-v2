import {
  buildExtractiveContent,
  cleanHeadline,
  decodeHtmlEntities,
  extractParagraphsFromHtml,
  extractPublisherMetadataFromHtml,
  isValidImageCandidateUrl,
  summarizeArticleWithGroq,
  validateRemoteImageUrl,
} from './enrichment';

export interface DiscoveredArticleInput {
  sourceId: string;
  sourceLabel: string;
  title: string;
  link: string;
  summary: string;
  lead_paragraphs?: string[];
  source: string;
  image_url: string | null;
  image_width?: number | null;
  image_height?: number | null;
  image_source?: string | null;
  published_at: string;
  event_date: string | null;
  event_end_date: string | null;
  registration_deadline: string | null;
  collected_at: string;
  event_kind: 'achievement' | 'upcoming_announcement';
  hintedCategory?: string;
}

export interface DiscoveryQuerySpec {
  id: string;
  label: string;
  kind: 'telanganatoday_wp_api' | 'google_news_rss' | 'bing_news_rss' | 'unstop_api' | 'official_cms_json';
  url: string;
  hintedCategory?: string;
}

export interface SourceFetchOutcome {
  sourceId: string;
  sourceLabel: string;
  ok: boolean;
  httpStatus: number | null;
  outboundRequests: number;
  items: DiscoveredArticleInput[];
  errorMessage?: string;
}

const GOOGLE_NEWS_BASE = 'https://news.google.com/rss/search';
const BING_NEWS_BASE = 'https://www.bing.com/news/search';
const TT_WP_BASE = 'https://telanganatoday.com/wp-json/wp/v2';

export function buildDiscoveryQueries(officialFeedUrl?: string): DiscoveryQuerySpec[] {
  const gUrl = (q: string) =>
    `${GOOGLE_NEWS_BASE}?q=${encodeURIComponent(q)}&hl=en-IN&gl=IN&ceid=IN:en`;
  const bUrl = (q: string) =>
    `${BING_NEWS_BASE}?q=${encodeURIComponent(q)}&format=rss`;

  const specs: DiscoveryQuerySpec[] = [
    {
      id: 'telanganatoday_wp_direct',
      label: 'Telangana Today — Direct Publisher REST API',
      kind: 'telanganatoday_wp_api',
      url: `${TT_WP_BASE}/posts?search=MLRIT&per_page=25&page=1&_fields=id,date_gmt,link,title,excerpt,content,featured_media`,
    },
    {
      id: 'unstop_hackathons',
      label: 'Unstop — MLRIT Hackathons',
      kind: 'unstop_api',
      url: 'https://unstop.com/api/public/opportunity/search-result?opportunity=hackathons&searchTerm=MLRIT',
      hintedCategory: 'Hackathons',
    },
    {
      id: 'bing_awards_partnerships',
      label: 'Bing News — Awards & Industry MoUs',
      kind: 'bing_news_rss',
      url: bUrl('"MLR Institute of Technology" OR "MLRIT" (award OR NIRF OR NAAC OR MoU OR partnership)'),
    },
    {
      id: 'bing_students_hackathons_sports',
      label: 'Bing News — Students, Hackathons, Conferences & Sports',
      kind: 'bing_news_rss',
      url: bUrl('"MLR Institute of Technology" OR "MLRIT" (hackathon OR conference OR IEEE OR scholarship OR sports OR medal)'),
    },
    {
      id: 'gnews_awards',
      label: 'Google News — Institutional Awards',
      kind: 'google_news_rss',
      url: gUrl('"MLRIT" OR "MLR Institute of Technology" (award OR awards OR NIRF OR NAAC OR NBA OR ranking OR GEMS OR excellence)'),
      hintedCategory: 'Institutional Awards',
    },
    {
      id: 'gnews_students',
      label: 'Google News — Student Achievements',
      kind: 'google_news_rss',
      url: gUrl('"MLRIT" OR "MLR Institute of Technology" (students OR scholarship OR fellowship OR patent OR "Viksit Bharat" OR drone)'),
      hintedCategory: 'Student Achievements',
    },
    {
      id: 'gnews_partnerships',
      label: 'Google News — Industry Partnerships',
      kind: 'google_news_rss',
      url: gUrl('"MLRIT" OR "MLR Institute of Technology" (MoU OR partnership OR MongoDB OR Virtusa OR "Memorandum of Understanding" OR "Centre of Excellence")'),
      hintedCategory: 'Industry Partnerships',
    },
    {
      id: 'gnews_hackathons',
      label: 'Google News — Hackathons',
      kind: 'google_news_rss',
      url: gUrl('"MLRIT" OR "MLR Institute of Technology" (hackathon OR "Smart India Hackathon" OR ZENITH OR ZIGNASA OR IGNITIA OR ideathon)'),
      hintedCategory: 'Hackathons',
    },
    {
      id: 'gnews_conferences',
      label: 'Google News — Academic Conferences',
      kind: 'google_news_rss',
      url: gUrl('"MLRIT" OR "MLR Institute of Technology" ("International Conference" OR "National Conference" OR ICTIEE OR IASF OR symposium OR conclave OR IEEE)'),
      hintedCategory: 'Academic Conferences',
    },
    {
      id: 'gnews_sports',
      label: 'Google News — Sports Achievements',
      kind: 'google_news_rss',
      url: gUrl('"MLRIT" OR "MLR Institute of Technology" (sports OR tournament OR championship OR gold OR medal OR athletics OR swimming OR rockball OR JNTUH)'),
      hintedCategory: 'Sports Achievements',
    },
  ];

  if (officialFeedUrl && /^https?:\/\//i.test(officialFeedUrl.trim())) {
    specs.push({
      id: 'official_cms_feed',
      label: 'Official MLRIT CMS Feed',
      kind: 'official_cms_json',
      url: officialFeedUrl.trim(),
    });
  }

  return specs;
}

function stripHtmlTags(raw: string): string {
  return decodeHtmlEntities(raw)
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function extractTag(block: string, tagName: string): string {
  const re = new RegExp(`<${tagName}(?:\\s[^>]*)?>([\\s\\S]*?)<\\/${tagName}>`, 'i');
  const m = block.match(re);
  return m ? decodeHtmlEntities(m[1]) : '';
}

function extractAttr(block: string, tagName: string, attrName: string): string {
  const re = new RegExp(`<${tagName}[^>]*\\s${attrName}=["']([^"']+)["']`, 'i');
  const m = block.match(re);
  return m ? decodeHtmlEntities(m[1]) : '';
}

function parseIsoOrFallback(raw: string): string {
  const normalized = raw && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/.test(raw.trim())
    ? `${raw.trim()}Z`
    : raw;
  const ms = Date.parse(normalized);
  if (Number.isFinite(ms)) return new Date(ms).toISOString();
  return new Date().toISOString();
}

function parseOptionalIso(raw: unknown): string | null {
  if (typeof raw !== 'string' || !raw.trim()) return null;
  const ms = Date.parse(raw);
  return Number.isFinite(ms) ? new Date(ms).toISOString() : null;
}

function cleanEventImage(url: unknown, dims?: { width?: number | null; height?: number | null }): string | null {
  return isValidImageCandidateUrl(url, dims) ? url.trim() : null;
}

function extractUnstopImageUrl(row: Record<string, unknown>, detail?: Record<string, unknown>): string | null {
  const candidates: Array<{ url: unknown; dims?: { width?: number | null; height?: number | null } }> = [
    { url: detail?.banner_desktop && typeof detail.banner_desktop === 'object' ? (detail.banner_desktop as Record<string, unknown>).image_url : detail?.banner_desktop },
    { url: detail?.banner_mobile && typeof detail.banner_mobile === 'object' ? (detail.banner_mobile as Record<string, unknown>).image_url : detail?.banner_mobile },
    { url: row.banner_desktop && typeof row.banner_desktop === 'object' ? (row.banner_desktop as Record<string, unknown>).image_url : row.banner_desktop },
    { url: row.banner_mobile && typeof row.banner_mobile === 'object' ? (row.banner_mobile as Record<string, unknown>).image_url : row.banner_mobile },
    { url: row.thumb },
  ];

  for (const c of candidates) {
    const cleaned = cleanEventImage(c.url, c.dims);
    if (cleaned) return cleaned;
  }
  return null;
}

const MONTH_INDEX: Record<string, number> = {
  january: 0, jan: 0,
  february: 1, feb: 1,
  march: 2, mar: 2,
  april: 3, apr: 3,
  may: 4,
  june: 5, jun: 5,
  july: 6, jul: 6,
  august: 7, aug: 7,
  september: 8, sep: 8, sept: 8,
  october: 9, oct: 9,
  november: 10, nov: 10,
  december: 11, dec: 11,
};

/**
 * Extracts explicit hackathon on-site event dates from Unstop competition `details` HTML
 * (e.g., "Event Dates: 17 December 2026: AWS Student Community Day ... 19 December 2026: Hackathon Finale")
 * so listing `end_date` (Round 1 / submission close) is never confused with the actual event schedule.
 */
export function extractEventDatesFromHtml(
  detailsHtml: string
): { startIso: string | null; endIso: string | null } {
  const clean = stripHtmlTags(detailsHtml);
  const sectionMatch = clean.match(/Event Dates?\s*:?\s*(.{0,350})/i);
  const haystack = sectionMatch ? sectionMatch[1] : clean;

  const matches: number[] = [];
  const re = /\b(\d{1,2})(?:st|nd|rd|th)?\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d{2})\b/gi;
  let m: RegExpExecArray | null;
  while ((m = re.exec(haystack)) !== null) {
    const day = Number(m[1]);
    const month = MONTH_INDEX[m[2].toLowerCase()];
    const year = Number(m[3]);
    if (month !== undefined && day >= 1 && day <= 31) {
      matches.push(Date.UTC(year, month, day, 9, 0, 0) - 5.5 * 3600 * 1000);
    }
  }

  if (matches.length === 0) return { startIso: null, endIso: null };
  matches.sort((a, b) => a - b);
  return {
    startIso: new Date(matches[0]).toISOString(),
    endIso: new Date(matches[matches.length - 1]).toISOString(),
  };
}

export function parseRssItems(
  xml: string,
  spec: DiscoveryQuerySpec,
  collectedAt = new Date().toISOString()
): DiscoveredArticleInput[] {
  const items: DiscoveredArticleInput[] = [];
  const itemMatches = xml.match(/<item\b[\s\S]*?<\/item>/gi) ?? [];

  for (const block of itemMatches) {
    const rawTitle = extractTag(block, 'title');
    const title = cleanHeadline(rawTitle);
    const link = extractTag(block, 'link');
    const rawDesc = extractTag(block, 'description');
    const strippedDesc = stripHtmlTags(rawDesc).slice(0, 480);
    const pubDateRaw = extractTag(block, 'pubDate') || extractTag(block, 'dc:date');
    const sourceTag = stripHtmlTags(extractTag(block, 'source'));
    const imageUrl = cleanEventImage(
      extractAttr(block, 'media:content', 'url') ||
      extractAttr(block, 'enclosure', 'url') ||
      extractAttr(block, 'News:Image', 'src')
    );

    if (!title || !link || !/^https?:\/\//i.test(link)) continue;

    let source = sourceTag;
    if (!source) {
      const suffixMatch = decodeHtmlEntities(rawTitle).match(/\s[-–|]\s([^-–|]{2,45})$/);
      source = suffixMatch ? suffixMatch[1].trim() : spec.label.split('—')[0].trim();
    }

    const extractive = buildExtractiveContent(title, strippedDesc ? [strippedDesc] : [], strippedDesc, source);

    items.push({
      sourceId: spec.id,
      sourceLabel: spec.label,
      title,
      link,
      summary: extractive.summary,
      lead_paragraphs: extractive.leadParagraphs,
      source,
      image_url: imageUrl,
      image_source: imageUrl ? source : null,
      published_at: parseIsoOrFallback(pubDateRaw),
      event_date: null,
      event_end_date: null,
      registration_deadline: null,
      collected_at: collectedAt,
      event_kind: 'achievement',
      hintedCategory: spec.hintedCategory,
    });
  }

  return items;
}

export interface WpPostRow {
  id: number;
  date_gmt?: string;
  link?: string;
  title?: { rendered?: string };
  excerpt?: { rendered?: string };
  content?: { rendered?: string };
  featured_media?: number;
}

export interface WpMediaRow {
  id: number;
  source_url?: string;
  mime_type?: string;
  media_details?: { width?: number; height?: number };
}

export function parseTelanganaTodayWpPosts(
  posts: WpPostRow[],
  mediaById: Record<number, WpMediaRow>,
  spec: DiscoveryQuerySpec,
  collectedAt = new Date().toISOString()
): DiscoveredArticleInput[] {
  const results: DiscoveredArticleInput[] = [];
  for (const post of posts) {
    const title = cleanHeadline(post.title?.rendered || '');
    const link = typeof post.link === 'string' ? post.link.trim() : '';
    if (!title || !/^https?:\/\//i.test(link)) continue;

    const excerpt = stripHtmlTags(post.excerpt?.rendered || '');
    const paragraphs = extractParagraphsFromHtml(post.content?.rendered || '');
    const extractive = buildExtractiveContent(title, paragraphs, excerpt, 'Telangana Today');

    const media = post.featured_media ? mediaById[post.featured_media] : undefined;
    const w = media?.media_details?.width ?? null;
    const h = media?.media_details?.height ?? null;
    const imgUrl = cleanEventImage(media?.source_url, { width: w, height: h });

    results.push({
      sourceId: spec.id,
      sourceLabel: spec.label,
      title,
      link,
      summary: extractive.summary || excerpt,
      lead_paragraphs: extractive.leadParagraphs,
      source: 'Telangana Today',
      image_url: imgUrl,
      image_width: imgUrl ? w : null,
      image_height: imgUrl ? h : null,
      image_source: imgUrl ? 'Telangana Today' : null,
      published_at: parseIsoOrFallback(post.date_gmt || ''),
      event_date: null,
      event_end_date: null,
      registration_deadline: null,
      collected_at: collectedAt,
      event_kind: 'achievement',
      hintedCategory: spec.hintedCategory,
    });
  }
  return results;
}

export function parseUnstopJson(
  payload: unknown,
  spec: DiscoveryQuerySpec,
  collectedAt = new Date().toISOString(),
  competitionDetailsById: Record<string, { details?: string; start_date?: string | null; end_date?: string | null; banner_mobile?: unknown; banner_desktop?: unknown }> = {}
): DiscoveredArticleInput[] {
  if (!payload || typeof payload !== 'object') return [];
  const dataObj = (payload as Record<string, unknown>).data as Record<string, unknown> | undefined;
  const rows = Array.isArray(dataObj?.data) ? (dataObj.data as Array<Record<string, unknown>>) : [];

  const results: DiscoveredArticleInput[] = [];
  for (const row of rows) {
    const id = String(row.id ?? '');
    const rawTitle = typeof row.title === 'string' ? row.title.trim() : '';
    const seoUrl = typeof row.seo_url === 'string' ? row.seo_url.trim() : '';
    const publicUrl = typeof row.public_url === 'string' ? row.public_url.trim() : '';
    const link = /^https?:\/\//i.test(seoUrl)
      ? seoUrl
      : publicUrl
        ? `https://unstop.com/${publicUrl.replace(/^\/+/, '')}`
        : '';
    const org =
      row.organisation && typeof row.organisation === 'object'
        ? String((row.organisation as Record<string, unknown>).name || '')
        : '';
    const reqObj =
      row.regnRequirements && typeof row.regnRequirements === 'object'
        ? (row.regnRequirements as Record<string, unknown>)
        : {};

    const detail = competitionDetailsById[id];
    const parsedFromHtml = detail?.details ? extractEventDatesFromHtml(detail.details) : { startIso: null, endIso: null };

    const pubRaw =
      parseOptionalIso(reqObj.start_regn_dt) ||
      parseOptionalIso(row.approved_date) ||
      parseOptionalIso(row.updated_at) ||
      collectedAt;

    const registrationDeadline = parseOptionalIso(reqObj.end_regn_dt);
    const roundEndDate = parseOptionalIso(row.end_date);
    const eventStartDate = parsedFromHtml.startIso || parseOptionalIso(row.start_date) || roundEndDate;
    const eventEndDate = parsedFromHtml.endIso || roundEndDate || eventStartDate;

    const imgRaw = extractUnstopImageUrl(row, detail);

    if (!rawTitle || !link) continue;
    if (!/\bmlrit\b|\bmlr\s+institute\s+of\s+technology\b/i.test(`${rawTitle} ${org} ${link}`)) continue;
    if (/\bmlritm\b/i.test(`${rawTitle} ${org}`) && !/\bmlrit\b/i.test(org.replace(/mlritm/gi, ''))) continue;

    let title = rawTitle;
    if (rawTitle.length < 10 && /ignitia/i.test(link)) {
      title = `IGNITIA 2K26 Hackathon — ${org}`;
    } else if (!/hackathon/i.test(rawTitle) && row.type === 'hackathons') {
      title = `${rawTitle} Hackathon at MLRIT`;
    }

    const terminalMs = eventEndDate ? Date.parse(eventEndDate) : NaN;
    const isPastEvent = Number.isFinite(terminalMs) && terminalMs < Date.now() - 24 * 60 * 60 * 1000;
    const eventKind: 'achievement' | 'upcoming_announcement' = !isPastEvent ? 'upcoming_announcement' : 'achievement';

    const detailParas = detail?.details ? extractParagraphsFromHtml(detail.details) : [];
    const scheduleParts: string[] = [];
    if (registrationDeadline) scheduleParts.push(`Registration closed ${registrationDeadline.slice(0, 10)}`);
    if (eventStartDate && eventEndDate) {
      scheduleParts.push(
        eventStartDate.slice(0, 10) === eventEndDate.slice(0, 10)
          ? `Event date ${eventStartDate.slice(0, 10)}`
          : `Event dates ${eventStartDate.slice(0, 10)} to ${eventEndDate.slice(0, 10)}`
      );
    }

    const introLine = `Organized by ${org || 'MLR Institute of Technology (MLRIT), Hyderabad'} on Unstop${scheduleParts.length ? ` (${scheduleParts.join(' · ')})` : ''}.`;
    const extractive = buildExtractiveContent(title, [introLine, ...detailParas], introLine, 'Unstop');

    results.push({
      sourceId: spec.id,
      sourceLabel: spec.label,
      title,
      link,
      summary: extractive.summary || introLine,
      lead_paragraphs: extractive.leadParagraphs.length > 0 ? extractive.leadParagraphs : [introLine],
      source: 'Unstop',
      image_url: imgRaw,
      image_source: imgRaw ? 'Unstop' : null,
      published_at: pubRaw,
      event_date: eventStartDate,
      event_end_date: eventEndDate,
      registration_deadline: registrationDeadline,
      collected_at: collectedAt,
      event_kind: eventKind,
      hintedCategory: 'Hackathons',
    });
  }

  return results;
}

export async function fetchDiscoverySource(
  spec: DiscoveryQuerySpec,
  fetchImpl: typeof fetch = fetch,
  timeoutMs = 10000
): Promise<SourceFetchOutcome> {
  const collectedAt = new Date().toISOString();
  let outboundRequests = 0;

  try {
    if (spec.kind === 'telanganatoday_wp_api') {
      const allItems: DiscoveredArticleInput[] = [];
      let lastStatus: number | null = null;

      // Fetch page 1 and page 2 politely in sequence (covers ~16 months of direct URLs + 1280x750 photos)
      for (const page of [1, 2]) {
        const pageUrl = spec.url.replace('page=1', `page=${page}`);
        outboundRequests++;
        let res: Response;
        try {
          res = await fetchImpl(pageUrl, {
            signal: AbortSignal.timeout(Math.max(timeoutMs, 12000)),
            headers: {
              'User-Agent': 'Mozilla/5.0 (compatible; MLRITChroniclesWorker/2.0)',
              Accept: 'application/json',
            },
          });
          lastStatus = res.status;
        } catch (err) {
          if (page === 1) throw err;
          break;
        }

        if (!res.ok) {
          if (page === 1) {
            return {
              sourceId: spec.id,
              sourceLabel: spec.label,
              ok: false,
              httpStatus: res.status,
              outboundRequests,
              items: [],
              errorMessage: `HTTP ${res.status}`,
            };
          }
          break;
        }

        const posts = (await res.json()) as WpPostRow[];
        if (!Array.isArray(posts) || posts.length === 0) break;

        const mediaIds = Array.from(
          new Set(posts.map((p) => p.featured_media).filter((id): id is number => typeof id === 'number' && id > 0))
        );
        const mediaMap: Record<number, WpMediaRow> = {};

        if (mediaIds.length > 0) {
          try {
            outboundRequests++;
            const mediaRes = await fetchImpl(
              `${TT_WP_BASE}/media?include=${mediaIds.join(',')}&per_page=50&_fields=id,source_url,mime_type,media_details`,
              {
                signal: AbortSignal.timeout(10000),
                headers: { 'User-Agent': 'Mozilla/5.0 (compatible; MLRITChroniclesWorker/2.0)', Accept: 'application/json' },
              }
            );
            if (mediaRes.ok) {
              const mediaRows = (await mediaRes.json()) as WpMediaRow[];
              if (Array.isArray(mediaRows)) {
                for (const m of mediaRows) mediaMap[m.id] = m;
              }
            }
          } catch {
            // Non-fatal: posts retain direct publisher URLs and body text
          }
        }

        allItems.push(...parseTelanganaTodayWpPosts(posts, mediaMap, spec, collectedAt));
      }

      return {
        sourceId: spec.id,
        sourceLabel: spec.label,
        ok: true,
        httpStatus: lastStatus ?? 200,
        outboundRequests,
        items: allItems,
      };
    }

    outboundRequests = 1;
    const res = await fetchImpl(spec.url, {
      signal: AbortSignal.timeout(timeoutMs),
      headers: {
        'User-Agent': 'Mozilla/5.0 (compatible; MLRITChroniclesWorker/2.0)',
        Accept: spec.kind.endsWith('rss')
          ? 'application/rss+xml, application/xml, text/xml'
          : 'application/json',
      },
    });

    if (!res.ok) {
      return {
        sourceId: spec.id,
        sourceLabel: spec.label,
        ok: false,
        httpStatus: res.status,
        outboundRequests,
        items: [],
        errorMessage: `HTTP ${res.status}`,
      };
    }

    if (spec.kind === 'google_news_rss' || spec.kind === 'bing_news_rss') {
      const xml = await res.text();
      return {
        sourceId: spec.id,
        sourceLabel: spec.label,
        ok: true,
        httpStatus: res.status,
        outboundRequests,
        items: parseRssItems(xml, spec, collectedAt),
      };
    }

    if (spec.kind === 'unstop_api') {
      const json = (await res.json()) as Record<string, unknown>;
      const rawRows = (((json?.data as Record<string, unknown> | undefined)?.data) ?? []) as Array<Record<string, unknown>>;
      const detailsMap: Record<string, { details?: string; start_date?: string | null; end_date?: string | null; banner_mobile?: unknown; banner_desktop?: unknown }> = {};

      const mlritIds = rawRows
        .filter((r) => {
          const org = r.organisation && typeof r.organisation === 'object' ? String((r.organisation as Record<string, unknown>).name || '') : '';
          return /\bmlrit\b|\bmlr\s+institute\s+of\s+technology\b/i.test(`${r.title ?? ''} ${org}`);
        })
        .slice(0, 4)
        .map((r) => String(r.id ?? ''))
        .filter(Boolean);

      for (const cid of mlritIds) {
        try {
          outboundRequests++;
          const dRes = await fetchImpl(`https://unstop.com/api/public/competition/${cid}`, {
            signal: AbortSignal.timeout(5000),
            headers: { 'User-Agent': 'Mozilla/5.0 (compatible; MLRITChroniclesWorker/2.0)', Accept: 'application/json' },
          });
          if (dRes.ok) {
            const dJson = (await dRes.json()) as { data?: { competition?: { details?: string; start_date?: string | null; end_date?: string | null; banner_mobile?: unknown; banner_desktop?: unknown } } };
            if (dJson?.data?.competition) detailsMap[cid] = dJson.data.competition;
          }
        } catch {
          // Non-fatal
        }
      }

      return {
        sourceId: spec.id,
        sourceLabel: spec.label,
        ok: true,
        httpStatus: res.status,
        outboundRequests,
        items: parseUnstopJson(json, spec, collectedAt, detailsMap),
      };
    }

    const json = (await res.json()) as Record<string, unknown>;
    const docs = Array.isArray(json.docs)
      ? (json.docs as Array<Record<string, unknown>>)
      : Array.isArray(json.items)
        ? (json.items as Array<Record<string, unknown>>)
        : [];
    const items: DiscoveredArticleInput[] = [];
    for (const d of docs) {
      const title = cleanHeadline(typeof d.title === 'string' ? d.title : '');
      const link = typeof (d.sourceUrl ?? d.link) === 'string' ? String(d.sourceUrl ?? d.link).trim() : '';
      if (!title || !/^https?:\/\//i.test(link)) continue;
      const summaryText = typeof d.summary === 'string' ? d.summary.trim() : '';
      const imageUrl = cleanEventImage(d.imageUrl ?? d.image_url);
      items.push({
        sourceId: spec.id,
        sourceLabel: spec.label,
        title,
        link,
        summary: summaryText,
        lead_paragraphs: Array.isArray(d.leadParagraphs) ? d.leadParagraphs.filter((x): x is string => typeof x === 'string') : summaryText ? [summaryText] : [],
        source: typeof (d.sourceName ?? d.source) === 'string' ? String(d.sourceName ?? d.source) : 'MLRIT Official',
        image_url: imageUrl,
        image_source: imageUrl ? 'MLRIT Official' : null,
        published_at: parseIsoOrFallback(String(d.publishedAt ?? d.published_at ?? '')),
        event_date: parseOptionalIso(d.eventDate ?? d.event_date),
        event_end_date: parseOptionalIso(d.eventEndDate ?? d.event_end_date),
        registration_deadline: parseOptionalIso(d.registrationDeadline ?? d.registration_deadline),
        collected_at: collectedAt,
        event_kind: d.eventKind === 'upcoming_announcement' ? 'upcoming_announcement' : 'achievement',
        hintedCategory: typeof d.category === 'string' ? d.category : undefined,
      });
    }
    return {
      sourceId: spec.id,
      sourceLabel: spec.label,
      ok: true,
      httpStatus: res.status,
      outboundRequests,
      items,
    };
  } catch (err) {
    return {
      sourceId: spec.id,
      sourceLabel: spec.label,
      ok: false,
      httpStatus: null,
      outboundRequests,
      items: [],
      errorMessage: err instanceof Error ? err.message : 'fetch_failed',
    };
  }
}

/**
 * Bounded enrichment for accepted non-wrapper articles lacking verified photos or
 * full extracted paragraphs (max 6 direct publisher fetches, stopping on any anti-bot challenge).
 */
export async function enrichAcceptedArticles<
  T extends DiscoveredArticleInput & {
    enableAiSummary?: boolean;
    groqApiKey?: string;
    groqModel?: string;
  }
>(
  articles: T[],
  options: {
    fetchImpl?: typeof fetch;
    enableAi?: boolean;
    groqApiKey?: string;
    groqModel?: string;
    maxHtmlProbes?: number;
    maxImageProbes?: number;
  } = {}
): Promise<{
  items: T[];
  extraRequests: number;
  blockedPublishers: string[];
}> {
  const fetchImpl = options.fetchImpl ?? fetch;
  const maxHtmlProbes = options.maxHtmlProbes ?? 6;
  const maxImageProbes = options.maxImageProbes ?? 10;
  let extraRequests = 0;
  let htmlProbesUsed = 0;
  let imageProbesUsed = 0;
  const blockedHosts = new Set<string>();
  const blockedPublishers: string[] = [];

  for (const art of articles) {
    let host = '';
    try {
      host = new URL(art.link).hostname.toLowerCase();
    } catch {
      continue;
    }
    if (host === 'news.google.com' || blockedHosts.has(host)) continue;

    const needsBody = !art.lead_paragraphs || art.lead_paragraphs.length === 0 || (art.summary || '').length < 80;
    const needsImage = !art.image_url;

    if ((needsBody || needsImage) && htmlProbesUsed < maxHtmlProbes && art.sourceId !== 'telanganatoday_wp_direct') {
      htmlProbesUsed++;
      extraRequests++;
      try {
        const res = await fetchImpl(art.link, {
          signal: AbortSignal.timeout(5000),
          headers: {
            'User-Agent': 'Mozilla/5.0 (compatible; MLRITChroniclesWorker/2.0)',
            Accept: 'text/html,application/xhtml+xml',
          },
        });
        if (res.status === 403 || res.status === 429) {
          blockedHosts.add(host);
          blockedPublishers.push(`${host}:HTTP_${res.status}`);
          continue;
        }
        if (res.ok && (res.headers.get('content-type') || '').includes('text/html')) {
          const html = await res.text();
          const extracted = extractPublisherMetadataFromHtml(html, art.link);
          if (extracted.blockedReason) {
            blockedHosts.add(host);
            blockedPublishers.push(`${host}:${extracted.blockedReason}`);
            continue;
          }
          if (extracted.imageUrl && !art.image_url) {
            art.image_url = extracted.imageUrl;
            art.image_source = art.source;
          }
          if (extracted.paragraphs.length > 0 || extracted.description) {
            const grounded = await summarizeArticleWithGroq(
              art.title,
              extracted.paragraphs,
              extracted.description,
              {
                enableAi: options.enableAi,
                groqApiKey: options.groqApiKey,
                groqModel: options.groqModel,
                fetchImpl,
              }
            );
            if (options.enableAi && options.groqApiKey) extraRequests++;
            if (grounded.leadParagraphs.length > 0) {
              art.lead_paragraphs = grounded.leadParagraphs;
            }
            if (grounded.summary && grounded.summary.length > (art.summary || '').length) {
              art.summary = grounded.summary;
            }
          }
        }
      } catch {
        // Non-fatal: keep RSS / Unstop metadata
      }
    } else if (
      options.enableAi &&
      options.groqApiKey &&
      art.lead_paragraphs &&
      art.lead_paragraphs.length >= 1 &&
      (art.summary || '').length >= 80 &&
      htmlProbesUsed < maxHtmlProbes
    ) {
      // Optionally refine WP / Unstop extracted copy once with Groq if enabled
      htmlProbesUsed++;
      extraRequests++;
      const grounded = await summarizeArticleWithGroq(art.title, art.lead_paragraphs, art.summary, {
        enableAi: true,
        groqApiKey: options.groqApiKey,
        groqModel: options.groqModel,
        fetchImpl,
      });
      if (grounded.usedAi) {
        art.lead_paragraphs = grounded.leadParagraphs;
        art.summary = grounded.summary;
      }
    }

    if (art.image_url && imageProbesUsed < maxImageProbes) {
      imageProbesUsed++;
      extraRequests++;
      const checked = await validateRemoteImageUrl(art.image_url, fetchImpl, {
        width: art.image_width,
        height: art.image_height,
      });
      if (!checked.valid) {
        art.image_url = null;
        art.image_width = null;
        art.image_height = null;
        art.image_source = null;
      }
    }
  }

  return { items: articles, extraRequests, blockedPublishers };
}
