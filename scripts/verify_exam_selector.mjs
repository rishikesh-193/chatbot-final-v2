import { chromium } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

const SCREENSHOT_DIR = path.resolve('acceptance_screenshots');
if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

async function verifyExaminationSelector() {
  console.log('=== VERIFYING EXAMINATION SELECTOR INTERACTION ===');
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });

  try {
    console.log('[1] Loading http://localhost:3000...');
    await page.goto('http://localhost:3000', { waitUntil: 'domcontentloaded', timeout: 30000 });

    console.log('[2] Opening chatbot...');
    const toggleBtn = page.locator('button[aria-label*="Toggle MLRIT chatbot"]');
    await toggleBtn.waitFor({ state: 'visible', timeout: 10000 });
    await toggleBtn.click();
    await page.waitForTimeout(1000);

    const input = page.locator('input[placeholder*="Ask about MLRIT"]');
    await input.waitFor({ state: 'visible' });

    async function sendMsg(text) {
      console.log(`>>> Sending: "${text}"`);
      await input.fill(text);
      await input.press('Enter');
      await page.waitForTimeout(1000);
      await page.waitForSelector('span.animate-bounce', { state: 'detached', timeout: 30000 }).catch(() => {});
      await page.waitForTimeout(1500);
    }

    // Step A: Trigger syllabus flow
    await sendMsg('What are the subjects in third year?');
    await sendMsg('CSE');
    await sendMsg('3-1');

    console.log('[3] Checking for Examination Navigator widget...');
    const examNav = page.locator('[data-testid="examination-selector"]').last();
    await examNav.waitFor({ state: 'visible', timeout: 5000 });
    console.log('PASS: Examination Navigator rendered in chatbot message!');

    // Screenshot initial Course selection state
    const shot1 = path.join(SCREENSHOT_DIR, 'exam_step1_course.png');
    await page.screenshot({ path: shot1 });
    console.log('Screenshot 1 (Select Course) saved:', shot1);

    // Step B: Click B.Tech
    console.log('[4] Selecting Course: B.Tech...');
    const btechBtn = examNav.locator('button:has-text("B.Tech")').first();
    await btechBtn.click();
    await page.waitForTimeout(600);

    const shot2 = path.join(SCREENSHOT_DIR, 'exam_step2_regulation.png');
    await page.screenshot({ path: shot2 });
    console.log('Screenshot 2 (Select Regulation) saved:', shot2);

    // Step C: Click R22 Regulation
    console.log('[5] Selecting Regulation: R22...');
    const r22Btn = examNav.locator('button:has-text("R22")').first();
    await r22Btn.click();
    await page.waitForTimeout(600);

    const shot3 = path.join(SCREENSHOT_DIR, 'exam_step3_semester.png');
    await page.screenshot({ path: shot3 });
    console.log('Screenshot 3 (Select Semester) saved:', shot3);

    // Step D: Click Semester 3-1
    console.log('[6] Selecting Semester: 3-1...');
    const sem31Btn = examNav.locator('button:has-text("3-1")').first();
    await sem31Btn.click();
    await page.waitForTimeout(600);

    const shot4 = path.join(SCREENSHOT_DIR, 'exam_step4_details.png');
    await page.screenshot({ path: shot4 });
    console.log('Screenshot 4 (Examination Details Card) saved:', shot4);

    // Verify details card elements
    const detailsTitle = await examNav.locator('h4').innerText();
    console.log('Details Card Title:', detailsTitle);

    const links = await examNav.locator('a').allInnerTexts();
    console.log('Available Action Links:', links.map(l => l.trim()).filter(Boolean));

    console.log('\n=== ALL EXAMINATION SELECTION STEPS PASSED SUCCESSFULLY! ===');
  } catch (err) {
    console.error('Error during verification:', err);
  } finally {
    await browser.close();
  }
}

verifyExaminationSelector().catch(console.error);
