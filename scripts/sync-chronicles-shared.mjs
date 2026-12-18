import { readFileSync, writeFileSync } from 'node:fs';

const cls = readFileSync('lib/chronicles/classifier.ts', 'utf8').replace("'./categories'", "'./taxonomy'");
writeFileSync('services/chronicles-worker/src/classifier.ts', cls, 'utf8');

const dedup = readFileSync('lib/chronicles/dedup.ts', 'utf8');
writeFileSync('services/chronicles-worker/src/dedup.ts', dedup, 'utf8');

const cat = readFileSync('lib/chronicles/categories.ts', 'utf8');
// Verify taxonomy matches exact approved list
for (const c of [
  'Institutional Awards',
  'Student Achievements',
  'Industry Partnerships',
  'Hackathons',
  'Academic Conferences',
  'Sports Achievements',
]) {
  if (!cat.includes(c)) throw new Error(`Missing category ${c}`);
}

console.log('Synchronized classifier.ts and dedup.ts into services/chronicles-worker/src/');
