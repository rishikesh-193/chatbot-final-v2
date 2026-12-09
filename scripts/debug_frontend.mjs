import { chromium } from '@playwright/test';

async function main() {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  const consoleErrors = [];
  page.on('console', msg => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });

  const failedRequests = [];
  page.on('requestfailed', req => {
    failedRequests.push(`${req.url()} - ${req.failure()?.errorText}`);
  });

  await page.goto('http://localhost:3000', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(3000);

  console.log('Console Errors count:', consoleErrors.length);
  consoleErrors.forEach(e => console.log('Console Error:', e));

  console.log('Failed Requests count:', failedRequests.length);
  failedRequests.forEach(f => console.log('Failed Req:', f));

  // Check hero text
  const heroH1 = await page.locator('h1').allInnerTexts();
  console.log('H1 text found:', heroH1);

  // Take screenshot with scroll down
  await page.screenshot({ path: 'acceptance_screenshots/hero_inspected.png', fullPage: false });
  await page.evaluate(() => window.scrollTo(0, 600));
  await page.waitForTimeout(1000);
  await page.screenshot({ path: 'acceptance_screenshots/scrolled_inspected.png', fullPage: false });

  await browser.close();
}

main().catch(console.error);
