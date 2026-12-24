import { NextResponse } from 'next/server';
import { getEditorialChroniclesData } from '@/lib/chronicles/cms';
import {
  LIVE_FEED_SIZE,
  mergeEditorialAndWorkerFeeds,
  partitionByFreshness,
} from '@/lib/frontPage';
import { getArchivedNewsWithStatus, getLiveNewsWithStatus } from '@/lib/newsApi';

export const dynamic = 'force-dynamic';

/**
 * Public Chronicles JSON API endpoint.
 * Enforces strict publication status (`published` / `archived` only), CMS
 * rejection suppression, 6-category schema, and configurable age policy.
 */
export async function GET() {
  const [liveResult, archiveResult, editorialState] = await Promise.all([
    getLiveNewsWithStatus(LIVE_FEED_SIZE),
    getArchivedNewsWithStatus(),
    getEditorialChroniclesData(),
  ]);

  const { current: mergedCurrent } = mergeEditorialAndWorkerFeeds(
    liveResult.items,
    editorialState.current,
    editorialState.suppressedKeys,
    editorialState.suppressedNormalizedTitles
  );

  const { current: mergedArchive } = mergeEditorialAndWorkerFeeds(
    archiveResult.items,
    editorialState.archived.map((item) => ({ ...item, editorialStatus: 'published' as const })),
    editorialState.suppressedKeys,
    editorialState.suppressedNormalizedTitles
  );

  const { liveWire, currentIssue, historicalArchive, policy } = partitionByFreshness(
    mergedCurrent,
    mergedArchive
  );

  return NextResponse.json(
    {
      status: liveResult.status,
      lastSuccessfulUpdate: liveResult.lastSuccessfulUpdate,
      policy,
      liveWire,
      currentIssue,
      archive: historicalArchive,
    },
    {
      headers: {
        'Cache-Control': 'no-store',
      },
    }
  );
}
