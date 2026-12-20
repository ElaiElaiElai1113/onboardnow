// Synthetic responses exercise degraded and slow service states without provider writes.
import assert from "node:assert/strict";
import { chromium } from "playwright";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({
    viewport: { width: 1240, height: 820 },
  });
  const base = "http://127.0.0.1:8260";
  const board = await (await page.request.get(base + "/api/dashboard")).json();
  const p = {
    id: "test-only",
    name: "Local Audit",
    agency: "Forma Studio",
    contact: "Bea",
    owner: "Sam Lee",
    start: "2027-01-01",
    phase: "Active",
    plan: { title: "Audit", tasks: ["Prepare"], access: ["Figma"] },
    tasks: [{ title: "Prepare", days: 1, done: true }],
    access: { Figma: "Verified" },
    pending: [],
    files: [{ id: "file", name: "logo.png" }],
    complete: true,
    token: "test-only",
  };
  const job = (id, kind) => ({
    project: p.id,
    id,
    kind,
    attempt: 1,
    state: "failed",
    error: "Check configuration",
    updated: new Date().toISOString(),
  });
  const fixture = {
    ...board,
    projects: [p],
    events: [],
    jobs: [job(1, "Slack"), job(2, "reminder")],
    cloud: { Slack: true },
    targets: { Slack: "sandbox-a" },
  };
  let calls = 0;
  const writes = [];
  await page.route("**/api/**", async (route) => {
    const req = route.request();
    if (req.method() !== "GET") {
      writes.push(req.postDataJSON());
      return route.fulfill({ json: { message: "Simulated" } });
    }
    if (req.url().endsWith("/services")) {
      calls++;
      await new Promise((resolve) => setTimeout(resolve, 2750));
      await route
        .fulfill({
          json: {
            Qwen: false,
            Radicale: true,
            PostgreSQL: true,
            n8n: true,
            Mailpit: true,
          },
        })
        .catch(() => {});
    } else await route.fulfill({ json: fixture });
  });
  const btn = (name) => page.getByRole("button", { name, exact: true });
  await page.goto(base);
  await page.locator(".client").first().click();
  const finish = btn("Complete handoff");
  assert.ok(
    await finish.isEnabled(),
    "Optional failures must not block handoff",
  );
  page.once("dialog", async (dialog) => {
    assert.match(dialog.message(), /sandbox-a/);
    await dialog.dismiss();
  });
  await btn("Retry job").first().click();
  assert.deepEqual(writes, []);
  fixture.jobs.push(job(3, "progress"));
  await page.reload();
  await page.locator(".client").first().click();
  assert.ok(await finish.isDisabled(), "Unsynced calendar must block handoff");
  await btn("Integrations").click();
  await page.getByText("Offline", { exact: true }).waitFor({ timeout: 4500 });
  assert.equal(calls, 1);
  assert.equal(await page.getByText("Online", { exact: true }).count(), 4);
  console.log(
    "PASS · handoff gates, cloud retry cancel, delayed service response",
  );
} finally {
  await browser.close();
}
