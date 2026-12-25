/* A second terminal (owner, 21 November: lessons run a server in one terminal and send it requests from
   another). Each tab is its own shell; + opens one, × closes it, Run in terminal types into the one shown. */
import { expect, test, type Page } from "@playwright/test";

const visibleTerm = (page: Page) => page.locator(".bottom-body:not([hidden]) .xterm-rows");

test("a second terminal tab is its own shell", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const r = await page.request.post("/api/auth/signup", { data: { username: `tt${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  const auth = { headers: { Authorization: `Bearer ${token}` } };
  await page.request.post("/api/onboarding/skip", auth);
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  try {
    await page.goto("/labs/python-basics");
    await expect(visibleTerm(page)).toContainText("learner@python-basics", { timeout: 90_000 });
    await expect(page.getByRole("tab", { name: "Terminal", exact: true })).toBeVisible();

    await page.getByRole("button", { name: "Open another terminal" }).click();
    await expect(page.getByRole("tab", { name: "Terminal 2" })).toHaveAttribute("aria-selected", "true");
    await expect(visibleTerm(page)).toContainText("learner@python-basics", { timeout: 30_000 });
    await page.locator(".bottom-body:not([hidden]) .xterm-helper-textarea").focus();
    await page.keyboard.type("echo only-in-two");
    await page.keyboard.press("Enter");
    await expect(visibleTerm(page)).toContainText("only-in-two");

    await page.getByRole("tab", { name: "Terminal 1" }).click();
    await expect(visibleTerm(page)).toContainText("learner@python-basics");
    await expect(visibleTerm(page)).not.toContainText("only-in-two");

    await page.getByRole("button", { name: "Close terminal 2" }).click();
    await expect(page.getByRole("tab", { name: "Terminal", exact: true })).toHaveAttribute("aria-selected", "true");
  } finally {
    await page.request.post("/api/labs/python-basics/workspace/stop", auth);
  }
});

test("Run in terminal from Read mode waits for the shell's first prompt", async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem("labbox.editor", JSON.stringify("classic")); if (!sessionStorage.getItem("begun")) { sessionStorage.setItem("begun", "1"); localStorage.setItem("labbox.mode", JSON.stringify("read")); } });
  const { token } = await (await page.request.post("/api/auth/signup", { data: { username: `tf${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
  const auth = { headers: { Authorization: `Bearer ${token}` } };
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  // A slow shell: it is connected at once and shows its prompt two seconds later. Until then the terminal itself echoes what is
  // typed, and the shell shows it once more behind its prompt, as bash does.
  let promptAt = 0, pastedAt = 0;
  await page.routeWebSocket(/\/ws\/terminal\//, (ws) => {
    let typed = "", ready = false;
    ws.onMessage((m) => {
      const { type, data } = JSON.parse(String(m)) as { type: string; data?: string };
      if (type !== "input" || !data) return;
      pastedAt ||= Date.now();
      ws.send(Buffer.from(data));
      if (!ready) typed += data;
    });
    ws.send(JSON.stringify({ type: "status", message: "connected" }));
    setTimeout(() => { ready = true; promptAt = Date.now(); ws.send(Buffer.from(`learner@python-basics:/workspace$ ${typed}`)); }, 2000);
  });
  try {
    await page.goto("/labs/python-basics?chapter=first-program&step=5");
    await page.getByRole("button", { name: /Run in terminal/ }).first().click();
    const command = "cd /workspace/01-first-program && python3 first.py";
    const screen = async () => (await visibleTerm(page).innerText()).replace(/\u00a0/g, " ").replace(/\n/g, "").trim();
    await expect.poll(screen, { timeout: 90_000 }).toContain(`$ ${command}`);
    expect(await screen()).toBe(`learner@python-basics:/workspace$ ${command}`); // once, and behind the prompt
    expect(pastedAt - promptAt).toBeLessThan(2000); // and as soon as it is there
  } finally {
    await page.request.post("/api/labs/python-basics/workspace/stop", auth);
  }
});

test("while the lab is reset the terminal says that the machine is starting, and not that it is stopped", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const { token } = await (await page.request.post("/api/auth/signup", { data: { username: `ts${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
  const auth = { headers: { Authorization: `Bearer ${token}` } };
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  let go = () => {};
  const held = new Promise<void>((r) => { go = r; });
  await page.route("**/workspace/reset", async (r) => { await held; await r.continue(); });
  page.once("dialog", (d) => d.accept());
  try {
    await page.goto("/labs/python-basics");
    await expect(visibleTerm(page)).toContainText("learner@python-basics", { timeout: 90_000 });
    await page.getByRole("button", { name: /^Machine/ }).click();
    await page.getByRole("menuitem", { name: /Reset lab/ }).click();
    await expect(page.locator(".terminal-overlay")).toHaveText("Your machine is starting...");
    go();
    await expect(page.locator(".terminal-overlay")).toHaveCount(0, { timeout: 60_000 });
    await expect(visibleTerm(page)).toContainText("learner@python-basics", { timeout: 60_000 });
  } finally {
    go();
    await page.request.post("/api/labs/python-basics/workspace/stop", auth);
  }
});
