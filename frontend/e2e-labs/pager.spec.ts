/* Long output must not trap a learner in a pager that waits at ":" in the small terminal panel (24 December: psql and git
   did, and took the next command as keys of `less`). Lab machines say PAGER=cat; the Git course teaches the pager instead,
   and there the letter q always leaves it. */
import { expect, test } from "@playwright/test";
import { quietJarvis, signIn, skipAddressQuestion } from "../e2e/signin";

for (const [lab, leave, command] of [
  ["sql-from-zero", "", "psql -c 'SELECT generate_series(1, 200) AS n'"],
  ["git-without-fear", "q", "cd /tmp && git init -q -b main p && cd p && for i in $(seq 40); do git -c user.name=a -c user.email=a@b.c commit -q --allow-empty -m \"change $i\"; done; git log"],
] as const) {
  test(`${lab}: long output ends at the prompt`, async ({ page }) => {
    const token = await signIn(page, `pg${Date.now() % 1_000_000_000}`, { first: true });
    await quietJarvis(page, token);
    await skipAddressQuestion(page.request, token);
    try {
      await page.goto(`/labs/${lab}`);
      await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 180_000 });
      await expect(page.locator(".setup-banner")).toHaveCount(0, { timeout: 180_000 });
      const terminal = page.locator(".xterm-rows").first();
      await page.locator(".xterm").first().click();
      await expect.poll(() => terminal.innerText(), { timeout: 30_000 }).toMatch(/\$\s*$/);
      await page.keyboard.type(command);
      await page.keyboard.press("Enter");
      await page.waitForTimeout(6_000);
      await page.locator(".xterm").first().click();
      if (leave) await page.keyboard.press(leave);
      await page.keyboard.type('echo "still ""here"');
      await page.keyboard.press("Enter");
      await expect.poll(async () => (await terminal.innerText()).replace(/\n/g, ""), { timeout: 20_000 }).toContain("still here");
    } finally {
      await page.request.post(`/api/labs/${lab}/workspace/stop`, { headers: { Authorization: `Bearer ${token}` } });
    }
  });
}
