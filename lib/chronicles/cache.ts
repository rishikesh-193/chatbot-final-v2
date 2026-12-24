import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import path from 'node:path';

export interface PersistentNewsSnapshot<T> {
  items: T[];
  lastSuccessfulUpdate: string;
  sourceUrl: string;
  totalFetched: number;
  acceptedCount: number;
  rejectedCount: number;
  deduplicatedCount: number;
}

export interface CachedClassificationEntry {
  decision: 'publish' | 'review' | 'reject';
  category: string | null;
  confidence: number;
  reason: string;
  cachedAt: string;
}

const DEFAULT_CACHE_DIR = '.chronicles-cache';
const DEFAULT_MAX_STALE_MS = 24 * 60 * 60 * 1000;

export function resolveChroniclesCachePath(fileName: string, cacheDirOverride?: string): string {
  const defaultBaseDir =
    process.env.VERCEL === '1'
      ? path.join('/tmp', DEFAULT_CACHE_DIR)
      : path.join(process.cwd(), DEFAULT_CACHE_DIR);
  const baseDir =
    (cacheDirOverride || process.env.CHRONICLES_CACHE_DIR || '').trim() ||
    defaultBaseDir;
  return path.join(baseDir, fileName);
}

export function getSnapshotAgeInfo(
  lastSuccessfulUpdate: string | null | undefined,
  maxStaleMsOverride?: number
): { ageMs: number | null; isExpired: boolean } {
  if (!lastSuccessfulUpdate) return { ageMs: null, isExpired: true };
  const ts = Date.parse(lastSuccessfulUpdate);
  if (!Number.isFinite(ts)) return { ageMs: null, isExpired: true };
  const envTtl = Number(process.env.CHRONICLES_CACHE_TTL_MS);
  const maxStaleMs =
    maxStaleMsOverride ??
    (Number.isFinite(envTtl) && envTtl > 0 ? envTtl : DEFAULT_MAX_STALE_MS);
  const ageMs = Math.max(0, Date.now() - ts);
  return { ageMs, isExpired: ageMs > maxStaleMs };
}

export function readPersistentSnapshot<T>(
  fileName: string,
  cacheDirOverride?: string
): PersistentNewsSnapshot<T> | null {
  const filePath = resolveChroniclesCachePath(fileName, cacheDirOverride);
  try {
    if (!existsSync(filePath)) return null;
    const raw = readFileSync(filePath, 'utf-8');
    const parsed = JSON.parse(raw) as unknown;
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null;
    const obj = parsed as Record<string, unknown>;
    if (!Array.isArray(obj.items)) return null;
    if (typeof obj.lastSuccessfulUpdate !== 'string' || !Number.isFinite(Date.parse(obj.lastSuccessfulUpdate))) {
      return null;
    }
    return {
      items: obj.items as T[],
      lastSuccessfulUpdate: obj.lastSuccessfulUpdate,
      sourceUrl: typeof obj.sourceUrl === 'string' ? obj.sourceUrl : '',
      totalFetched: typeof obj.totalFetched === 'number' ? obj.totalFetched : obj.items.length,
      acceptedCount: typeof obj.acceptedCount === 'number' ? obj.acceptedCount : obj.items.length,
      rejectedCount: typeof obj.rejectedCount === 'number' ? obj.rejectedCount : 0,
      deduplicatedCount: typeof obj.deduplicatedCount === 'number' ? obj.deduplicatedCount : 0,
    };
  } catch (err) {
    console.warn('[chronicles-cache] Failed to read persistent cache snapshot (ignoring corrupt/unreadable file):', filePath, err instanceof Error ? err.message : err);
    return null;
  }
}

export function writePersistentSnapshot<T>(
  fileName: string,
  snapshot: PersistentNewsSnapshot<T>,
  cacheDirOverride?: string
): boolean {
  const filePath = resolveChroniclesCachePath(fileName, cacheDirOverride);
  const dir = path.dirname(filePath);
  const tmpPath = `${filePath}.${process.pid}.${Date.now()}.${Math.random().toString(36).slice(2, 7)}.tmp`;
  try {
    mkdirSync(dir, { recursive: true });
    writeFileSync(tmpPath, JSON.stringify(snapshot, null, 2), 'utf-8');
    renameSync(tmpPath, filePath);
    return true;
  } catch (err) {
    console.warn('[chronicles-cache] Failed to write persistent cache snapshot (continuing safely):', filePath, err instanceof Error ? err.message : err);
    return false;
  }
}

export function readClassificationCache(
  cacheDirOverride?: string
): Record<string, CachedClassificationEntry> {
  const filePath = resolveChroniclesCachePath('classification-cache.json', cacheDirOverride);
  try {
    if (!existsSync(filePath)) return {};
    const parsed = JSON.parse(readFileSync(filePath, 'utf-8')) as unknown;
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {};
    return parsed as Record<string, CachedClassificationEntry>;
  } catch {
    return {};
  }
}

export function writeClassificationCache(
  entries: Record<string, CachedClassificationEntry>,
  cacheDirOverride?: string
): boolean {
  const filePath = resolveChroniclesCachePath('classification-cache.json', cacheDirOverride);
  const dir = path.dirname(filePath);
  const tmpPath = `${filePath}.${process.pid}.${Date.now()}.tmp`;
  try {
    // Keep bounded (latest 500 entries) so cache never grows unbounded
    const keys = Object.keys(entries);
    const trimmed: Record<string, CachedClassificationEntry> = {};
    for (const k of keys.slice(-500)) trimmed[k] = entries[k];
    mkdirSync(dir, { recursive: true });
    writeFileSync(tmpPath, JSON.stringify(trimmed, null, 2), 'utf-8');
    renameSync(tmpPath, filePath);
    return true;
  } catch {
    return false;
  }
}
