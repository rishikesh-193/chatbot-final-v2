import config from '@payload-config';
import { getPayload } from 'payload';

import { normalizeApprovedCategory } from './categories';
import { canonicalizeUrl, computeArticleFingerprint, normalizeTitleForDedup } from './dedup';
import type { EditorialHighlightRecord } from '../frontPage';

export interface EditorialSyncState {
  current: EditorialHighlightRecord[];
  archived: EditorialHighlightRecord[];
  suppressedKeys: Set<string>;
  suppressedNormalizedTitles: Set<string>;
}

const EMPTY_STATE: EditorialSyncState = {
  current: [],
  archived: [],
  suppressedKeys: new Set<string>(),
  suppressedNormalizedTitles: new Set<string>(),
};

/**
 * Reads published, archived, and rejected editorial news items from Payload CMS
 * (`chronicles-news`). Fails soft when PostgreSQL is unavailable.
 * Strictly excludes `pending_review` and `approved` (approved-but-unpublished)
 * records from public output.
 */
export async function getEditorialChroniclesData(): Promise<EditorialSyncState> {
  if (!process.env.DATABASE_URI || !process.env.PAYLOAD_SECRET) {
    return EMPTY_STATE;
  }

  try {
    const payload = await getPayload({ config });
    const res = await payload.find({
      collection: 'chronicles-news' as never,
      limit: 120,
      sort: '-publishedAt',
      depth: 1,
      overrideAccess: true,
    });

    const docs = (res?.docs ?? []) as unknown as Array<Record<string, unknown>>;
    const current: EditorialHighlightRecord[] = [];
    const archived: EditorialHighlightRecord[] = [];
    const suppressedKeys = new Set<string>();
    const suppressedNormalizedTitles = new Set<string>();

    for (const doc of docs) {
      const status = typeof doc.status === 'string' ? doc.status : 'pending_review';
      const title = typeof doc.title === 'string' ? doc.title.trim() : '';
      const sourceUrl = typeof doc.sourceUrl === 'string' ? doc.sourceUrl.trim() : '';
      const canonical =
        typeof doc.canonicalUrl === 'string' && doc.canonicalUrl.trim()
          ? doc.canonicalUrl.trim()
          : sourceUrl
            ? canonicalizeUrl(sourceUrl)
            : '';
      const fingerprint = typeof doc.fingerprint === 'string' ? doc.fingerprint.trim() : '';

      if (status === 'rejected') {
        if (sourceUrl) suppressedKeys.add(sourceUrl);
        if (canonical) suppressedKeys.add(canonical);
        if (fingerprint) suppressedKeys.add(fingerprint);
        if (title) suppressedNormalizedTitles.add(normalizeTitleForDedup(title));
        continue;
      }

      // Strictly block unpublished statuses (`pending_review`, `approved`, unknown)
      if (status !== 'published' && status !== 'archived') {
        continue;
      }

      const category = normalizeApprovedCategory(doc.category);
      if (!category) continue;

      const summary = typeof doc.summary === 'string' ? doc.summary.trim() : '';
      const publishedAt =
        typeof doc.publishedAt === 'string' && doc.publishedAt
          ? doc.publishedAt
          : typeof doc.createdAt === 'string'
            ? doc.createdAt
            : new Date().toISOString();

      let imageUrl: string | null =
        typeof doc.imageUrl === 'string' && doc.imageUrl.trim() ? doc.imageUrl.trim() : null;
      if (!imageUrl && doc.image && typeof doc.image === 'object') {
        const mediaObj = doc.image as Record<string, unknown>;
        if (typeof mediaObj.url === 'string' && mediaObj.url.trim()) {
          imageUrl = mediaObj.url.trim();
        }
      }

      if (!title || !sourceUrl) continue;

      const record: EditorialHighlightRecord = {
        id: typeof doc.id === 'number' ? doc.id : Number(doc.id) || Math.abs(title.length * 997),
        title,
        link: sourceUrl,
        canonical_url: canonical || sourceUrl,
        fingerprint:
          fingerprint ||
          computeArticleFingerprint({
            title,
            link: sourceUrl,
            canonical_url: canonical,
            published_at: publishedAt,
          }),
        summary,
        source:
          typeof doc.sourceName === 'string' && doc.sourceName.trim()
            ? doc.sourceName.trim()
            : 'MLRIT Editorial Desk',
        category,
        image_url: imageUrl,
        published_at: publishedAt,
        origin: 'cms',
        featuredOnCover: Boolean(doc.featuredOnCover),
        featuredRank: typeof doc.featuredRank === 'number' ? doc.featuredRank : null,
        viewsCount: typeof doc.viewsCount === 'number' ? doc.viewsCount : null,
        editorialStatus: status,
      };

      if (status === 'archived') {
        archived.push(record);
      } else {
        current.push(record);
      }
    }

    return { current, archived, suppressedKeys, suppressedNormalizedTitles };
  } catch (err) {
    console.warn(
      '[chronicles-cms] Could not load CMS Chronicles records (failing soft):',
      err instanceof Error ? err.message : 'unknown'
    );
    return EMPTY_STATE;
  }
}
