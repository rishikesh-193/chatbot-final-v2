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
