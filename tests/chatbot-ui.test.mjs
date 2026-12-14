import assert from 'node:assert/strict';
import path from 'node:path';
import { chromium } from 'playwright';

const BASE_URL = process.env.CHATBOT_UI_URL || 'http://localhost:3000';
const SCREENSHOT_DIR = process.env.SCREENSHOT_DIR || '';

async function run() {
  const browser = await chromium.launch({ headless: true });
  const consoleErrors = [];
  const pageErrors = [];

  try {
    // ── 1. Desktop Viewport: Launcher, Rotating Invitations, Dismiss ──────
    const desktopCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await desktopCtx.newPage();
    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        // Pre-existing missing event gallery assets on homepage are unrelated to Chatbot
        if (!text.includes('404 (Not Found)')) {
          consoleErrors.push(text);
        }
      }
    });
    page.on('response', (res) => {
      if (res.status() >= 400 && !res.url().includes('/images/events/')) {
        consoleErrors.push(`HTTP ${res.status()} on ${res.url()}`);
      }
    });
    page.on('pageerror', (err) => pageErrors.push(err.message));

    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded' });
    await page.waitForSelector('[data-testid="chatbot-launcher"]', { timeout: 15000 });
    await page.waitForSelector('[data-testid="chatbot-invitation"]', { timeout: 10000 });

    const seenHeadlines = new Set();
    const expectedHeadlines = [
      'Have any doubts? Ask me!',
      'Need help finding something?',
      'Explore MLRIT with me!',
    ];

    for (let i = 0; i < 3; i++) {
      const inv = page.locator('[data-testid="chatbot-invitation"]');
      const txt = await inv.innerText();
      for (const h of expectedHeadlines) {
        if (txt.includes(h)) seenHeadlines.add(h);
      }
      if (SCREENSHOT_DIR) {
        await page.screenshot({ path: path.join(SCREENSHOT_DIR, `ui_launcher_msg_${i + 1}.png`) });
      }
      if (i < 2) {
        await page.waitForTimeout(4700);
      }
    }
    assert.equal(
      seenHeadlines.size,
      3,
      `Expected all 3 rotating headlines, observed: ${[...seenHeadlines].join(' | ')}`
    );

    // Dismiss invitation without disabling launcher
    await page.getByRole('button', { name: 'Dismiss assistant invitation' }).click();
    await page.waitForTimeout(350);
    assert.equal(await page.locator('[data-testid="chatbot-invitation"]').count(), 0);
    assert.equal(await page.locator('[data-testid="chatbot-launcher"]').isVisible(), true);

    // Reload same session — dismissed invitation must NOT reappear
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForSelector('[data-testid="chatbot-launcher"]', { timeout: 15000 });
    await page.waitForTimeout(600);
    assert.equal(await page.locator('[data-testid="chatbot-invitation"]').count(), 0);

    // ── 2. Open Chatbot, Welcome Screen (NO FAQ), Borderless Assistant ────
    await page.locator('[data-testid="chatbot-launcher"]').click();
    await page.waitForSelector('[data-testid="chat-panel"]', { timeout: 10000 });

    const panel = page.locator('[data-testid="chat-panel"]');
    const welcomeText = await panel.innerText();
    assert.ok(welcomeText.includes('Hi there! Welcome to MLRIT.'), 'Missing welcoming greeting');
    assert.ok(!welcomeText.includes('How do I apply for admission?'), 'Old FAQ chips still present');
    assert.ok(!welcomeText.includes('Frequently Asked'), 'Static FAQ heading still present');

    if (SCREENSHOT_DIR) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'ui_desktop_welcome.png') });
    }

    // Check borderless assistant styling
    const assistantMsg = page.locator('[data-testid="assistant-message"]').first().locator('> div').nth(1);
    const styles = await assistantMsg.evaluate((el) => {
      const s = window.getComputedStyle(el);
      return {
        borderTopWidth: s.borderTopWidth,
        backgroundColor: s.backgroundColor,
        boxShadow: s.boxShadow,
      };
    });
    assert.equal(styles.borderTopWidth, '0px', `Assistant message has border: ${styles.borderTopWidth}`);
    assert.equal(styles.backgroundColor, 'rgba(0, 0, 0, 0)', `Assistant message has bg box: ${styles.backgroundColor}`);
    assert.equal(styles.boxShadow, 'none', `Assistant message has shadow: ${styles.boxShadow}`);

    // ── 3. Expand / Minimize / Restore / Close & Reopen ───────────────────
    const beforeBox = await panel.boundingBox();
    await page.getByRole('button', { name: 'Expand chatbot window size' }).click();
    await page.waitForTimeout(300);
    const expandedBox = await panel.boundingBox();
    assert.ok(expandedBox.width > beforeBox.width, 'Expand button did not widen panel');
    await page.getByRole('button', { name: 'Restore chatbot window size' }).click();

    await page.getByRole('button', { name: 'Minimise chatbot' }).click();
    await page.waitForSelector('button[aria-label="Restore MLRIT Assistant conversation"]', { timeout: 5000 });
    await page.getByRole('button', { name: 'Restore MLRIT Assistant conversation' }).click();
    await page.waitForSelector('[data-testid="chat-panel"]', { timeout: 5000 });

    // Send an actual question and verify inline link + borderless reply + persistence across nav
    const input = page.getByLabel('Message MLRIT Assistant');
    await input.fill('Tell me about admissions.');
    await page.getByRole('button', { name: 'Send message' }).click();

    await page.waitForFunction(
      () => document.querySelectorAll('[data-testid="assistant-message"]').length >= 2,
      null,
      { timeout: 25000 }
    );
    await page.waitForTimeout(400);

    const linksInPanel = panel.locator('a');
    const linkCount = await linksInPanel.count();
    assert.ok(linkCount >= 1, 'Expected text hyperlinks instead of nav buttons');

    // Verify zero bulky nav button boxes remain inside assistant messages
    const oldButtonCount = await panel.locator('[data-testid="assistant-message"] svg.rotate-45').count();
    assert.equal(oldButtonCount, 0, 'Old diagonal arrow CTA button still rendered');

    if (SCREENSHOT_DIR) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'ui_desktop_conversation.png') });
    }

    // Send single-exchange syllabus clarification and complete in 1 reply
    await input.fill('I need my syllabus.');
    await page.getByRole('button', { name: 'Send message' }).click();
    await page.waitForFunction(
      () => document.querySelectorAll('[data-testid="assistant-message"]').length >= 3,
      null,
      { timeout: 15000 }
    );
    await input.fill('R22 CSE 3-1');
    await page.getByRole('button', { name: 'Send message' }).click();
    await page.waitForFunction(
      () => document.querySelectorAll('[data-testid="assistant-message"]').length >= 4,
      null,
      { timeout: 15000 }
    );
    await page.waitForTimeout(400);
    const syllabusLinks = await panel.locator('[data-testid="assistant-message"]').last().locator('a').count();
    assert.ok(syllabusLinks >= 1, 'Expected inline PDF hyperlink in syllabus reply');
    if (SCREENSHOT_DIR) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'ui_desktop_syllabus.png') });
    }

    // Verify link keyboard focus & click navigation preserves conversation
    const firstInternalLink = panel.locator('a[href^="/"]').first();
    if ((await firstInternalLink.count()) > 0) {
      await firstInternalLink.focus();
      await firstInternalLink.click();
      await page.waitForTimeout(800);
      assert.ok(
        (await page.locator('[data-testid="assistant-message"]').count()) >= 2,
        'Conversation lost after internal route navigation'
      );
    }

    // Close and reopen preserves messages
    await page.getByRole('button', { name: 'Close chatbot' }).click();
    await page.waitForTimeout(300);
    await page.locator('[data-testid="chatbot-launcher"]').click();
    await page.waitForSelector('[data-testid="chat-panel"]', { timeout: 5000 });
    assert.ok(
      (await page.locator('[data-testid="assistant-message"]').count()) >= 2,
      'Conversation lost after close/reopen'
    );

    // ── 4. Fresh session: verify invitation resumes on close + mobile layout ─
    const mobileCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      reducedMotion: 'reduce',
    });
    const mPage = await mobileCtx.newPage();
    await mPage.goto(BASE_URL, { waitUntil: 'domcontentloaded' });
    await mPage.waitForSelector('[data-testid="chatbot-invitation"]', { timeout: 15000 });

    const invBox = await mPage.locator('[data-testid="chatbot-invitation"]').boundingBox();
    assert.ok(invBox.x >= 0 && invBox.x + invBox.width <= 390, 'Mobile invitation overflows viewport width');

    // Clicking invitation opens chatbot; invitation hides while open
    await mPage.locator('[data-testid="chatbot-invitation"] button').first().click();
    await mPage.waitForSelector('[data-testid="chat-panel"]', { timeout: 5000 });
    await mPage.waitForTimeout(300);
    assert.equal(await mPage.locator('[data-testid="chatbot-invitation"]').count(), 0);

    const mPanelBox = await mPage.locator('[data-testid="chat-panel"]').boundingBox();
    assert.ok(mPanelBox.width <= 390 && mPanelBox.x >= 0, 'Mobile chat panel overflows width');
    if (SCREENSHOT_DIR) {
      await mPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'ui_mobile_open.png') });
    }

    // Closing re-resumes invitation if not dismissed
    await mPage.getByRole('button', { name: 'Close chatbot' }).click();
    await mPage.waitForSelector('[data-testid="chatbot-invitation"]', { timeout: 5000 });

    // ── 5. Tablet viewport sanity check ─────────────────────────────────────
    const tabletCtx = await browser.newContext({ viewport: { width: 768, height: 1024 } });
    const tPage = await tabletCtx.newPage();
    await tPage.goto(BASE_URL, { waitUntil: 'domcontentloaded' });
    await tPage.waitForSelector('[data-testid="chatbot-launcher"]', { timeout: 15000 });
    await tPage.locator('[data-testid="chatbot-launcher"]').click();
    await tPage.waitForSelector('[data-testid="chat-panel"]', { timeout: 5000 });
    const tPanelBox = await tPage.locator('[data-testid="chat-panel"]').boundingBox();
    assert.ok(tPanelBox.width <= 768 && tPanelBox.height <= 1024, 'Tablet panel overflows viewport');

    assert.equal(consoleErrors.length, 0, `Browser console errors: ${consoleErrors.join(' | ')}`);
    assert.equal(pageErrors.length, 0, `Uncaught page errors: ${pageErrors.join(' | ')}`);
    console.log('ALL PHASE 1 UI CHECKS PASSED CLEANLY');
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error('UI TEST FAILED:', err);
  process.exit(1);
});
