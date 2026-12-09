import { chromium } from '@playwright/test';

async function extractLiveChatResponses() {
  console.log('=== EXACT BROWSER DOM CHAT VERIFICATION ===\n');
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage();

  await page.goto('http://localhost:3000', { waitUntil: 'networkidle', timeout: 30000 });

  // Open chatbot
  const toggleBtn = page.locator('button[aria-label*="Toggle MLRIT chatbot"]');
  await toggleBtn.click();

  const input = page.locator('input[placeholder*="Ask about MLRIT"]');
  await input.waitFor({ state: 'visible', timeout: 10000 });

  const testQueries = [
    { name: 'Test A: Academic Disambiguation', query: 'What are the subjects in third year?' },
    { name: 'Test A: Branch Specification (CSE)', query: 'CSE' },
    { name: 'Test A: Semester Specification (3-1)', query: '3-1' },
    { name: 'Test A: Next Semester Inquiry', query: 'What about the next semester?' },
    { name: 'Test B: General Placement Query', query: 'what about placements in mlrit' },
    { name: 'Test C: Institutional Identity (Chairman)', query: 'who is laxman reddy' },
  ];

  for (const t of testQueries) {
    console.log(`--------------------------------------------------------------------------------`);
    console.log(`[USER INPUT] ${t.query} (${t.name})`);
    
    // Type and send
    await input.fill(t.query);
    await input.press('Enter');

    // Wait for response
    await page.waitForTimeout(1000);
    await page.waitForSelector('svg.animate-spin', { state: 'detached', timeout: 35000 }).catch(() => {});
    await page.waitForTimeout(2000);

    // Get the latest assistant message bubble
    const assistantBubbles = await page.locator('div.flex.gap-2\\.5.justify-start div.max-w-\\[82\\%\\]').allInnerTexts();
    const latestBubble = assistantBubbles[assistantBubbles.length - 1] || 'NO_RESPONSE';
    
    console.log(`[ASSISTANT RESPONSE]\n${latestBubble.trim()}`);
  }

  await browser.close();
}

extractLiveChatResponses().catch(console.error);

