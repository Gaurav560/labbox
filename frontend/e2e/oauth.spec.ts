/* Sign in with Google and GitHub (owner, 27 November). The providers cannot run in a test, so the server's answers
   are faked in the browser: the buttons appear when the server lists providers and point at its start addresses; a
   return with ?oauth=<code> signs the learner in (the code swapped for a real login made here); a refused sign-in
   says why. The server side of the flow is tested in backend/tests/test_oauth.py. */
import { expect, test } from "@playwright/test";

test("Google and GitHub buttons, and coming back signed in", async ({ page }) => {
  // A real account whose login the faked exchange hands back.
  const username = `oauth${Date.now() % 1_000_000_000}`;
  const made = await (await page.request.post("/api/auth/signup", { data: { username, password: "secret123" } })).json();
  await page.request.post("/api/onboarding/skip", { headers: { Authorization: `Bearer ${made.token}` } });
  // The signup above signed this browser in (its cookies); keep them for the faked exchange and start signed out.
  const login = await page.context().cookies();
  await page.context().clearCookies();

  await page.route("**/api/auth/options", (r) => r.fulfill({ json: { signup: true, providers: ["google", "github"] } }));
  await page.route("**/api/auth/oauth/exchange", async (r) => {
    await page.context().addCookies(login); // what the real exchange does: the login cookies
    await r.fulfill({ json: { ...made, new: false } });
  });

  await page.goto("/login?next=/certificates");
  const google = page.getByRole("link", { name: "Continue with Google" });
  const github = page.getByRole("link", { name: "Continue with GitHub" });
  await expect(google).toHaveAttribute("href", "/api/auth/oauth/google/start?next=%2Fcertificates");
  await expect(github).toHaveAttribute("href", "/api/auth/oauth/github/start?next=%2Fcertificates");
  // Google and GitHub only (owner, 27 November): no username or password form.
  await expect(page.getByLabel("Username")).toHaveCount(0);
  await expect(page.getByLabel("Password")).toHaveCount(0);

  // Back from the provider: the one-time code becomes a login, and the page goes where the learner was heading.
  await page.goto("/login?oauth=one-time-code&next=/certificates");
  await expect(page).toHaveURL(/\/certificates$/);
  await expect(page.getByRole("heading", { name: "My certificates" })).toBeVisible();
  // The login is the HttpOnly cookie; the page keeps no copy (5 December).
  expect(await page.evaluate(() => localStorage.getItem("labbox.token"))).toBeNull();
  expect(await page.evaluate(() => document.cookie)).not.toContain("labbox_session");
});

test("a login that runs out in a lab comes back to that place, also when the first try is refused", async ({ page }) => {
  const made = await (await page.request.post("/api/auth/signup", { data: { username: `oback${Date.now() % 1_000_000_000}`, password: "secret123" } })).json();
  const login = await page.context().cookies();
  await page.addInitScript(() => localStorage.setItem("labbox.mode", JSON.stringify("read")));
  await page.route("**/api/auth/options", (r) => r.fulfill({ json: { signup: true, providers: ["google"] } }));
  await page.route("**/api/auth/oauth/exchange", async (r) => { await page.context().addCookies(login); await r.fulfill({ json: { ...made, new: false } }); });
  // Google's page: the learner turns back there, and the server sends them to /login without a word about where they came from.
  await page.route("**/api/auth/oauth/google/start*", (r) => r.fulfill({ status: 302, headers: { location: "/login?oauth_error=cancelled&provider=google" } }));

  await page.goto("/labs/python-basics?chapter=04-loops");
  await expect(page.locator(".step-count")).toHaveText(/^Scene \d+ of/, { timeout: 30_000 });
  await page.context().clearCookies({ name: "labbox_session" }); // 12 hours after signing in
  await page.getByRole("button", { name: "Continue →" }).click(); // saves the place: 401
  const google = page.getByRole("link", { name: "Continue with Google" });
  const back = /^\/api\/auth\/oauth\/google\/start\?next=%2Flabs%2Fpython-basics%3Fchapter%3D04-loops/;
  await expect(google).toHaveAttribute("href", back, { timeout: 15_000 });
  await google.click();
  await expect(page.getByRole("alert")).toContainText("Sign-in with Google was cancelled.");
  await expect(google).toHaveAttribute("href", back); // the second try still knows

  const next = new URL((await google.getAttribute("href"))!, page.url()).searchParams.get("next")!;
  await page.goto(`/login?oauth=one-time-code&next=${encodeURIComponent(next)}`); // what the server does after a good one
  await expect(page).toHaveURL(/\/labs\/python-basics\?chapter=04-loops/);
  await expect(page.locator(".step-count")).toHaveText(/^Scene \d+ of/, { timeout: 30_000 });
});

test("no answer from the server: the login page says that, and not that sign-in is missing; the buttons come by themselves", async ({ page }) => {
  let away = true;
  await page.route("**/api/auth/options", (r) => (away ? r.fulfill({ status: 502, contentType: "text/html", body: "<h1>502 Bad Gateway</h1>" }) : r.fulfill({ json: { signup: true, providers: ["google"] } })));
  await page.goto("/login");
  await expect(page.getByText("LabBox cannot be reached right now. This page tries again every few seconds.")).toBeVisible();
  await expect(page.getByText("Sign-in is not set up")).toHaveCount(0);
  away = false;
  await expect(page.getByRole("link", { name: "Continue with Google" })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("LabBox cannot be reached right now")).toHaveCount(0);
});

test("a refused sign-in says why, and no buttons without keys", async ({ page }) => {
  await page.route("**/api/auth/options", (r) => r.fulfill({ json: { signup: false, providers: [] } }));
  await page.goto("/login?oauth_error=closed&provider=github");
  await expect(page.getByRole("alert")).toContainText("this GitHub account has no LabBox account yet");
  await expect(page.getByRole("link", { name: "Continue with Google" })).toHaveCount(0);
});
