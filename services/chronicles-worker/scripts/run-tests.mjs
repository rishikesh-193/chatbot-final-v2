import { spawnSync } from 'node:child_process';
import { rmSync, writeFileSync } from 'node:fs';

const outDir = '.test-dist';
rmSync(outDir, { recursive: true, force: true });

try {
  const tsc = spawnSync(
    process.execPath,
    [
      '../../node_modules/typescript/bin/tsc',
      'src/taxonomy.ts',
      'src/dedup.ts',
      'src/classifier.ts',
      'src/enrichment.ts',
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
  if (tsc.status !== 0) throw new Error(`Worker tsc failed (${tsc.status})`);

  writeFileSync(`${outDir}/package.json`, JSON.stringify({ type: 'commonjs' }));

  const testRun = spawnSync(process.execPath, ['--test', 'tests/worker.test.mjs'], {
    stdio: 'inherit',
  });
  if (testRun.status !== 0) throw new Error(`Worker tests failed (${testRun.status})`);
} finally {
  rmSync(outDir, { recursive: true, force: true });
}
