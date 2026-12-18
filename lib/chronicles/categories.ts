/**
 * Centralized taxonomy and validation for MLRIT Chronicles news categories.
 * Kept pure (no Node built-ins) so both Next.js and the Cloudflare Worker can
 * share the exact same category contract.
 */

export const APPROVED_CHRONICLES_CATEGORIES = [
  'Institutional Awards',
  'Student Achievements',
  'Industry Partnerships',
  'Hackathons',
  'Academic Conferences',
  'Sports Achievements',
] as const;

export type ChroniclesCategory = (typeof APPROVED_CHRONICLES_CATEGORIES)[number];

export const CHRONICLES_CATEGORY_SET: ReadonlySet<string> = new Set(APPROVED_CHRONICLES_CATEGORIES);

export const CHRONICLES_CATEGORY_METADATA: Record<
  ChroniclesCategory,
  { slug: string; shortLabel: string; description: string }
> = {
  'Institutional Awards': {
    slug: 'institutional-awards',
    shortLabel: 'Awards',
    description: 'Accreditation honours, rankings (NIRF/NAAC/NBA), institutional awards and recognitions earned by MLRIT.',
  },
  'Student Achievements': {
    slug: 'student-achievements',
    shortLabel: 'Students',
    description: 'National fellowships, scholarships, student research/patent/competition wins (non-hackathon, non-sports) and alumni laurels.',
  },
  'Industry Partnerships': {
    slug: 'industry-partnerships',
    shortLabel: 'Partnerships',
    description: 'Signed MoUs, corporate tie-ups, Centres of Excellence, funded industry labs and strategic academic-industry collaborations.',
  },
  Hackathons: {
    slug: 'hackathons',
    shortLabel: 'Hackathons',
    description: 'Smart India Hackathon, 24-hour coding sprints, national hackathons, ideathons hosted or won by MLRIT teams.',
  },
  'Academic Conferences': {
    slug: 'academic-conferences',
    shortLabel: 'Conferences',
    description: 'International/national conferences, IEEE symposia, technical conclaves, workshops, summits and scholarly lectures at or by MLRIT.',
  },
  'Sports Achievements': {
    slug: 'sports-achievements',
    shortLabel: 'Sports',
    description: 'Inter-university, national and international medals, tournaments and championships won by MLRIT athletes or teams.',
  },
};

export function isApprovedCategory(value: unknown): value is ChroniclesCategory {
  return typeof value === 'string' && CHRONICLES_CATEGORY_SET.has(value.trim());
}

export function normalizeApprovedCategory(value: unknown): ChroniclesCategory | null {
  if (typeof value !== 'string') return null;
  const trimmed = value.trim();
  if (CHRONICLES_CATEGORY_SET.has(trimmed)) {
    return trimmed as ChroniclesCategory;
  }
  const lower = trimmed.toLowerCase();
  for (const cat of APPROVED_CHRONICLES_CATEGORIES) {
    if (cat.toLowerCase() === lower) return cat;
  }
  return null;
}

export function assertApprovedCategory(value: unknown, context = 'Chronicles category'): ChroniclesCategory {
  const normalized = normalizeApprovedCategory(value);
  if (!normalized) {
    throw new Error(
      `Invalid ${context}: "${String(value)}". Allowed categories: ${APPROVED_CHRONICLES_CATEGORIES.join(', ')}`
    );
  }
  return normalized;
}
