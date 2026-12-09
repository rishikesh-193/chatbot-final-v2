import { chromium } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

const SCREENSHOT_DIR = path.resolve('acceptance_screenshots');
if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

async function verifyChatbotLogo() {
  console.log('=== VERIFYING CHATBOT HEADER LOGO ===');
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
  });

  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const consoleErrors = [];

  page.on('console', msg => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });

  try {
    console.log('[1] Loading http://localhost:3000...');
    await page.goto('http://localhost:3000', { waitUntil: 'domcontentloaded', timeout: 30000 });

    console.log('[2] Opening chatbot widget...');
    const toggleBtn = page.locator('button[aria-label*="Toggle MLRIT chatbot"]');
    await toggleBtn.waitFor({ state: 'visible', timeout: 10000 });
    await toggleBtn.click();
    await page.waitForTimeout(1000);

    console.log('[3] Inspecting chatbot header logo...');
    const logoContainer = page.locator('div.bg-green-700 .w-9.h-9');
    await logoContainer.waitFor({ state: 'visible', timeout: 5000 });

    const headerLogo = page.locator('div.bg-green-700 img[alt="MLRIT"]');
    const isImageVisible = await headerLogo.isVisible();

    let logoProps = null;
    if (isImageVisible) {
      logoProps = await headerLogo.evaluate(img => ({
        src: img.src,
        currentSrc: img.currentSrc,
        naturalWidth: img.naturalWidth,
        naturalHeight: img.naturalHeight,
        complete: img.complete,
        alt: img.alt,
        offsetWidth: img.offsetWidth,
        offsetHeight: img.offsetHeight,
      }));
    }

    const fallbackBadge = page.locator('div.bg-green-700 div[aria-label="MLRIT"]');
    const isFallbackVisible = await fallbackBadge.isVisible();

    console.log('Chatbot Header Logo Details:', JSON.stringify(logoProps, null, 2));
    console.log('Fallback badge rendered:', isFallbackVisible);

    // Save full page and cropped header screenshots
    const fullScreenshotPath = path.join(SCREENSHOT_DIR, 'chatbot_open_full.png');
    await page.screenshot({ path: fullScreenshotPath });
    console.log('Full screenshot saved to:', fullScreenshotPath);

    const headerScreenshotPath = path.join(SCREENSHOT_DIR, 'chatbot_header_logo.png');
    const headerElement = page.locator('div.bg-green-700').first();
    await headerElement.screenshot({ path: headerScreenshotPath });
    console.log('Header screenshot saved to:', headerScreenshotPath);

    console.log('\n--- VERIFICATION STATUS ---');
    if (logoProps && logoProps.complete && logoProps.naturalWidth > 0) {
      console.log('PASS: MLRIT emblem loaded successfully with dimensions ' + logoProps.naturalWidth + 'x' + logoProps.naturalHeight);
    } else {
      console.log('FAIL: Logo did not load properly');
    }

  } catch (err) {
    console.error('Error during verification:', err);
  } finally {
    await browser.close();
  }
}

verifyChatbotLogo().catch(console.error);
