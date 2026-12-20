import { randomUUID } from "node:crypto";
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
const video = process.argv.includes("--record");
const url = "http://127.0.0.1:8260/";
const out = "evidence/";
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const size = { width: 1440, height: 1000 };
const context = await browser.newContext({
  viewport: size,
  recordVideo: video ? { dir: out, size } : undefined,
});
const page = await context.newPage();
const errors = [];
page.setDefaultTimeout(15000);
page.on("pageerror", (e) => errors.push(e.message));
const btn = (name) => page.getByRole("button", { name, exact: true });
const text = (name) => page.getByText(name, { exact: true });
const label = (name) => page.getByLabel(name);
const shot = async (name) => {
  if (!video) await page.screenshot({ path: out + name + ".png" });
};
const pause = (ms) => page.waitForTimeout(video ? ms : 50);
const name = video
  ? process.env.DEMO_NAME || "Clay & Co."
  : "Glaze Works " + randomUUID().slice(0, 12);
let projectId;
const workspace = video ? "Forma Studio" : "Fieldwork";
let n = 0;
async function caption(heading, description, ms = 2900) {
  if (!video) return;
  await page.evaluate(
    ([number, h, d]) => {
      let el = document.getElementById("caption");
      if (!el) {
        el = document.createElement("div");
        el.id = "caption";
        el.style.cssText =
          "position:fixed;inset:auto 0 0;z-index:9999;height:108px;display:flex;align-items:center;gap:28px;padding:0 56px;background:#073e33;color:white;pointer-events:none;box-shadow:0 -8px 36px #0e372818";
        document.body.appendChild(el);
        const style = document.createElement("style");
        style.textContent =
          "body{padding-bottom:136px}.toast{bottom:124px}aside{padding-bottom:120px}";
        document.head.appendChild(style);
      }
      el.innerHTML =
        '<strong style="color:#cff68c;font-size:17px;letter-spacing:.8px">ONBOARDNOW &nbsp; / &nbsp; ' +
        number +
        '</strong><div style="border-left:1px solid #528072;padding-left:28px"><b style="font-size:24px;letter-spacing:-.6px">' +
        h +
        '</b><div style="font-size:18px;margin-top:5px;color:#d9ebe6">' +
        d +
        "</div></div>";
    },
    [String(++n).padStart(2, "0"), heading, description],
  );
  await pause(ms);
}
async function center(loc) {
  await loc.evaluate((el) =>
    el.scrollIntoView({ block: "center", behavior: "smooth" }),
  );
  await page.waitForTimeout(550);
}
async function width(w) {
  await page.setViewportSize({ width: w, height: 830 });
  await page.waitForTimeout(120);
  assert.equal(await page.evaluate(() => document.body.scrollWidth), w);
}
async function home() {
  await page.goto(url);
  await text("Recent clients").waitFor();
  if (!video) await label("Workspace").selectOption(workspace);
  await page
    .getByText(workspace, { exact: true })
    .first()
    .waitFor({ state: "attached" });
}
async function dashboard() {
  return await (
    await page.request.get(
      url + "api/dashboard?agency=" + encodeURIComponent(workspace),
    )
  ).json();
}
async function progress(fn) {
  for (let i = 0; i < 80; i++) {
    const d = await dashboard(),
      p = d.projects.find((x) => x.id === projectId);
    if (
      p &&
      fn(
        p,
        d.jobs.filter((j) => j.project === p.id),
      )
    )
      return p;
    await page.waitForTimeout(500);
  }
  throw Error("Expected workflow state timed out for " + name);
}
try {
  await home();
  if (!video) {
    await btn("Templates").click();
    await text("Store launch").waitFor();
    await btn("Integrations").click();
    await text("Online").first().waitFor();
    await btn("Overview").click();
  }
  await caption(
    "From signed client to kickoff",
    "One workspace tracks intake, approvals, missing access and delivery. All data in this demo is fictional.",
    4300,
  );
  await btn("New client").click();
  await pause(650);
  await label("Client name").fill(name);
  await pause(470);
  await label("Contact person").fill("Nina Reyes");
  await pause(470);
  await label("Demo email").fill("nina@example.com");
  await label("Template").selectOption({ label: "Store launch" });
  await pause(2600);
  const created = page.waitForResponse(
    (r) => r.url() === url + "api/projects" && r.request().method() === "POST",
  );
  await btn("Create client").click();
  projectId = (await (await created).json()).id;
  assert.ok(projectId);
  await text("Waiting for intake").waitFor();
  const p = await progress((p) => p.phase === "Intake");
  console.log("Client", name, p.id);
  await caption(
    "A template creates the checklist",
    "The store launch template asks for Shopify, Google Analytics and Meta Ads access.",
  );
  const link = page.getByRole("link", { name: "Client portal" });
  await link.hover();
  await pause(450);
  const portal = await link.getAttribute("href");
  assert.ok(portal.startsWith("http://127.0.0.1:8261/#"));
  if (!video) {
    const popup = context.waitForEvent("page");
    await link.click();
    const tab = await popup;
    await tab.getByText("Fill sample").waitFor();
    await tab.close();
  }
  await page.goto(portal);
  await btn("Fill sample").waitFor();
  if (!video) {
    await width(390);
    await shot("portal");
    await width(320);
    await width(768);
  }
  await btn("Fill sample").click();
  await caption(
    "The client fills in a private portal",
    "A scoped link opens only this project. The agency dashboard runs on a separate local port.",
  );
  await btn("Submit brief").click();
  await text("01 Brief received").waitFor();
  await center(text("02 Brand assets"));
  const upload = label("Upload file");
  if (!video) {
    await upload.setInputFiles({
      name: "fake.png",
      mimeType: "image/png",
      buffer: Buffer.from("oops"),
    });
    await page.getByText(/Error · Choose/).waitFor();
    await shot("upload-error");
  }
  await upload.setInputFiles({
    name: "Brand notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Stoneware in white and clay. Use natural light."),
  });
  await text("Brand notes.txt").waitFor();
  await btn("Mark Shopify shared").click();
  await text("In review").first().waitFor();
  await caption(
    "Keep files and permission checks separate",
    "The portal accepts assets and tracks reported access. The agency verifies permissions independently.",
    3500,
  );
  await progress((p) => p.phase === "Review");
  if (!video) await page.setViewportSize(size);
  await home();
  await page.locator('[data-project="' + projectId + '"]').click();
  await text("Approve onboarding").waitFor();
  await text("Qwen 2.5 · local").waitFor();
  await shot("review");
  if (!video) {
    page.once("dialog", (d) => d.accept());
    await btn("Reopen intake").click();
    await text("Waiting for intake").waitFor();
    await page.goto(portal);
    const newGoal = "Build a store for our revised pottery range.";
    await label("What would you like to achieve?").fill(newGoal);
    await btn("Submit brief").click();
    await text("01 Brief received").waitFor();
    await home();
    await page.locator('[data-project="' + projectId + '"]').click();
    await text("Approve onboarding").waitFor({ timeout: 45000 });
    assert.equal(await text("Approved brief").count(), 0);
    await text(newGoal).first().waitFor();
    const stale = await page.request.post(url + "api/projects/" + p.id, {
      headers: { "X-Onboard": "local" },
      data: {
        action: "approve",
        revision: 0,
        brief: "stale",
        welcome: "stale",
      },
    });
    assert.equal(stale.status(), 409);
    await width(320);
    await shot("review-mobile");
    await page.setViewportSize(size);
  }
  await caption(
    "Review before setup",
    "n8n prepares the plan. Local Qwen drafts a brief. The operator can edit both the summary and welcome email.",
    4400,
  );
  const brief = label("Project brief");
  const original = await brief.inputValue();
  await brief.fill(original + "\n\nStart with a six-piece launch collection.");
  await pause(1600);
  await btn("Approve & set up").click();
  await text("Kickoff checklist").waitFor();
  await progress(
    (p, jobs) =>
      p.phase === "Active" &&
      jobs.filter((j) => j.state === "done").length === (video ? 5 : 6),
  );
  await caption(
    "Approval starts provisioning",
    "The worker writes three folders, syncs three CalDAV tasks and captures two emails in the local inbox.",
    3600,
  );
  await btn("Verify Shopify").click();
  await center(btn("Send reminder"));
  await btn("Send reminder").click();
  await progress((p, jobs) =>
    jobs.some((j) => j.kind === "reminder" && j.state === "done"),
  );
  const jobs = (await dashboard()).jobs.filter((j) => j.project === p.id);
  const r = jobs.find((j) => j.kind === "reminder").receipt;
  assert.ok(
    !r.body.includes("Shopify") &&
      r.body.includes("Google Analytics") &&
      r.body.includes("Meta Ads") &&
      !r.body.includes("Brand assets"),
  );
  const mail = await (
    await page.request.get(
      (await dashboard()).inbox + "/api/v1/message/" + r.message,
    )
  ).json();
  assert.ok(mail.Text.includes("Google Analytics"));
  assert.ok(
    readFileSync(
      ".local/data/clients/" + p.id + "/01 Brief/Project brief.txt",
      "utf8",
    ).includes("six-piece"),
  );
  const summary = page
    .locator("summary")
    .filter({ hasText: "reminder" })
    .first();
  await summary.click();
  await center(summary);
  await caption(
    "Remind only for what is missing",
    "The captured email now lists two permissions. Shopify and the uploaded file are already accounted for.",
    4200,
  );
  await shot("reminder");
  await summary.click();
  if (!video) {
    await btn("Simulate calendar outage").click();
    await progress((p, jobs) =>
      jobs.some((j) => j.state === "failed" && j.attempt === 3),
    );
    const retry = btn("Retry job").first();
    await center(retry);
    await shot("failure");
    await retry.click();
    await progress((p, jobs) => jobs.every((j) => j.state === "done"));
  }
  await page.goto(portal);
  await center(btn("Mark Google Analytics shared"));
  await btn("Mark Google Analytics shared").click();
  await btn("Mark Meta Ads shared").click({ timeout: 7000 });
  await progress((p) =>
    Object.values(p.access).every((x) => x !== "Requested"),
  );
  await caption(
    "Close the remaining gaps",
    "The client reports the last two permissions. Verification stays with the agency.",
  );
  await home();
  await page.locator('[data-project="' + projectId + '"]').click();
  await btn("Verify Google Analytics").click();
  await pause(650);
  await btn("Verify Meta Ads").click();
  await caption(
    "Finish the project checklist",
    "Each completed task updates the same calendar entry. Handoff waits for the last successful sync.",
  );
  for (const task of [
    "Audit storefront",
    "Connect analytics",
    "Review launch checklist",
  ]) {
    await page.locator("button.task").filter({ hasText: task }).click();
    await pause(700);
  }
  await btn("Complete handoff").click();
  await text("Ready for kickoff").waitFor();
  await page.evaluate(() => window.scrollTo(0, 0));
  await caption(
    "Ready for kickoff",
    "n8n prepares the handoff for the team. PostgreSQL retains the event history and execution receipts.",
    4500,
  );
  await shot("ready");
  const done = await progress((p) => p.phase === "Ready");
  for (let i = 0; i < done.tasks.length; i++) {
    const res = await page.request.get(
      "http://127.0.0.1:5249/team/projects/onboard-" + p.id + "-" + i + ".ics",
      {
        headers: {
          Authorization: "Basic " + Buffer.from("team:").toString("base64"),
        },
      },
    );
    assert.ok((await res.text()).includes("STATUS:COMPLETED"));
  }
  if (!video) {
    await width(390);
    await shot("mobile-ready");
    await btn("Navigation").click();
    await page.keyboard.press("Escape");
    await btn("Navigation").focus();
    await page.keyboard.press("Enter");
    await btn("Clients").click();
    await label("Search clients").fill("nobody-here");
    await text("No clients here yet.").waitFor();
    await width(320);
  } else {
    await btn("Integrations").click();
    await text("Online").first().waitFor();
    await caption(
      "Running locally · No external messages",
      "Real local services power this demo. Optional Google Drive, ClickUp and Slack sandboxes are off.",
      4300,
    );
  }
  assert.deepEqual(errors, []);
  console.log("PASS");
} catch (e) {
  console.log(errors);
  await page.screenshot({ path: out + "debug.png" });
  throw e;
} finally {
  await context.close();
  if (video) console.log(await page.video().path());
  await browser.close();
}
