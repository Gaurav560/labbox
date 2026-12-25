/* Without a mouse: the files and the open tabs are reached with Tab and opened with Enter or Space; and the keyboard gets out of
   the editor and the terminal again, which take Tab for themselves (Ctrl+M, written in the editor's status line). */
import { expect, test } from "@playwright/test";

test("files, open tabs, and the way out of the editor and the terminal, with the keyboard alone", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("labbox.editor", JSON.stringify("classic")));
  const { token } = await (await page.request.post("/api/auth/signup", { data: { username: `keys${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
  const headers = { Authorization: `Bearer ${token}` };
  await page.goto("/");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  const focused = page.locator(":focus"), open = page.locator(".tab.active"), scene = page.locator(".step-count");
  /** Tab until something of this kind has the keyboard. */
  const tabTo = async (what: string) => {
    for (let i = 0; i < 25; i++) {
      await page.keyboard.press("Tab");
      if (await focused.evaluate((e, w) => !!e.closest(w), what).catch(() => false)) return;
    }
    throw new Error(`Tab never reached ${what}`);
  };
  try {
    await page.goto("/labs/python-basics?chapter=first-program&step=0");
    await expect(open).toContainText("hello.py", { timeout: 90_000 });
    await expect(page.locator(".xterm-rows").first()).toContainText("learner@python-basics", { timeout: 60_000 });

    // The files: a row is reached and seen; Enter opens a folder, the arrows walk, Space opens a file. The scenes stay where they are.
    await page.getByTitle("Refresh").focus();
    await page.keyboard.press("Tab");
    await expect(focused).toHaveRole("treeitem");
    await expect(focused).toHaveAccessibleName("01-first-program");
    await expect(focused).toHaveCSS("outline-style", "solid");
    await expect(focused).toHaveAttribute("aria-expanded", "false");
    await page.keyboard.press("Enter");
    await expect(focused).toHaveAttribute("aria-expanded", "true");
    for (let i = 0; i < 3 && (await focused.getAttribute("aria-label")) !== "fix_me.py"; i++) await page.keyboard.press("ArrowDown");
    await expect(focused).toHaveAccessibleName("fix_me.py");
    await page.keyboard.press("Space");
    await expect(open).toContainText("fix_me.py");
    await expect(focused).toHaveAttribute("aria-selected", "true");
    await expect(scene).toHaveText(/^Scene 1 of/);

    // The open files.
    await tabTo(".tab");
    await expect(focused).toHaveRole("tab");
    const other = (await focused.getAttribute("title"))!;
    expect(other).not.toContain("fix_me.py");
    await page.keyboard.press("Enter");
    await expect(open).toHaveAttribute("title", other);

    // Into the editor and out of it.
    await tabTo(".monaco-editor");
    const inEditor = () => focused.evaluate((e) => !!e.closest(".monaco-editor"));
    const hint = page.locator(".leave-key");
    await expect(hint).toHaveText("Ctrl+M: Tab leaves the editor");
    await page.keyboard.press("Control+m");
    await expect(hint).toContainText("Tab leaves the editor (");
    await page.keyboard.press("Tab");
    expect(await inEditor()).toBe(false);
    await page.keyboard.press("Shift+Tab");
    expect(await inEditor()).toBe(true);
    await page.keyboard.press("Control+m"); // Tab writes spaces again
    await expect(hint).toHaveText("Ctrl+M: Tab leaves the editor");
    await page.keyboard.press("Tab");
    expect(await inEditor()).toBe(true);
    await page.keyboard.press("Control+z");

    // The same key in the terminal, where Tab completes names until then.
    const inTerminal = () => focused.evaluate((e) => !!e.closest(".xterm"));
    await page.locator(".xterm-helper-textarea").first().focus();
    await page.keyboard.press("Tab");
    expect(await inTerminal()).toBe(true);
    await page.keyboard.press("Control+m");
    await expect(page.locator(".terminal-body [role=status]")).toContainText("Tab leaves the terminal now");
    await page.keyboard.press("Shift+Tab");
    expect(await inTerminal()).toBe(false);
    await expect(page.locator(".terminal-body [role=status]")).toHaveCount(0);

    // With the mouse nothing changes: a click on a file leaves the arrow keys to the lesson.
    await page.locator(".tree-row", { hasText: "fix_me.py" }).click();
    await expect(open).toContainText("fix_me.py");
    await page.keyboard.press("ArrowRight");
    await expect(scene).toHaveText(/^Scene 2 of/);
  } finally {
    await page.request.post("/api/labs/python-basics/workspace/stop", { headers });
  }
});
