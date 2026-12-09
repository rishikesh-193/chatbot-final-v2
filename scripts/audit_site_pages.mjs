import fs from 'node:fs';
import path from 'node:path';

// 1. Read lib/info-pages.ts to get all slugs
const infoPagesContent = fs.readFileSync('lib/info-pages.ts', 'utf8');
const infoPageSlugs = [];
const infoPageRegex = /['"]([a-z0-9_\-\/]+)['"]:\s*\{/gi;
let match;
while ((match = infoPageRegex.exec(infoPagesContent)) !== null) {
  if (match[1].includes('/') || ['vision-mission', 'legacy', 'introduction', 'rankings-awards'].includes(match[1])) {
    infoPageSlugs.push(match[1]);
  }
}

// 2. Discover all page.tsx files under app/(frontend)
function getFiles(dir) {
  const subdirs = fs.readdirSync(dir);
  const files = subdirs.map(subdir => {
    const res = path.resolve(dir, subdir);
    return fs.statSync(res).isDirectory() ? getFiles(res) : res;
  });
  return files.reduce((a, f) => a.concat(f), []);
}

const allFrontendFiles = getFiles('app/(frontend)')
  .filter(f => f.endsWith('page.tsx'))
  .map(f => {
    let p = f.replace(/.*app[\\/]\(frontend\)[\\/]?/, '').replace(/[\\/]page\.tsx$/, '').replace(/\\/g, '/');
    return '/' + p;
  });

// 3. Read website_content.py topics
const websiteContentPy = fs.readFileSync('chatbot/website_content.py', 'utf8');
const topicRegex = /"([a-z0-9_]+)":\s*\{\s*\n\s*"keywords"/gi;
const websiteTopics = [];
while ((match = topicRegex.exec(websiteContentPy)) !== null) {
  websiteTopics.push(match[1]);
}

// 4. Read structured_topics.py topics
const structuredTopicsPy = fs.readFileSync('chatbot/structured_topics.py', 'utf8');
const structTopicRegex = /"([a-z0-9_]+)":\s*\{\s*\n\s*"keywords"/gi;
const structTopics = [];
while ((match = structTopicRegex.exec(structuredTopicsPy)) !== null) {
  structTopics.push(match[1]);
}

console.log('=== SITE AUDIT ===');
console.log(`Total Frontend Pages (Routes): ${allFrontendFiles.length}`);
console.log(`Total InfoPage Slugs in lib/info-pages.ts: ${infoPageSlugs.length}`);
console.log(`Website Content Topics in website_content.py: ${websiteTopics.length}`);
console.log(`Structured Topics in structured_topics.py: ${structTopics.length}`);

console.log('\n--- Frontend Pages ---');
console.log(JSON.stringify(allFrontendFiles, null, 2));

console.log('\n--- InfoPage Slugs ---');
console.log(JSON.stringify(infoPageSlugs, null, 2));

console.log('\n--- Existing Website Content Topics ---');
console.log(JSON.stringify(websiteTopics, null, 2));
