import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import http from 'node:http';
import { createRequire } from 'node:module';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import path from 'node:path';

import { SqliteD1Database } from './tests/sqlite-d1-adapter.mjs';

const outDir = '.live-d1-dist';
rmSync(outDir, { recursive: true, force: true });

spawnSync(
  process.execPath,
  [
    '../../node_modules/typescript/bin/tsc',
    'src/taxonomy.ts',
    'src/dedup.ts',
    'src/classifier.ts',
    'src/sources.ts',
    'src/storage.ts',
    'src/index.ts',
    '--outDir',
    outDir,
    '--module',
    'commonjs',
    '--target',
    'es2022',
    '--esModuleInterop',
    '--skipLibCheck',
  ],
  { stdio: 'inherit' }
);
writeFileSync(`${outDir}/package.json`, JSON.stringify({ type: 'commonjs' }));

const require = createRequire(import.meta.url);
const { D1ChroniclesStore } = require(`./${outDir}/storage.js`);
const { runIngestionCycle, handleWorkerRequest } = require(`./${outDir}/index.js`);
const { buildDiscoveryQueries, fetchDiscoverySource } = require(`./${outDir}/sources.js`);
const { classifyArticleDeterministically } = require(`./${outDir}/classifier.js`);
const { deduplicateArticles } = require(`./${outDir}/dedup.js`);

const tmpDir = mkdtempSync(path.join(tmpdir(), 'chronicles-live-d1-'));
const db = new SqliteD1Database(path.join(tmpDir, 'live.sqlite'));
db.applyMigrationFile('migrations/0001_init.sql');

const store = new D1ChroniclesStore(db);

try {
  // Per-source detailed audit using LIVE HTTP fetches
  const specs = buildDiscoveryQueries();
  const perSourceReport = [];

  for (const spec of specs) {
    const out = await fetchDiscoverySource(spec, fetch, 12000);
    const rejReasons = {};
    const accepted = [];
    for (const item of out.items) {
      const cls = classifyArticleDeterministically(item);
      if (cls.decision === 'reject' || !cls.category) {
        const key = cls.rejectionReason || 'rejected';
        rejReasons[key] = (rejReasons[key] || 0) + 1;
      } else {
        accepted.push({ ...item, category: cls.category });
      }
    }
    const ded = deduplicateArticles(accepted);
    const latestPub = ded.items[0]?.published_at || null;
    perSourceReport.push({
      id: spec.id,
      url: spec.url,
      httpStatus: out.httpStatus,
      discovered: out.items.length,
      acceptedBeforeDedup: accepted.length,
      acceptedAfterDedup: ded.items.length,
      rejected: out.items.length - accepted.length,
      duplicatesWithinSource: ded.mergedCount,
      rejectionReasons: rejReasons,
      latestPublishedAt: latestPub,
      error: out.errorMessage || null,
    });
  }

  // Run full Worker ingestion TWICE into SQLite D1
  const run1 = await runIngestionCycle(store, { CURRENT_ISSUE_SIZE: '30' }, fetch);
  const countRun1 = await db.prepare('SELECT COUNT(*) as cnt FROM articles').first();
  const run2 = await runIngestionCycle(store, { CURRENT_ISSUE_SIZE: '30' }, fetch);
  const countRun2 = await db.prepare('SELECT COUNT(*) as cnt FROM articles').first();

  const publishedRows = await store.getCurrentNews(30);
  const archivedRows = await store.getArchivedNews(60);
  const telemetry = await store.getTelemetry();

  // Also test real HTTP Worker endpoint serving from SQLite D1
  const server = http.createServer(async (req, res) => {
    const url = `http://127.0.0.1${req.url || '/'}`;
    const workerRes = await handleWorkerRequest(new Request(url, { method: req.method }), store, {
      ADMIN_SYNC_TOKEN: 'local-test-token',
    }, fetch);
    res.writeHead(workerRes.status, { 'Content-Type': 'application/json' });
    res.end(await workerRes.text());
  });

  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const addr = server.address();
  const baseUrl = `http://127.0.0.1:${addr.port}`;
  const httpNews = await (await fetch(`${baseUrl}/api/news?limit=30`)).json();
  const httpArchive = await (await fetch(`${baseUrl}/api/archive?limit=60`)).json();
  const httpHealth = await (await fetch(`${baseUrl}/api/health`)).json();
  const httpUnauth = await fetch(`${baseUrl}/api/refresh`, { method: 'POST' });
  server.close();

  console.log(JSON.stringify({
    perSourceReport,
    run1,
    run2,
    sqliteRowsAfterRun1: Number(countRun1.cnt),
    sqliteRowsAfterRun2: Number(countRun2.cnt),
    duplicateRowsCreatedOnRun2: Number(countRun2.cnt) - Number(countRun1.cnt),
    telemetry,
    httpEndpoints: {
      newsCount: httpNews.items.length,
      archiveCount: httpArchive.items.length,
      healthStatus: httpHealth.status,
      unauthRefreshStatus: httpUnauth.status,
    },
    publishedArticles: publishedRows.map((r) => ({
      category: r.category,
      title: r.title,
      source: r.source,
      published_at: r.published_at,
      event_date: r.event_date,
      event_kind: r.event_kind,
      link: r.link,
    })),
    archivedArticlesCount: archivedRows.length,
  }, null, 2));
} finally {
  db.close();
  rmSync(tmpDir, { recursive: true, force: true });
  rmSync(outDir, { recursive: true, force: true });
}
