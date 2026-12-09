import { chromium } from '@playwright/test';
import fs from 'fs';
import path from 'path';

async function main() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();

  console.log('Navigating to http://localhost:3000 ...');
  await page.goto('http://localhost:3000', { waitUntil: 'domcontentloaded', timeout: 15000 });
  await page.waitForTimeout(2500);

  const title = await page.title();
  console.log('Page Title:', title);

  const outDir = 'acceptance_screenshots';
  if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });

  const homeScreenshot = path.join(outDir, 'site_restored_home.png');
  await page.screenshot({ path: homeScreenshot, fullPage: false });
  console.log('Saved screenshot to:', homeScreenshot);

  await browser.close();
}

main().catch(err => {
  console.error('Playwright error:', err);
  process.exit(1);
});
