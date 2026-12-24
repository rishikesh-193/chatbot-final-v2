import { revalidatePath } from 'next/cache';
import type { CollectionConfig } from 'payload';

import { APPROVED_CHRONICLES_CATEGORIES, isApprovedCategory } from '@/lib/chronicles/categories';
import { hasUnsafeUrlOrMarkup, sanitizeUntrustedText } from '@/lib/chronicles/classifier';
import { canonicalizeUrl, computeArticleFingerprint } from '@/lib/chronicles/dedup';

import { canEditChronicles, hiddenUnlessChronicles, readChroniclesPublicOrEditor } from '../access';
import { mediaField } from '../fields';

const slugify = (text: string): string =>
  text
    .toLowerCase()
    .replace(/&/g, ' and ')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 80);

export const ChroniclesNews: CollectionConfig = {
  slug: 'chronicles-news',
  labels: { singular: 'Chronicles Article', plural: 'Chronicles News' },
  admin: {
    group: 'Chronicles',
    hidden: hiddenUnlessChronicles,
    useAsTitle: 'title',
    defaultColumns: ['title', 'category', 'status', 'origin', 'featuredOnCover', 'publishedAt'],
    listSearchableFields: ['title', 'sourceName', 'canonicalUrl', 'fingerprint'],
    pagination: { defaultLimit: 50 },
  },
  defaultSort: '-publishedAt',
  access: {
    read: readChroniclesPublicOrEditor,
    create: canEditChronicles,
    update: canEditChronicles,
    delete: canEditChronicles,
  },
  hooks: {
    beforeValidate: [
      ({ data }) => {
        if (!data) return data;
        if (typeof data.category === 'string' && !isApprovedCategory(data.category)) {
          throw new Error(
            `Chronicles category must be one of: ${APPROVED_CHRONICLES_CATEGORIES.join(', ')}`
          );
        }
        if (
          hasUnsafeUrlOrMarkup({
            title: typeof data.title === 'string' ? data.title : '',
            summary: typeof data.summary === 'string' ? data.summary : '',
            link: typeof data.sourceUrl === 'string' ? data.sourceUrl : '',
          })
        ) {
          throw new Error('Chronicles article contains an unsafe URL scheme or disallowed HTML/script markup.');
        }
        if (typeof data.title === 'string') {
          data.title = sanitizeUntrustedText(data.title, 280);
        }
        if (typeof data.summary === 'string') {
          data.summary = sanitizeUntrustedText(data.summary, 1200);
        }
        if (data.sourceUrl && !data.canonicalUrl) {
          data.canonicalUrl = canonicalizeUrl(String(data.sourceUrl));
        }
        if (data.title && (data.sourceUrl || data.canonicalUrl)) {
          data.fingerprint = computeArticleFingerprint({
            title: String(data.title),
            link: String(data.sourceUrl || data.canonicalUrl),
            canonical_url: data.canonicalUrl ? String(data.canonicalUrl) : undefined,
            published_at: data.publishedAt ? String(data.publishedAt) : undefined,
          });
        }
        if (!data.slug && data.title) {
          const suffix = String(data.fingerprint || Date.now()).slice(0, 8);
          data.slug = `${slugify(String(data.title))}-${suffix}`;
        }
        return data;
      },
    ],
    beforeChange: [
      ({ data, req, operation }) => {
        if (!data) return data;
        // Uncertain automated items cannot bypass review to auto-publish
        if (operation === 'create' && data.origin === 'automated_worker' && data.isUncertain && data.status === 'published') {
          data.status = 'pending_review';
        }
        if (
          req?.user &&
          (data.status === 'approved' || data.status === 'published' || data.status === 'rejected')
        ) {
          const userId = (req.user as { id?: number | string }).id;
          if (userId) data.reviewedBy = userId;
          data.reviewedAt = new Date().toISOString();
        }
        return data;
      },
    ],
    afterChange: [
      () => {
        try {
          revalidatePath('/chronicles');
        } catch {
          // CLI/migration context has no Next request store.
        }
      },
    ],
  },
  fields: [
    { name: 'title', type: 'text', label: 'Headline', required: true },
    { name: 'slug', type: 'text', label: 'Slug', unique: true, index: true },
    { name: 'summary', type: 'textarea', label: 'Summary / Dek' },
    {
      type: 'row',
      fields: [
        {
          name: 'category',
          type: 'select',
          label: 'Approved Category',
          required: true,
          index: true,
          options: APPROVED_CHRONICLES_CATEGORIES.map((c) => ({ label: c, value: c })),
        },
        {
          name: 'status',
          type: 'select',
          label: 'Editorial Status',
          required: true,
          defaultValue: 'pending_review',
          index: true,
          options: [
            { label: 'Pending Review', value: 'pending_review' },
            { label: 'Approved', value: 'approved' },
            { label: 'Published', value: 'published' },
            { label: 'Archived', value: 'archived' },
            { label: 'Rejected (Suppress)', value: 'rejected' },
          ],
        },
        {
          name: 'origin',
          type: 'select',
          label: 'Submission Origin',
          required: true,
          defaultValue: 'official_submission',
          options: [
            { label: 'Official Institutional Submission', value: 'official_submission' },
            { label: 'Editorial Curated', value: 'editorial_curated' },
            { label: 'Automated Worker Import', value: 'automated_worker' },
          ],
        },
      ],
    },
    {
      type: 'row',
      fields: [
        { name: 'sourceName', type: 'text', label: 'Source / Publisher', required: true, defaultValue: 'MLRIT Official Desk' },
        { name: 'sourceUrl', type: 'text', label: 'Article URL', required: true },
      ],
    },
    {
      type: 'row',
      fields: [
        { name: 'canonicalUrl', type: 'text', label: 'Canonical URL', index: true },
        { name: 'fingerprint', type: 'text', label: 'Dedup Fingerprint', index: true },
      ],
    },
    mediaField('imageUrl', 'Article Image', 'image'),
    {
      type: 'row',
      fields: [
        { name: 'publishedAt', type: 'date', label: 'Published At', required: true, index: true },
        { name: 'featuredOnCover', type: 'checkbox', label: 'Feature as Cover Story', defaultValue: false },
        { name: 'featuredRank', type: 'number', label: 'Featured Rank (optional)' },
      ],
    },
    {
      type: 'row',
      fields: [
        { name: 'classificationConfidence', type: 'number', label: 'Classifier Confidence (0-1)' },
        { name: 'isUncertain', type: 'checkbox', label: 'Needs Human Verification', defaultValue: false },
        { name: 'viewsCount', type: 'number', label: 'Verified Read Count (optional)' },
      ],
    },
    { name: 'classificationReason', type: 'text', label: 'Classifier / Editorial Reason' },
    { name: 'moderationNotes', type: 'textarea', label: 'Moderation Notes (Internal Only)' },
    {
      type: 'row',
      fields: [
        { name: 'reviewedBy', type: 'relationship', relationTo: 'users', label: 'Reviewed By' },
        { name: 'reviewedAt', type: 'date', label: 'Reviewed At' },
      ],
    },
  ],
};
