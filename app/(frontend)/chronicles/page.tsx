import type { Metadata } from 'next';
import { NEWSLETTERS } from '@/lib/chronicles';
import {
  getLiveNewsWithStatus,
  getArchivedNewsWithStatus,
  formatNewsDate,
  formatNewsTimestampIST,
  type NewsFeedStatus,
} from '@/lib/newsApi';
import {
  buildLeadStory,
  buildRecentStories,
  buildTierStories,
  buildArchiveStories,
  buildTickerHeadlines,
  buildInBrief,
  buildHighlightsRail,
  buildPhotoEssay,
  mergeEditorialAndWorkerFeeds,
  partitionByFreshness,
  LIVE_FEED_SIZE,
} from '@/lib/frontPage';
import { getEditorialChroniclesData } from '@/lib/chronicles/cms';
import ChroniclesQuickNav from '@/components/ChroniclesQuickNav';
import ChroniclesTicker from '@/components/ChroniclesTicker';
import ChroniclesIssueGrid from '@/components/ChroniclesIssueGrid';
import ArticleImage from '@/components/ArticleImage';
import { getSection } from '@/lib/content/client';
import { asText } from '@/lib/content/sections';

export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: 'MLRIT Chronicles — The campus broadsheet',
  description: '"All the campus that\'s fit to print" — a broadsheet of institutional awards, student achievements, partnerships, hackathons, conferences and sports at MLR Institute of Technology.',
};

/* Broadsheet: warm paper + black ink (DESIGN.md "Institutional Record"). Type
   is the site's own trio: Playfair Display for headlines and body paragraphs
   (font-display), JetBrains Mono for tracked-uppercase meta/date/label/digit
   (font-mono), Manrope for nav (font-sans). Kiln Orange is the single accent. */

function editionDate(): string {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    weekday: 'long',
    day: '2-digit',
    month: 'long',
    year: 'numeric',
  }).formatToParts(new Date());
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? '';
  return `${get('weekday')}, ${get('day')} ${get('month')} ${get('year')}`.toUpperCase();
}

function describeLiveWireStatus(status: NewsFeedStatus, updatedIso: string | null): {
  badge: string;
  notice: string | null;
} {
  switch (status) {
    case 'live':
      return {
        badge: updatedIso ? `Live · Updated ${formatNewsTimestampIST(updatedIso)}` : 'Auto-updated',
        notice: null,
      };
    case 'stale':
      return {
        badge: updatedIso ? `Cached · Updated ${formatNewsTimestampIST(updatedIso)}` : 'Cached edition',
        notice: 'Showing verified cached stories while the live feed refreshes.',
      };
    case 'expired_stale':
      return {
        badge: updatedIso ? `Outdated Cache · ${formatNewsTimestampIST(updatedIso)}` : 'Outdated Cache',
        notice: 'Live feed is currently unreachable; displaying older cached stories.',
      };
    case 'empty':
      return {
        badge: 'Current · 0 recent items',
        notice: 'No verified institutional items fall within the recent window.',
      };
    case 'misconfigured':
    case 'unavailable':
    case 'invalid_payload':
    default:
      return {
        badge: 'Historical & Curated Record',
        notice: null,
      };
  }
}

export default async function ChroniclesPage() {
  const [row, liveResult, archiveResult, editorialState] = await Promise.all([
    getSection('chronicles', 'overview').catch(() => null),
    getLiveNewsWithStatus(LIVE_FEED_SIZE),
    getArchivedNewsWithStatus(),
    getEditorialChroniclesData(),
  ]);

  const c = (row?.content ?? {}) as Record<string, unknown>;
  const copy = (key: string, fallback: string) => asText(c[key], fallback);

  const { current: mergedLiveFeed } = mergeEditorialAndWorkerFeeds(
    liveResult.items,
    editorialState.current,
    editorialState.suppressedKeys,
    editorialState.suppressedNormalizedTitles
  );

  const { current: mergedArchiveFeed } = mergeEditorialAndWorkerFeeds(
    archiveResult.items,
    editorialState.archived.map((item) => ({ ...item, editorialStatus: 'published' as const })),
    editorialState.suppressedKeys,
    editorialState.suppressedNormalizedTitles
  );

  const hasLiveOrCmsFeed =
    liveResult.status === 'live' ||
    liveResult.status === 'stale' ||
    liveResult.status === 'expired_stale' ||
    liveResult.status === 'empty' ||
    editorialState.current.length > 0;

  const { liveWire, currentIssue, historicalArchive, policy } = partitionByFreshness(
    mergedLiveFeed,
    mergedArchiveFeed
  );

  const { story: LEAD, body: LEAD_BODY } = buildLeadStory(currentIssue, !hasLiveOrCmsFeed);
  const RECENT_STORIES = buildRecentStories(currentIssue, !hasLiveOrCmsFeed);
  const TIER_STORIES = buildTierStories(currentIssue);

  const currentIssueLinks = new Set<string>(
    [
      LEAD?.href,
      ...RECENT_STORIES.map((s) => s.href),
      ...TIER_STORIES.map((s) => s.href),
    ].filter((v): v is string => Boolean(v))
  );

  const ARCHIVE_STORIES = buildArchiveStories(historicalArchive, currentIssueLinks, hasLiveOrCmsFeed);

  // Adaptive compactness: keep sidebar length aligned to front-page depth so small issues stay balanced
  const compactFrontPage = currentIssue.length <= 6;
  const liveWireTicker = liveWire.slice(0, compactFrontPage ? 4 : 6);
  const IN_BRIEF_ITEMS = buildInBrief(currentIssue, hasLiveOrCmsFeed).slice(0, compactFrontPage ? 4 : 6);
  const HIGHLIGHTS_RAIL = buildHighlightsRail(currentIssue, historicalArchive);
  const highlightList = HIGHLIGHTS_RAIL.stories.slice(0, compactFrontPage ? 4 : 5);
  const PHOTO_ESSAY_ITEMS = buildPhotoEssay(currentIssue, historicalArchive, currentIssueLinks);
  const TICKER_HEADLINES = buildTickerHeadlines(liveWire, hasLiveOrCmsFeed);
  const EDITION_DATE = editionDate();

  // Balance lower left broadsheet column against the right rail using 2 dated historical milestones
  // explicitly badged as Archived (>60d) whenever the front page has <= 6 current items.
  const archiveSpotlights =
    (!LEAD || LEAD_BODY.length <= 2 || compactFrontPage)
      ? ARCHIVE_STORIES.filter((s) => Boolean(s.img)).slice(0, 2)
      : [];

  const wireStatusInfo = describeLiveWireStatus(
    mergedLiveFeed.length > 0 && liveResult.status === 'unavailable' && editorialState.current.length > 0
      ? 'live'
      : liveResult.status,
    liveResult.lastSuccessfulUpdate
  );

  const tickerItems = TICKER_HEADLINES.map((h) => `[${h.category}] ${h.title}`);

  const recentGridClass =
    RECENT_STORIES.length === 1
      ? 'grid grid-cols-1 gap-5 pb-5 md:pb-8'
      : RECENT_STORIES.length === 2
        ? 'grid grid-cols-1 md:grid-cols-2 gap-6 md:gap-0 pb-5 md:pb-8'
        : 'grid grid-cols-1 md:grid-cols-3 gap-5 md:gap-0 pb-5 md:pb-8';

  return (
    <div className="bg-white text-black overflow-x-clip">
      {/* UTILITY BAR */}
      <div className="border-b border-black/20">
        <div className="max-w-[1200px] mx-auto px-4 flex flex-wrap items-center justify-between gap-2 py-2 font-mono uppercase text-[0.65rem] tracking-[0.15em] text-black/70">
          <span className="inline-flex items-center gap-2">
            <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse-soft" aria-hidden />
            {EDITION_DATE}
          </span>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span>{copy('mlritHyderabad', 'MLRIT · HYDERABAD')}</span>
            <span className="hidden md:inline">·</span>
            <span className="hidden md:inline">{wireStatusInfo.badge}</span>
            <span className="hidden md:inline">·</span>
            <span className="hidden md:inline">{copy('volVNo23', 'VOL. V · NO. 23')}</span>
          </div>
        </div>
      </div>

      {/* MASTHEAD */}
      <header id="top" className="border-b-2 border-black scroll-mt-32">
        <div className="max-w-[1200px] mx-auto px-4 text-center py-6 md:py-9">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/legacy/mlrit-logo-450.png"
            alt="MLR Institute of Technology"
            width={450}
            height={112}
            className="h-9 md:h-11 w-auto mx-auto mb-4"
          />
          <p className="font-mono uppercase text-[0.65rem] tracking-[0.15em] text-black/60 mb-2.5">
            {copy('theCampusBroadsheetOf', 'The campus broadsheet of MLR Institute of Technology')}
          </p>
          <h1 className="font-display font-black uppercase tracking-tight leading-[0.9] text-[clamp(2rem,8.5vw,5.5rem)] break-words">
            {copy('mlritChronicles', 'MLRIT Chronicles')}
          </h1>
          <p className="font-mono uppercase text-[0.65rem] tracking-[0.15em] text-black/60 mt-3">
            Awards · Students · Partnerships · Hackathons · Conferences · Sport
          </p>
        </div>
      </header>

      <ChroniclesTicker items={tickerItems} />

      <ChroniclesQuickNav hasRecent={RECENT_STORIES.length > 0} hasIssue={TIER_STORIES.length > 0} />

      <main className="max-w-[1200px] mx-auto px-4">
        {/* LEAD + RAIL */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 md:gap-8 lg:gap-0 pt-5 md:pt-8 pb-5 md:pb-8 border-b-2 border-black items-stretch">
          <article className="lg:col-span-2 lg:pr-8 lg:border-r lg:border-black/15 flex flex-col">
            {LEAD ? (
              <div>
                <div className={LEAD.img ? 'grid grid-cols-1 md:grid-cols-12 gap-5 md:gap-7 items-start' : 'block'}>
                  <div className={`flex flex-col justify-center ${LEAD.img ? 'md:col-span-6 order-2 md:order-1' : ''}`}>
                    <span className="font-mono font-bold uppercase tracking-[0.15em] text-xs text-primary mb-2.5">
                      {LEAD.section}
                    </span>
                    <h2 className="font-display font-bold tracking-tight leading-[1.03] text-[clamp(1.75rem,3.2vw,2.75rem)] mb-3.5">
                      {LEAD.title}
                    </h2>
                    {LEAD.dek && (
                      <p className="font-display text-[1.0625rem] leading-relaxed text-black/80 mb-3.5">{LEAD.dek}</p>
                    )}
                    <div className="font-mono uppercase tracking-[0.12em] text-[0.64rem] text-black/70 mb-3.5">
                      {LEAD.meta}
                    </div>
                    <div>
                      <a
                        href={LEAD.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-block font-mono font-bold uppercase tracking-[0.14em] text-[0.7rem] text-primary border-b-2 border-primary pb-0.5 hover:bg-primary hover:text-white hover:border-transparent hover:px-2 transition-all"
                      >
                        {LEAD.sourceName ? `Continue reading on ${LEAD.sourceName} →` : copy('continueReading', 'Continue reading →')}
                      </a>
                    </div>
                  </div>

                  {LEAD.img && (
                    <div className="md:col-span-6 order-1 md:order-2">
                      <a href={LEAD.href} target="_blank" rel="noopener noreferrer" className="block overflow-hidden group">
                        <ArticleImage
                          src={LEAD.img}
                          alt={LEAD.title}
                          className="w-full aspect-[4/3] object-cover group-hover:scale-[1.02] transition-transform duration-500"
                        />
                      </a>
                      {LEAD.imageSource && (
                        <p className="font-mono uppercase tracking-[0.12em] text-[0.58rem] text-black/55 mt-1.5">
                          Photograph: {LEAD.imageSource}
                        </p>
                      )}
                    </div>
                  )}
                </div>

                {LEAD_BODY.length > 0 && (
                  <div className="mt-5 pt-5 border-t border-black/20 md:columns-2 md:gap-8 space-y-3 font-display text-[1rem] leading-[1.72] text-black/85">
                    {LEAD_BODY.map((p, i) => (
                      <p key={i} className="break-inside-avoid">{p}</p>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="py-4">
                <span className="font-mono font-bold uppercase tracking-[0.15em] text-xs text-primary block mb-2">
                  Current Edition · Last {policy.currentIssueMaxAgeDays} Days
                </span>
                <h2 className="font-display font-bold tracking-tight leading-[1.1] text-2xl md:text-3xl mb-3">
                  No qualifying news published within the last {policy.currentIssueMaxAgeDays} days
                </h2>
                <p className="font-display text-base leading-relaxed text-black/75">
                  To preserve strict editorial freshness, earlier verified achievements have been moved to{' '}
                  <a href="#archive" className="text-primary underline underline-offset-2">
                    From The Archives
                  </a>{' '}
                  below.
                </p>
              </div>
            )}

            {archiveSpotlights.length > 0 && (
              <div className="mt-6 pt-5 border-t-2 border-black">
                <div className="flex justify-between items-baseline mb-3.5">
                  <span className="font-mono font-bold uppercase tracking-[0.15em] text-[0.68rem] text-black">
                    From The Historical Record · Selected Milestones
                  </span>
                  <span className="font-mono uppercase tracking-[0.12em] text-[0.58rem] text-black/55">
                    Archived (&gt;{policy.currentIssueMaxAgeDays}d)
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5 sm:gap-0">
                  {archiveSpotlights.map((spot, idx) => (
                    <div
                      key={`${spot.href}-${idx}`}
                      className={`sm:px-4 first:sm:pl-0 last:sm:pr-0 ${
                        idx === 0 && archiveSpotlights.length > 1 ? 'sm:border-r sm:border-black/15' : ''
                      }`}
                    >
                      <a href={spot.href} target="_blank" rel="noopener noreferrer" className="flex gap-3.5 items-start group">
                        {spot.img && (
                          <ArticleImage
                            src={spot.img}
                            alt={spot.title}
                            wrapperClassName="w-24 shrink-0 overflow-hidden"
                            className="w-24 h-20 object-cover group-hover:scale-[1.03] transition-transform duration-300"
                          />
                        )}
                        <div className="min-w-0">
                          <span className="font-mono font-bold uppercase tracking-[0.12em] text-[0.58rem] text-primary block mb-1">
                            {spot.section} · {spot.publishedAt ? formatNewsDate(spot.publishedAt) : 'Archived'}
                          </span>
                          <h3 className="font-display font-bold text-sm leading-snug mb-1 group-hover:underline underline-offset-2">
                            {spot.title}
                          </h3>
                          {(spot.briefDek || spot.dek) && (
                            <p className="font-display text-xs leading-relaxed text-black/70">
                              {spot.briefDek || spot.dek}
                            </p>
                          )}
                        </div>
                      </a>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </article>

          {/* RIGHT RAIL — In Brief, Live Wire, Editorial Highlights / Most Read */}
          <aside className="lg:pl-8 flex flex-col gap-5 md:gap-6 min-w-0">
            <section id="brief" className="scroll-mt-32">
              <RailHead label={copy('inBrief', 'In Brief')} meta={`Last ${policy.currentIssueMaxAgeDays}d`} />
              {IN_BRIEF_ITEMS.length === 0 ? (
                <p className="font-display text-sm leading-snug text-black/70">
                  No recent dispatches within the {policy.currentIssueMaxAgeDays}-day current edition window.
                </p>
              ) : (
                <ul className="list-none p-0 m-0">
                  {IN_BRIEF_ITEMS.map((b, i) => (
                    <li
                      key={`${b.href}-${i}`}
                      className={`py-2.5 grid grid-cols-[50px_1fr] gap-3 items-baseline ${
                        i < IN_BRIEF_ITEMS.length - 1 ? 'border-b border-black/15' : ''
                      }`}
                    >
                      <span className="font-mono uppercase tracking-[0.12em] text-[0.6rem] text-black/70">{b.date}</span>
                      <a href={b.href} target="_blank" rel="noopener noreferrer" className="group block min-w-0">
                        <span className="font-mono uppercase tracking-[0.12em] text-[0.58rem] text-primary block mb-0.5">
                          {b.category}
                        </span>
                        <span className="font-display text-sm leading-snug group-hover:underline underline-offset-2 block">
                          <strong className="font-bold">{b.lead}</strong>
                          {b.body ? ` — ${b.body}` : ''}
                        </span>
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-label="Live Wire">
              <RailHead label={copy('liveWire', 'Live Wire')} meta={wireStatusInfo.badge} />
              {wireStatusInfo.notice && (
                <p className="font-mono uppercase tracking-[0.1em] text-[0.6rem] text-black/60 mb-2">
                  {wireStatusInfo.notice}
                </p>
              )}
              {liveWireTicker.length === 0 ? (
                <p className="font-display text-sm leading-snug text-black/70">
                  {hasLiveOrCmsFeed
                    ? `No verified articles published within the last ${policy.liveWireMaxAgeDays} days. See From The Archives for earlier milestones.`
                    : 'Live wire is temporarily offline; verified historical records remain accessible below.'}
                </p>
              ) : (
                <div className="flex flex-col">
                  {liveWireTicker.map((n) => (
                    <a
                      key={`${n.id}-${n.link}`}
                      href={n.link}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="py-2 border-b border-black/15 last:border-b-0 group"
                    >
                      <span className="font-mono uppercase tracking-[0.12em] text-[0.58rem] text-black/60 block mb-0.5">
                        {n.category} · {n.event_kind === 'upcoming_announcement' ? 'Upcoming' : 'Published'} {formatNewsDate(n.published_at)}
                        {n.event_date ? ` · Event ${formatNewsDate(n.event_date)}` : ''}
                      </span>
                      <p className="font-display font-bold text-sm leading-snug group-hover:underline underline-offset-2">
                        {n.title}
                      </p>
                    </a>
                  ))}
                </div>
              )}
            </section>

            {/* Editorial Highlights / Most Read — boxed, explicitly date-labelled */}
            <section className="border-2 border-black p-4">
              <div className="flex items-center gap-3 mb-1">
                <h3 className="font-display font-bold text-lg uppercase tracking-tight">
                  {HIGHLIGHTS_RAIL.hasVerifiedMetrics
                    ? copy('mostRead', 'Most Read')
                    : HIGHLIGHTS_RAIL.heading}
                </h3>
                <div className="flex-1 border-t border-black/30" />
              </div>
              <p className="font-mono uppercase tracking-[0.12em] text-[0.58rem] text-black/55 mb-3">
                {HIGHLIGHTS_RAIL.sublabel}
              </p>
              <ol className="space-y-3 list-none p-0 m-0">
                {highlightList.map((s, i) => (
                  <li key={`${s.href}-${i}`}>
                    <a href={s.href} target="_blank" rel="noopener noreferrer" className="flex items-start gap-3 group">
                      <span className="font-mono font-black text-2xl leading-none text-primary/80 group-hover:text-primary transition-colors shrink-0">
                        {i + 1}
                      </span>
                      <div className="min-w-0">
                        <span className="font-mono uppercase tracking-[0.12em] text-[0.58rem] text-black/60 block mb-0.5">
                          {s.section}{s.publishedAt ? ` · ${formatNewsDate(s.publishedAt)}` : ''}
                        </span>
                        <p className="font-display font-bold text-sm leading-snug group-hover:underline underline-offset-2">
                          {s.title}
                        </p>
                      </div>
                    </a>
                  </li>
                ))}
              </ol>
            </section>
          </aside>
        </div>

        {/* RECENT STORIES — Adaptive 1 / 2 / 3 column broadsheet layout */}
        {RECENT_STORIES.length > 0 && (
          <section id="recent" className="border-b-2 border-black scroll-mt-32">
            <SectionHead title="Recent Stories" trail={`LAST ${policy.currentIssueMaxAgeDays} DAYS`} />
            <div className={recentGridClass}>
              {RECENT_STORIES.map((s, i) => {
                if (RECENT_STORIES.length === 1) {
                  return (
                    <div key={`${s.href}-${i}`} className="min-w-0">
                      <a
                        href={s.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center group"
                      >
                        {s.img && (
                          <div className="md:col-span-5">
                            <ArticleImage
                              src={s.img}
                              alt={s.title}
                              wrapperClassName="overflow-hidden"
                              className="w-full aspect-[16/10] object-cover group-hover:scale-[1.02] transition-transform duration-500"
                            />
                          </div>
                        )}
                        <div className={s.img ? 'md:col-span-7 min-w-0' : 'md:col-span-12 min-w-0'}>
                          <span className="font-mono font-bold uppercase tracking-[0.15em] text-xs text-primary block mb-2">
                            {s.section}
                          </span>
                          <h3 className="font-display font-bold text-2xl leading-[1.15] mb-2 group-hover:underline underline-offset-2">
                            {s.title}
                          </h3>
                          {s.dek && (
                            <p className="font-display text-sm leading-relaxed text-black/75 mb-3">{s.dek}</p>
                          )}
                          <div className="font-mono uppercase tracking-[0.15em] text-[0.65rem] text-black/70">{s.meta}</div>
                        </div>
                      </a>
                    </div>
                  );
                }

                const borderCls =
                  RECENT_STORIES.length === 2
                    ? i === 0
                      ? 'md:pr-6 md:border-r md:border-black/15'
                      : 'md:pl-6'
                    : `md:px-4 first:md:pl-0 last:md:pr-0 ${i < RECENT_STORIES.length - 1 ? 'md:border-r md:border-black/15' : ''}`;

                return (
                  <div key={`${s.href}-${i}`} className={`min-w-0 pb-5 md:pb-0 ${borderCls}`}>
                    <a href={s.href} target="_blank" rel="noopener noreferrer" className="flex flex-col h-full group min-w-0">
                      {s.img && (
                        <ArticleImage
                          src={s.img}
                          alt={s.title}
                          wrapperClassName="overflow-hidden mb-3"
                          className="w-full aspect-[16/10] object-cover group-hover:scale-[1.02] transition-transform duration-500"
                        />
                      )}
                      <span className="font-mono font-bold uppercase tracking-[0.15em] text-xs text-primary mb-2">{s.section}</span>
                      <h3 className="font-display font-bold text-xl leading-[1.15] mb-2 group-hover:underline underline-offset-2">
                        {s.title}
                      </h3>
                      {s.dek && (
                        <p className="font-display text-sm leading-relaxed text-black/75 mb-3">{s.dek}</p>
                      )}
                      <div className="font-mono uppercase tracking-[0.12em] text-[0.62rem] text-black/70 mt-auto">{s.meta}</div>
                    </a>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {/* MORE FROM THIS ISSUE — Hidden automatically when <= 4 current articles exist */}
        <ChroniclesIssueGrid
          id="issue"
          title="More From This Issue"
          trail={`CURRENT (${policy.currentIssueMaxAgeDays}D WINDOW)`}
          stories={TIER_STORIES}
          hideWhenEmpty={true}
        />

        {/* PHOTO ESSAY */}
        <section id="photo-essay" className="border-b-2 border-black scroll-mt-32">
          <SectionHead title="Photo Essay" trail={copy('twelveMonthsOneCampus', 'Twelve months, one campus')} />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5 md:gap-0 pb-5 md:pb-8">
            {PHOTO_ESSAY_ITEMS.map((p, i) => (
              <div
                key={`${p.href}-${i}`}
                className={`min-w-0 pb-6 md:pb-0 md:px-4 first:md:pl-0 last:md:pr-0 ${
                  i < PHOTO_ESSAY_ITEMS.length - 1 ? 'md:border-r md:border-black/15' : ''
                }`}
              >
                <a href={p.href} target="_blank" rel="noopener noreferrer" className="flex flex-col h-full group min-w-0">
                  <ArticleImage
                    src={p.img}
                    alt={p.title}
                    wrapperClassName="overflow-hidden mb-3"
                    className="w-full aspect-[4/3] object-cover group-hover:scale-[1.02] transition-transform duration-500"
                  />
                  <span className="font-mono font-bold uppercase tracking-[0.15em] text-[0.6rem] text-primary mb-1">
                    {p.category}
                  </span>
                  <h4 className="font-display font-bold text-lg leading-[1.15] mb-1.5 group-hover:underline underline-offset-2">
                    {p.title}
                  </h4>
                  <p className="font-mono uppercase tracking-[0.12em] text-[0.6rem] text-black/70 mt-auto">{p.tag}</p>
                </a>
              </div>
            ))}
          </div>
        </section>

        {/* ARCHIVE — Interactive 6-category browseable historical achievements (>60 days + Worker archive) */}
        <ChroniclesIssueGrid
          id="archive"
          title="From The Archives"
          trail={copy('olderStories', 'Historical Archive')}
          stories={ARCHIVE_STORIES}
          emptyNotice="No archived stories are currently available."
        />

        {/* NEWSLETTERS */}
        <section id="newsletters" className="border-b-2 border-black scroll-mt-32 pb-8">
          <SectionHead title="Newsletters" trail="PDF EDITIONS" />
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            {NEWSLETTERS.map((n) => (
              <a
                key={n.href}
                href={n.href}
                target="_blank"
                rel="noopener noreferrer"
                className="group flex flex-col justify-between border-2 border-black p-5 hover:bg-black hover:text-white transition-colors duration-200"
              >
                <span className="font-mono uppercase tracking-[0.15em] text-[0.6rem] text-black/50 group-hover:text-white/60 mb-3">
                  MLRIT NEWSLETTER
                </span>
                <p className="font-display font-bold text-xl leading-tight mb-4">{n.label}</p>
                <span className="font-mono uppercase tracking-[0.15em] text-[0.65rem] text-primary group-hover:text-white border-b border-primary group-hover:border-white pb-0.5 self-start">
                  Download PDF ↓
                </span>
              </a>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}

function RailHead({ label, meta }: { label: string; meta: string }) {
  return (
    <div className="flex justify-between items-baseline border-t-2 border-black pt-2 mb-3 gap-2">
      <h3 className="font-mono font-bold uppercase tracking-[0.15em] text-xs shrink-0">{label}</h3>
      <span className="font-mono uppercase tracking-[0.12em] text-[0.58rem] text-black/60 text-right">{meta}</span>
    </div>
  );
}

function SectionHead({ title, trail }: { title: string; trail?: string }) {
  return (
    <div className="flex items-center gap-4 pt-5 md:pt-8 pb-4">
      <h2 className="font-display font-black text-3xl md:text-4xl tracking-tight uppercase">{title}</h2>
      <div className="flex-1 border-t-2 border-black" />
      {trail && (
        <span className="font-mono uppercase tracking-[0.15em] text-[0.65rem] text-black/70 whitespace-nowrap hidden md:block">
          {trail}
        </span>
      )}
    </div>
  );
}
