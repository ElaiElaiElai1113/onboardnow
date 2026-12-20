import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
mkdirSync("evidence", { recursive: true });
const b = await chromium.launch({ channel: "chrome" });
const page = await b.newPage();
page.on("pageerror", (e) => console.log(e));
await page.goto("http://127.0.0.1:8260");
await page.getByText("Recent clients").waitFor({ timeout: 5000 });
for (const width of [1440, 1280, 1070, 820, 390, 320]) {
  await page.setViewportSize({ width, height: 900 });
  await page.evaluate(() => document.fonts.ready);
  console.log(width, await page.evaluate(() => document.body.scrollWidth));
  await page.screenshot({ path: "evidence/board" + width + ".png" });
}
await b.close();
