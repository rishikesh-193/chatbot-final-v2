import { chromium } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

const SCREENSHOT_DIR = path.resolve('acceptance_screenshots');
if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

async function runBrowserAcceptance() {
  console.log('=== LAUNCHING REAL BROWSER ACCEPTANCE TESTING ===');
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
  });

  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
  });
  const page = await context.newPage();

  console.log('[1] Navigating to http://localhost:3000...');
  await page.goto('http://localhost:3000', { waitUntil: 'networkidle', timeout: 30000 });
  console.log('    Page loaded successfully.');

  // Find and click the chatbot toggle button
  console.log('[2] Locating chatbot toggle button...');
  const toggleBtn = page.locator('button[aria-label*="Toggle MLRIT chatbot"]');
  await toggleBtn.waitFor({ state: 'visible', timeout: 10000 });
  await toggleBtn.click();
  console.log('    Chatbot toggle clicked.');

  // Wait for chat input
  const input = page.locator('input[placeholder*="Ask about MLRIT"]');
  await input.waitFor({ state: 'visible', timeout: 10000 });
  console.log('    Chat input is visible.');

  async function askQuestion(query, screenshotName) {
    console.log(`\n>>> User: "${query}"`);
    await input.fill(query);
    await input.press('Enter');

    // Wait for response: loader disappears and new assistant message appears
    await page.waitForTimeout(1000);
    // Wait until loading spinner disappears
    await page.waitForSelector('svg.animate-spin', { state: 'detached', timeout: 30000 }).catch(() => {});
    await page.waitForTimeout(1500);

    // Get all assistant messages
    const assistantMessages = await page.locator('.prose, [class*="markdown"], p').allInnerTexts();
    const lastAnswer = assistantMessages[assistantMessages.length - 1] || '';
    
    // Also take screenshot of the chat window
    const screenshotPath = path.join(SCREENSHOT_DIR, `${screenshotName}.png`);
    await page.screenshot({ path: screenshotPath });
    console.log(`    Screenshot saved to: ${screenshotPath}`);
    console.log(`    Assistant: ${lastAnswer.slice(0, 200)}...`);
    return { query, answer: lastAnswer, screenshotPath };
  }

  const results = [];

  // Query 1: Academic Clarification
  results.push(await askQuestion('What are the subjects in third year?', '01_test_a_subjects'));
  
  // Query 2: Multi-turn branch continuation
  results.push(await askQuestion('CSE', '02_test_a_cse'));

  // Query 3: Multi-turn semester continuation
  results.push(await askQuestion('3-1', '03_test_a_sem31'));

  // Query 4: Next semester
  results.push(await askQuestion('What about the next semester?', '04_test_a_next_sem'));

  // Query 5: Placement query
  results.push(await askQuestion('what about placements in mlrit', '05_test_b_placements'));

  // Query 6: Institutional leadership query
  results.push(await askQuestion('who is laxman reddy', '06_test_c_laxman_reddy'));

  await browser.close();
  console.log('\n=== ALL BROWSER ACCEPTANCE TESTS FINISHED ===');
  return results;
}

runBrowserAcceptance().catch((err) => {
  console.error('Browser acceptance test failed:', err);
  process.exit(1);
});

