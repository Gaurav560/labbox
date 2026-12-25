import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { quietJarvis, signIn } from "./signin";

// Feedback and support (owner, 1 December): a visitor asks for help with an email, a learner sends feedback with a
// rating, and an admin reads both in Admin, Messages, and closes them.
const ROOT = new URL("../..", import.meta.url).pathname;

test("a visitor asks for support, a learner sends feedback, an admin reads and closes them", async ({ page }) => {
  const note = `Contact test ${Date.now()}`;
  await page.goto("/");
  await page.locator("footer").getByRole("link", { name: "Support" }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Support");
  const form = page.getByRole("form", { name: "Ask for help" });
  await form.getByRole("radio", { name: "A lab" }).click();
  await form.getByLabel(/What happened/).fill(`${note}: my lab will not start`);
  await form.getByLabel(/Your email/).fill("visitor@example.org");
  await form.getByRole("button", { name: "Send to support →" }).click();
  await expect(page.getByRole("status")).toContainText("we have your request");

  const name = `ctadmin${Date.now() % 1e8}`;
  const token = await signIn(page, name, { first: true });
  await quietJarvis(page, token);
  await page.goto("/feedback?from=/labs");
  const fb = page.getByRole("form", { name: "Send feedback" });
  await fb.getByRole("radio", { name: "5 of 5" }).click();
  await fb.getByLabel(/What should we keep/).fill(`${note}: love it`);
  await fb.getByRole("button", { name: "Send feedback →" }).click();
  await expect(page.getByRole("status")).toContainText("Thank you");

  execFileSync(`${ROOT}scripts/labbox`, ["admin", "grant", name], { cwd: ROOT });
  try {
    await page.goto("/admin?tab=messages");
    const rows = page.getByRole("row").filter({ hasText: note });
    await expect(rows).toHaveCount(2);
    await expect(rows.filter({ hasText: "visitor@example.org" })).toContainText("Support");
    await expect(rows.filter({ hasText: "love it" })).toContainText("5 of 5");
    for (const left of [1, 0]) {
      await rows.first().getByRole("button", { name: "Close" }).click();
      await expect(rows).toHaveCount(left); // the list has come again: a quicker second click would meet the same row
    }
  } finally {
    execFileSync(`${ROOT}scripts/labbox`, ["admin", "revoke", name], { cwd: ROOT });
  }
});
