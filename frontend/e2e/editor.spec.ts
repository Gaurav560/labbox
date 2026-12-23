/* Offline completion in the editor: keywords, library calls the labs use, and snippets. No AI. */
import { skipAddressQuestion } from "./signin";
import { expect, test } from "@playwright/test";

test("the editor suggests Python names and snippets", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic"))); // these tests drive the classic editor
  const r = await page.request.post("/api/auth/signup", { data: { username: `ed${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await skipAddressQuestion(page.request, token);
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/redis-in-practice");
  await expect(page.locator(".tab.active")).toContainText("compare.py", { timeout: 60_000 }); // chapter 1 opens its script
  const editor = page.locator(".monaco-editor").first();
  await expect(editor).toBeVisible();

  await editor.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.press("Enter");
  await page.keyboard.type("r.hge", { delay: 30 });
  const suggest = page.locator(".suggest-widget");
  await expect(suggest).toBeVisible();
  await expect(suggest).toContainText("hgetall");

  await page.keyboard.press("Escape");
  await page.keyboard.press("Control+a");
  await page.keyboard.type("ifma", { delay: 30 });
  await expect(suggest).toContainText("ifmain");
  await page.keyboard.press("Enter");
  await expect(page.locator(".view-lines")).toContainText('if __name__ == "__main__":');
  // Leave the learner's file as it was: undo everything typed here.
  for (let i = 0; i < 10; i++) await page.keyboard.press("Control+z");
});

test("AI completion can be switched off and stays off", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic"))); // these tests drive the classic editor
  const r = await page.request.post("/api/auth/signup", { data: { username: `ai${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await skipAddressQuestion(page.request, token);
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 }); // chapter 1 opens its first task's file
  const toggle = page.getByRole("button", { name: /✦ AI (on|off)/ });
  // Completion is offered only when the server maps a code model (lab-code). Without one, the switch is hidden.
  const config = await (await page.request.get("/api/ai/config", { headers: { Authorization: `Bearer ${token}` } })).json();
  if (!config.completion) {
    await expect(toggle).toHaveCount(0);
    return;
  }
  await expect(toggle).toHaveText("✦ AI on");
  await toggle.click();
  await expect(toggle).toHaveText("✦ AI off");
  await page.reload();
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  await expect(page.getByRole("button", { name: /✦ AI (on|off)/ })).toHaveText("✦ AI off");
});

test("labs open in real VS Code, and the switch goes back to the classic editor", async ({ page }) => {
  const r = await page.request.post("/api/auth/signup", { data: { username: `vsc${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await skipAddressQuestion(page.request, token);
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/fastapi-first-api");
  const vscode = page.frameLocator("iframe.ide-frame");
  await expect(vscode.locator(".monaco-workbench")).toBeVisible({ timeout: 90_000 });
  await expect(vscode.locator(".explorer-folders-view")).toContainText("01-first-api", { timeout: 30_000 });
  await expect(vscode.locator(".monaco-dialog-box")).toHaveCount(0); // no workspace trust prompt
  // Focus hides LabBox's own file tree, so VS Code (its own sidebar, Ctrl+B) has no Focus button; Lite has.
  const focusBtn = page.locator(".topbar").getByRole("button", { name: /^(Focus|Exit focus)$/ });
  await expect(focusBtn).toHaveCount(0);
  await page.getByRole("button", { name: "Lite" }).click();
  await expect(page.locator(".tree-row", { hasText: "01-first-api" })).toBeVisible();
  await expect(focusBtn).toHaveText("Focus");
  await focusBtn.click();
  await expect(page.locator(".tree-row")).toHaveCount(0);
  await focusBtn.click();
  await expect(page.locator(".tree-row", { hasText: "01-first-api" })).toBeVisible();
  await page.getByRole("button", { name: "IDE", exact: true }).click();
  await expect(page.frameLocator("iframe.ide-frame").locator(".monaco-workbench")).toBeVisible({ timeout: 60_000 });
  await expect(focusBtn).toHaveCount(0);
});

test("language labs have no VS Code: the Lite editor, no IDE switch", async ({ page }) => {
  // Owner, 2 December: no VS Code in the language labs (ide: false), even for a learner who picked the IDE before.
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("vscode")));
  const r = await page.request.post("/api/auth/signup", { data: { username: `novs${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  await skipAddressQuestion(page.request, token);
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  await expect(page.locator(".monaco-editor").first()).toBeVisible();
  await expect(page.locator("iframe.ide-frame")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "IDE", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Lite", exact: true })).toHaveCount(0);
});

test("the editor follows a file that a command changes, and never replaces a newer file silently", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const r = await page.request.post("/api/auth/signup", { data: { username: `disk${Date.now() % 1_000_000_000}`, password: "secret123" } });
  const { token } = await r.json();
  const headers = { Authorization: `Bearer ${token}` };
  await skipAddressQuestion(page.request, token);
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs/python-basics");
  await expect(page.locator(".tab.active")).toContainText("hello.py", { timeout: 60_000 });
  await expect(page.locator(".status-label")).toHaveText("Running", { timeout: 60_000 });
  const path = (await page.locator(".tab.active").getAttribute("title"))!;
  const lines = page.locator(".monaco-editor .view-lines").first();

  // git merge, a formatter, sed: a command writes the file that is open here.
  await expect.poll(() => page.locator(".xterm-rows").first().innerText(), { timeout: 20_000 }).toMatch(/learner@python-basics/);
  await page.locator(".bottom-body:not([hidden]) .xterm-helper-textarea").focus();
  await page.keyboard.type(`sed -i '1i # from the terminal' ${path}`); // the first line: the editor draws only the lines in view
  await page.keyboard.press("Enter");
  await expect(lines).toContainText("# from the terminal", { timeout: 15_000 });
  await expect(page.locator(".tab.active")).not.toHaveClass(/dirty/);

  // Typed here while a command changed the file, before the page could see it: the page asks first.
  await page.route(/\/api\/labs\/python-basics\/files$/, (route) => route.abort());
  const onDisk = async () => (await (await page.request.get(`/api/labs/python-basics/files/content?path=${path}`, { headers })).json()).content as string;
  const byCommand = (content: string) => page.request.put("/api/labs/python-basics/files/content", { headers, data: { path, content } });
  const type = async (text: string) => {
    await lines.click();
    await page.keyboard.press("Control+End");
    await page.keyboard.type(text);
  };
  await byCommand("# merged by git\n");
  let asked = page.waitForEvent("dialog");
  await Promise.all([asked.then((d) => { expect(d.message()).toContain("was changed outside this editor"); return d.dismiss(); }), type("# typed")]);
  await expect(lines).toContainText("# merged by git");
  expect(await onDisk()).toBe("# merged by git\n");

  await byCommand("# merged again\n");
  asked = page.waitForEvent("dialog");
  await Promise.all([asked.then((d) => d.accept()), type("# mine")]);
  await expect.poll(onDisk).toContain("# mine");
  expect(await onDisk()).not.toContain("merged again");
});
