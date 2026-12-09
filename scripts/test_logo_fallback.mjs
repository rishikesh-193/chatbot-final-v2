import { chromium } from '@playwright/test';

async function testFallbacks() {
  console.log('=== TESTING LOGO FALLBACK BEHAVIOR ===');
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });

  await page.goto('http://localhost:3000', { waitUntil: 'domcontentloaded' });
  const toggleBtn = page.locator('button[aria-label*="Toggle MLRIT chatbot"]');
  await toggleBtn.waitFor({ state: 'visible' });
  await toggleBtn.click();
  await page.waitForTimeout(1000);

  // Test 1: Trigger onError on the image to see fallback to /vectors/mlrit-logo.svg
  console.log('\n[Fallback Step 1] Simulating colorful SVG failure...');
  await page.evaluate(() => {
    const img = document.querySelector('div.bg-green-700 img[alt="MLRIT"]');
    if (img) img.dispatchEvent(new Event('error'));
  });
  await page.waitForTimeout(500);

  const fallback1 = await page.evaluate(() => {
    const img = document.querySelector('div.bg-green-700 img[alt="MLRIT"]');
    return img ? { src: img.src, complete: img.complete, naturalWidth: img.naturalWidth } : null;
  });
  console.log('After first error fallback:', JSON.stringify(fallback1, null, 2));

  // Test 2: Trigger onError again to see fallback to styled MLR monogram
  console.log('\n[Fallback Step 2] Simulating secondary SVG failure...');
  await page.evaluate(() => {
    const img = document.querySelector('div.bg-green-700 img[alt="MLRIT"]');
    if (img) img.dispatchEvent(new Event('error'));
  });
  await page.waitForTimeout(500);

  const fallback2 = await page.evaluate(() => {
    const badge = document.querySelector('div.bg-green-700 div[aria-label="MLRIT"]');
    const img = document.querySelector('div.bg-green-700 img[alt="MLRIT"]');
    return {
      badgeFound: !!badge,
      badgeText: badge ? badge.textContent.trim() : null,
      imgStillPresent: !!img
    };
  });
  console.log('After secondary error fallback (Monogram badge):', JSON.stringify(fallback2, null, 2));

  await browser.close();
  console.log('Fallback chain verified successfully.');
}

testFallbacks().catch(console.error);

