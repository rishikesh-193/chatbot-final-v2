import { chromium } from '@playwright/test';
import fs from 'fs';
import path from 'path';

async function main() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();

  console.log('Navigating to http://localhost:3000 ...');
  await page.goto('http://localhost:3000', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(2000);

  // Click toggle button
  const toggleBtn = page.locator('button[aria-label*="Toggle MLRIT chatbot"]');
  await toggleBtn.click();
  await page.waitForTimeout(1000);

  const input = page.locator('input[placeholder*="Ask"]');
  console.log('Chat opened. Sending messages to generate scrollable content...');

  // Send 3 questions
  for (const q of [
    'Who is Marri Laxman Reddy?',
    'What are the examination regulations?',
    'Tell me about the legacy of MLRIT'
  ]) {
    await input.fill(q);
    await input.press('Enter');
    await page.waitForTimeout(3000);
  }

  // Find scroll container
  const scrollContainer = page.locator('div[data-lenis-prevent="true"].overflow-y-auto');
  const count = await scrollContainer.count();
  console.log('Scroll container found with data-lenis-prevent:', count);

  const isScrollable = await scrollContainer.evaluate(el => {
    return {
      scrollHeight: el.scrollHeight,
      clientHeight: el.clientHeight,
      canScroll: el.scrollHeight > el.clientHeight,
      dataLenisPrevent: el.getAttribute('data-lenis-prevent'),
      overscrollContain: window.getComputedStyle(el).overscrollBehaviorY || window.getComputedStyle(el).overscrollBehavior
    };
  });

  console.log('Scroll metrics:', JSON.stringify(isScrollable, null, 2));

  // Test scrolling down and up via wheel
  const box = await scrollContainer.boundingBox();
  if (box) {
    // Scroll down with mouse wheel
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.wheel(0, -300); // scroll up
    await page.waitForTimeout(500);

    const initialScrollTop = await scrollContainer.evaluate(el => el.scrollTop);
    console.log('ScrollTop after scrolling up:', initialScrollTop);

    await page.mouse.wheel(0, 400); // scroll down
    await page.waitForTimeout(500);
    const scrolledScrollTop = await scrollContainer.evaluate(el => el.scrollTop);
    console.log('ScrollTop after scrolling down:', scrolledScrollTop);
  }

  const outDir = 'acceptance_screenshots';
  if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });
  const scPath = path.join(outDir, 'chatbot_scrolling_verified.png');
  await page.screenshot({ path: scPath, fullPage: false });
  console.log('Saved screenshot to:', scPath);

  await browser.close();
}

main().catch(err => {
  console.error('Playwright error:', err);
  process.exit(1);
});
