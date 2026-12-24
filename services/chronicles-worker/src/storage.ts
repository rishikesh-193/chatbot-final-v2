import type { ChroniclesCategory } from './taxonomy';
import type { ClassificationDecision } from './classifier';
import { isWrapperUrl } from './dedup';

export interface StoredArticleRow {
  id: number;
  title: string;
  link: string;
  canonical_url: string;
  fingerprint: string;
  summary: string;
  lead_paragraphs_json?: string | null;
  source: string;
  category: ChroniclesCategory;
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
  status: 'published' | 'review' | 'archived' | 'rejected';
  confidence: number;
  needs_review: number;
  rejection_reason: string | null;
}

export interface ArticleUpsertInput {
  title: string;
  link: string;
  canonical_url: string;
  fingerprint: string;
  summary: string;
  lead_paragraphs?: string[];
  source: string;
  category: ChroniclesCategory;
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
  decision: ClassificationDecision;
  confidence: number;
  needsReview: boolean;
  rejectionReason?: string | null;
}

export interface SourceRunRecord {
  runId: string;
  sourceId: string;
  sourceLabel: string;
  ok: boolean;
  httpStatus: number | null;
  fetchedCount: number;
  acceptedCount: number;
  reviewCount: number;
  rejectedCount: number;
  errorMessage: string | null;
  ranAt: string;
}

export interface WorkerTelemetryState {
  lastRunAt: string | null;
  lastSuccessAt: string | null;
  consecutiveFailures: number;
  lastDurationMs: number;
  lastOutboundRequests: number;
  lastError: string | null;
}

export interface ChroniclesStore {
  upsertArticle(input: ArticleUpsertInput): Promise<'inserted' | 'updated' | 'skipped'>;
  rotateArchive(currentIssueSize: number, maxAgeDays?: number): Promise<number>;
  withholdUnresolvedWrapperRows(): Promise<number>;
  getCurrentNews(limit: number): Promise<StoredArticleRow[]>;
  getArchivedNews(limit: number): Promise<StoredArticleRow[]>;
  countByStatus(): Promise<Record<string, number>>;
  recordSourceRun(run: SourceRunRecord): Promise<void>;
  getRecentSourceRuns(limit: number): Promise<SourceRunRecord[]>;
  getTelemetry(): Promise<WorkerTelemetryState>;
  updateTelemetry(state: Partial<WorkerTelemetryState>): Promise<void>;
}

export interface D1LikePrepared {
  bind(...values: unknown[]): D1LikePrepared;
  first<T = Record<string, unknown>>(): Promise<T | null>;
  all<T = Record<string, unknown>>(): Promise<{ results: T[] }>;
  run(): Promise<{ success: boolean; meta?: { changes?: number } }>;
}

export interface D1LikeDatabase {
  prepare(sql: string): D1LikePrepared;
}

function serializeParagraphsJson(paragraphs?: string[]): string | null {
  if (!Array.isArray(paragraphs) || paragraphs.length === 0) return null;
  return JSON.stringify(paragraphs.filter((p) => typeof p === 'string' && p.trim().length > 0).slice(0, 4));
}

export class D1ChroniclesStore implements ChroniclesStore {
  constructor(private readonly db: D1LikeDatabase) {}

  async upsertArticle(input: ArticleUpsertInput): Promise<'inserted' | 'updated' | 'skipped'> {
    const status = input.decision === 'publish' ? 'published' : input.decision === 'review' ? 'review' : 'rejected';
    const leadParagraphsJson = serializeParagraphsJson(input.lead_paragraphs);

    const existing = await this.db
      .prepare('SELECT id, status, link, summary, image_url, lead_paragraphs_json, rejection_reason FROM articles WHERE canonical_url = ? OR fingerprint = ? LIMIT 1')
      .bind(input.canonical_url, input.fingerprint)
      .first<{
        id: number;
        status: string;
        link: string;
        summary: string;
        image_url: string | null;
        lead_paragraphs_json: string | null;
        rejection_reason: string | null;
      }>();

    if (!existing) {
      await this.db
        .prepare(
          `INSERT INTO articles (
             title, link, canonical_url, fingerprint, summary, lead_paragraphs_json,
             source, category, image_url, image_width, image_height, image_source,
             published_at, event_date, event_end_date, registration_deadline, collected_at,
             event_kind, status, confidence, needs_review, rejection_reason
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
        )
        .bind(
          input.title,
          input.link,
          input.canonical_url,
          input.fingerprint,
          input.summary,
          leadParagraphsJson,
          input.source,
          input.category,
          input.image_url,
          input.image_width ?? null,
          input.image_height ?? null,
          input.image_source ?? null,
          input.published_at,
          input.event_date,
          input.event_end_date,
          input.registration_deadline,
          input.collected_at,
          input.event_kind,
          status,
          input.confidence,
          input.needsReview ? 1 : 0,
          input.rejectionReason ?? null
        )
        .run();
      return 'inserted';
    }

    if (existing.status === 'rejected') {
      return 'skipped';
    }

    const upgradesWrapperLink = isWrapperUrl(existing.link) && !isWrapperUrl(input.link);
    const upgradesImage = !existing.image_url && Boolean(input.image_url);
    const upgradesSummary =
      (input.summary || '').length > (existing.summary || '').length + 15 ||
      (!existing.lead_paragraphs_json && Boolean(leadParagraphsJson));

    // Preserve archived status unless simply upgrading missing metadata/direct link
    if (existing.status === 'archived' && !upgradesWrapperLink && !upgradesImage && !upgradesSummary) {
      return 'skipped';
    }

    // If a Google wrapper previously held the row in review, promote when direct publisher URL arrives
    const nextStatus =
      existing.status === 'archived'
        ? 'archived'
        : existing.rejection_reason === 'unresolved_wrapper_url' && !isWrapperUrl(input.link) && status === 'published'
          ? 'published'
          : existing.status === 'published' && isWrapperUrl(input.link) && !isWrapperUrl(existing.link)
            ? 'published'
            : status === 'review' && existing.status === 'published'
              ? 'published'
              : status;

    const nextLink = isWrapperUrl(input.link) && !isWrapperUrl(existing.link) ? existing.link : input.link;
    let nextCanonicalUrl = input.canonical_url;
    if (upgradesWrapperLink) {
      const collision = await this.db
        .prepare('SELECT id FROM articles WHERE canonical_url = ? AND id != ? LIMIT 1')
        .bind(input.canonical_url, existing.id)
        .first<{ id: number }>();
      if (collision) {
        return 'skipped';
      }
    } else if (isWrapperUrl(input.link) && !isWrapperUrl(existing.link)) {
      nextCanonicalUrl = existing.link;
    }

    await this.db
      .prepare(
        `UPDATE articles
         SET title = ?,
             link = ?,
             canonical_url = CASE WHEN ? != '' THEN ? ELSE canonical_url END,
             summary = CASE WHEN length(?) >= length(summary) THEN ? ELSE summary END,
             lead_paragraphs_json = COALESCE(?, lead_paragraphs_json),
             image_url = COALESCE(?, image_url),
             image_width = COALESCE(?, image_width),
             image_height = COALESCE(?, image_height),
             image_source = COALESCE(?, image_source),
             category = ?,
             event_date = COALESCE(?, event_date),
             event_end_date = COALESCE(?, event_end_date),
             registration_deadline = COALESCE(?, registration_deadline),
             event_kind = ?,
             status = ?,
             confidence = ?,
             needs_review = ?,
             rejection_reason = ?,
             updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
         WHERE id = ?`
      )
      .bind(
        input.title,
        nextLink,
        nextCanonicalUrl,
        nextCanonicalUrl,
        input.summary,
        input.summary,
        leadParagraphsJson,
        input.image_url,
        input.image_width ?? null,
        input.image_height ?? null,
        input.image_source ?? null,
        input.category,
        input.event_date,
        input.event_end_date,
        input.registration_deadline,
        input.event_kind,
        nextStatus,
        input.confidence,
        nextStatus === 'review' ? 1 : 0,
        nextStatus === 'published' || nextStatus === 'archived' ? null : input.rejectionReason ?? existing.rejection_reason,
        existing.id
      )
      .run();
    return 'updated';
  }

  async rotateArchive(currentIssueSize: number, maxAgeDays = 60): Promise<number> {
    const cutoffIso = new Date(Date.now() - maxAgeDays * 24 * 60 * 60 * 1000).toISOString();
    const res = await this.db
      .prepare(
        `UPDATE articles
         SET status = 'archived', updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
         WHERE status = 'published'
           AND (
             published_at < ?
             OR id NOT IN (
               SELECT id FROM articles
               WHERE status = 'published'
               ORDER BY published_at DESC
               LIMIT ?
             )
           )`
      )
      .bind(cutoffIso, currentIssueSize)
      .run();
    return res.meta?.changes ?? 0;
  }

  /**
   * Withhold unresolved Google News / Bing wrapper rows from public feeds so clicking
   * Continue Reading never hits external automated-query anti-bot pages.
   */
  async withholdUnresolvedWrapperRows(): Promise<number> {
    const res = await this.db
      .prepare(
        `UPDATE articles
         SET status = 'review',
             needs_review = 1,
             rejection_reason = 'unresolved_wrapper_url',
             updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
         WHERE status IN ('published', 'archived')
           AND (link LIKE 'https://news.google.com/rss/articles/%' OR link LIKE 'http://news.google.com/rss/articles/%')`
      )
      .run();
    return res.meta?.changes ?? 0;
  }

  async getCurrentNews(limit: number): Promise<StoredArticleRow[]> {
    const res = await this.db
      .prepare(
        `SELECT id, title, link, canonical_url, fingerprint, summary, lead_paragraphs_json,
                source, category, image_url, image_width, image_height, image_source,
                published_at, event_date, event_end_date, registration_deadline, collected_at,
                event_kind, status, confidence, needs_review, rejection_reason
         FROM articles
         WHERE status = 'published'
         ORDER BY published_at DESC
         LIMIT ?`
      )
      .bind(limit)
      .all<StoredArticleRow>();
    return res.results ?? [];
  }

  async getArchivedNews(limit: number): Promise<StoredArticleRow[]> {
    const res = await this.db
      .prepare(
        `SELECT id, title, link, canonical_url, fingerprint, summary, lead_paragraphs_json,
                source, category, image_url, image_width, image_height, image_source,
                published_at, event_date, event_end_date, registration_deadline, collected_at,
                event_kind, status, confidence, needs_review, rejection_reason
         FROM articles
         WHERE status = 'archived'
         ORDER BY published_at DESC
         LIMIT ?`
      )
      .bind(limit)
      .all<StoredArticleRow>();
    return res.results ?? [];
  }

  async countByStatus(): Promise<Record<string, number>> {
    const res = await this.db
      .prepare('SELECT status, COUNT(*) as cnt FROM articles GROUP BY status')
      .all<{ status: string; cnt: number }>();
    const map: Record<string, number> = {};
    for (const row of res.results ?? []) map[row.status] = Number(row.cnt);
    return map;
  }

  async recordSourceRun(run: SourceRunRecord): Promise<void> {
    await this.db
      .prepare(
        `INSERT INTO source_runs (run_id, source_id, source_label, ok, http_status, fetched_count, accepted_count, review_count, rejected_count, error_message, ran_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
      )
      .bind(
        run.runId,
        run.sourceId,
        run.sourceLabel,
        run.ok ? 1 : 0,
        run.httpStatus,
        run.fetchedCount,
        run.acceptedCount,
        run.reviewCount,
        run.rejectedCount,
        run.errorMessage,
        run.ranAt
      )
      .run();
  }

  async getRecentSourceRuns(limit: number): Promise<SourceRunRecord[]> {
    const res = await this.db
      .prepare(
        `SELECT run_id as runId, source_id as sourceId, source_label as sourceLabel, ok, http_status as httpStatus,
                fetched_count as fetchedCount, accepted_count as acceptedCount, review_count as reviewCount,
                rejected_count as rejectedCount, error_message as errorMessage, ran_at as ranAt
         FROM source_runs ORDER BY id DESC LIMIT ?`
      )
      .bind(limit)
      .all<SourceRunRecord>();
    return res.results ?? [];
  }

  async getTelemetry(): Promise<WorkerTelemetryState> {
    const row = await this.db
      .prepare(
        `SELECT last_run_at as lastRunAt, last_success_at as lastSuccessAt,
                consecutive_failures as consecutiveFailures, last_duration_ms as lastDurationMs,
                last_outbound_requests as lastOutboundRequests, last_error as lastError
         FROM worker_telemetry WHERE id = 1`
      )
      .first<WorkerTelemetryState>();
    return row ?? { lastRunAt: null, lastSuccessAt: null, consecutiveFailures: 0, lastDurationMs: 0, lastOutboundRequests: 0, lastError: null };
  }

  async updateTelemetry(state: Partial<WorkerTelemetryState>): Promise<void> {
    const cur = await this.getTelemetry();
    const merged: WorkerTelemetryState = {
      lastRunAt: state.lastRunAt !== undefined ? state.lastRunAt : cur.lastRunAt,
      lastSuccessAt: state.lastSuccessAt !== undefined ? state.lastSuccessAt : cur.lastSuccessAt,
      consecutiveFailures: state.consecutiveFailures !== undefined ? state.consecutiveFailures : cur.consecutiveFailures,
      lastDurationMs: state.lastDurationMs !== undefined ? state.lastDurationMs : cur.lastDurationMs,
      lastOutboundRequests: state.lastOutboundRequests !== undefined ? state.lastOutboundRequests : cur.lastOutboundRequests,
      lastError: state.lastError !== undefined ? state.lastError : cur.lastError,
    };
    await this.db
      .prepare(
        `UPDATE worker_telemetry
         SET last_run_at = ?, last_success_at = ?, consecutive_failures = ?, last_duration_ms = ?, last_outbound_requests = ?, last_error = ?
         WHERE id = 1`
      )
      .bind(merged.lastRunAt, merged.lastSuccessAt, merged.consecutiveFailures, merged.lastDurationMs, merged.lastOutboundRequests, merged.lastError)
      .run();
  }
}

export class InMemoryChroniclesStore implements ChroniclesStore {
  private seq = 1;
  public articles: StoredArticleRow[] = [];
  public sourceRuns: SourceRunRecord[] = [];
  public telemetry: WorkerTelemetryState = {
    lastRunAt: null,
    lastSuccessAt: null,
    consecutiveFailures: 0,
    lastDurationMs: 0,
    lastOutboundRequests: 0,
    lastError: null,
  };

  async upsertArticle(input: ArticleUpsertInput): Promise<'inserted' | 'updated' | 'skipped'> {
    const status = input.decision === 'publish' ? 'published' : input.decision === 'review' ? 'review' : 'rejected';
    const leadParagraphsJson = serializeParagraphsJson(input.lead_paragraphs);
    const existing = this.articles.find(
      (a) => a.canonical_url === input.canonical_url || a.fingerprint === input.fingerprint
    );
    if (!existing) {
      this.articles.push({
        id: this.seq++,
        title: input.title,
        link: input.link,
        canonical_url: input.canonical_url,
        fingerprint: input.fingerprint,
        summary: input.summary,
        lead_paragraphs_json: leadParagraphsJson,
        source: input.source,
        category: input.category,
        image_url: input.image_url,
        image_width: input.image_width ?? null,
        image_height: input.image_height ?? null,
        image_source: input.image_source ?? null,
        published_at: input.published_at,
        event_date: input.event_date,
        event_end_date: input.event_end_date,
        registration_deadline: input.registration_deadline,
        collected_at: input.collected_at,
        event_kind: input.event_kind,
        status,
        confidence: input.confidence,
        needs_review: input.needsReview ? 1 : 0,
        rejection_reason: input.rejectionReason ?? null,
      });
      return 'inserted';
    }
    if (existing.status === 'rejected') return 'skipped';
    if (existing.status === 'archived' && !isWrapperUrl(existing.link) && existing.image_url) return 'skipped';
    existing.title = input.title;
    if (!isWrapperUrl(input.link) || isWrapperUrl(existing.link)) existing.link = input.link;
    if ((input.summary || '').length >= (existing.summary || '').length) existing.summary = input.summary;
    existing.lead_paragraphs_json = leadParagraphsJson ?? existing.lead_paragraphs_json;
    existing.image_url = input.image_url || existing.image_url;
    existing.image_width = input.image_width ?? existing.image_width ?? null;
    existing.image_height = input.image_height ?? existing.image_height ?? null;
    existing.image_source = input.image_source ?? existing.image_source ?? null;
    existing.category = input.category;
    existing.event_date = input.event_date || existing.event_date;
    existing.event_end_date = input.event_end_date || existing.event_end_date;
    existing.registration_deadline = input.registration_deadline || existing.registration_deadline;
    existing.event_kind = input.event_kind;
    existing.confidence = input.confidence;
    return 'updated';
  }

  async rotateArchive(currentIssueSize: number, maxAgeDays = 60): Promise<number> {
    const cutoffMs = Date.now() - maxAgeDays * 24 * 60 * 60 * 1000;
    const published = this.articles
      .filter((a) => a.status === 'published')
      .sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at));
    let archived = 0;
    for (let i = 0; i < published.length; i++) {
      if (i >= currentIssueSize || Date.parse(published[i].published_at) < cutoffMs) {
        published[i].status = 'archived';
        archived++;
      }
    }
    return archived;
  }

  async withholdUnresolvedWrapperRows(): Promise<number> {
    let changed = 0;
    for (const a of this.articles) {
      if ((a.status === 'published' || a.status === 'archived') && isWrapperUrl(a.link)) {
        a.status = 'review';
        a.needs_review = 1;
        a.rejection_reason = 'unresolved_wrapper_url';
        changed++;
      }
    }
    return changed;
  }

  async getCurrentNews(limit: number): Promise<StoredArticleRow[]> {
    return this.articles
      .filter((a) => a.status === 'published')
      .sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at))
      .slice(0, limit);
  }

  async getArchivedNews(limit: number): Promise<StoredArticleRow[]> {
    return this.articles
      .filter((a) => a.status === 'archived')
      .sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at))
      .slice(0, limit);
  }

  async countByStatus(): Promise<Record<string, number>> {
    const counts: Record<string, number> = {};
    for (const a of this.articles) counts[a.status] = (counts[a.status] || 0) + 1;
    return counts;
  }

  async recordSourceRun(run: SourceRunRecord): Promise<void> {
    this.sourceRuns.unshift(run);
  }

  async getRecentSourceRuns(limit: number): Promise<SourceRunRecord[]> {
    return this.sourceRuns.slice(0, limit);
  }

  async getTelemetry(): Promise<WorkerTelemetryState> {
    return { ...this.telemetry };
  }

  async updateTelemetry(state: Partial<WorkerTelemetryState>): Promise<void> {
    this.telemetry = { ...this.telemetry, ...state };
  }
}
