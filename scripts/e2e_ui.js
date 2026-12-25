// Browser smoke test of the real UI: signup -> chat -> preview -> confirm -> order tracking -> mobile layout.
// Needs: backend running with LLM_PROVIDER=rule-based (or a Gemini key), frontend running, and `npm i -D playwright`.
//   WEB=http://localhost:3000 node scripts/e2e_ui.js
const { chromium } = require('playwright');
const WEB = process.env.WEB || 'http://localhost:3000';
(async () => {
  const b = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined}); const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await p.goto(`${WEB}/signup`);
  await p.fill('input[type=email]', `u${Date.now()}@t.com`); await p.fill('input[type=password]', 'password123');
  await p.selectOption('select', 'veg'); await p.fill('input[placeholder^="Allergens"]', 'peanuts'); await p.fill('input[placeholder="City"]', 'Bengaluru');
  await p.click('button:has-text("Sign up")'); await p.waitForURL('**/chat');
  await p.fill('input[aria-label=Message]', 'order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian');
  await p.click('button:has-text("Send")'); await p.waitForSelector('text=Order preview', { timeout: 60000 });
  await p.click('button:has-text("Confirm order")'); await p.waitForSelector('text=Order placed', { timeout: 60000 });
  await p.goto(`${WEB}/orders`); await p.click('a[href^="/orders/"]'); await p.waitForSelector('text=/PLACED/i');
  console.log('PASS: signup, chat, preview, confirm, tracking page');
  await p.setViewportSize({ width: 390, height: 800 }); await p.goto(`${WEB}/chat`); await p.waitForSelector('input[aria-label=Message]');
  if (errs.length || await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw Error('Mobile overflow or page errors: ' + errs.join(', '));
  console.log('PASS: mobile chat renders; page errors:', JSON.stringify(errs));
  await b.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
