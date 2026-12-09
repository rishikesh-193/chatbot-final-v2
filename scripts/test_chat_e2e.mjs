import { chromium } from '@playwright/test';

async function main() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();

  const consoleLogs = [];
  page.on('console', msg => consoleLogs.push(`[${msg.type()}] ${msg.text()}`));

  await page.goto('http://localhost:3000', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(2000);

  // Click the floating chatbot button
  const chatBtn = page.locator('button[aria-label="Open chat"], button[aria-label="Toggle chat"], button:has-text("MLRIT")').first();
  await chatBtn.click();
  await page.waitForTimeout(1000);

  // Check if chat panel opened
  const chatPanel = page.locator('div[data-testid="chat-panel"], input[placeholder*="Ask"]').first();
  console.log('Chat opened:', (await chatPanel.count()) > 0);

  // Type message: "Who is Marri Laxman Reddy?"
  const input = page.locator('input[placeholder*="Ask"]');
  await input.fill('Who is Marri Laxman Reddy?');
  await input.press('Enter');

  // Wait for response
  await page.waitForTimeout(4000);

  const messages = await page.locator('.space-y-4 > div').allInnerTexts();
  console.log('--- Messages after Q1 ---');
  messages.forEach((m, i) => console.log(`Msg ${i}:`, m.replace(/\n/g, ' ')));

  // Try Q2: "marri lakshman reddy"
  await input.fill('marri lakshman reddy');
  await input.press('Enter');
  await page.waitForTimeout(4000);

  const messages2 = await page.locator('.space-y-4 > div').allInnerTexts();
  console.log('--- Messages after Q2 ---');
  messages2.forEach((m, i) => console.log(`Msg ${i}:`, m.replace(/\n/g, ' ')));

  console.log('Console Logs count:', consoleLogs.length);
  const errors = consoleLogs.filter(l => l.includes('[error]'));
  console.log('Console Errors:', errors);

  await browser.close();
}

main().catch(console.error);
