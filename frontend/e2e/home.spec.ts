/* The public home page: works logged out, shows the live catalog, and leads into sign-up and onboarding. */
import { expect, test } from "@playwright/test";
import { signIn } from "./signin";

test("home page for visitors leads to sign up and onboarding", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("The AI wave is here Learn to ride or drown");
  await expect(page).toHaveTitle(/LabBox by Telusko/);
  // Certificates (owner, 27 November): a sample certificate and how it is shared.
  const certs = page.locator("#certificates");
  await expect(certs.getByRole("heading", { level: 2 })).toHaveText("Finish a lab. Share the proof.");
  await expect(certs.getByRole("article", { name: "A sample certificate" })).toContainText("Meera Iyer");
  await expect(certs.getByRole("list", { name: "Share on" })).toContainText("LinkedIn");
  // The logo, as a link home and as the favicon.
  await expect(page.locator(".home-header").getByRole("link", { name: "LabBox by Telusko home" })).toBeVisible();
  expect((await page.request.get("/favicon.svg")).headers()["content-type"]).toContain("svg");
  // Leaderboard, Premium Reads, Challenges and Quiz battles are open to look at; playing needs a login (owner, 8 December).
  const nav = page.locator(".home-nav");
  await expect(nav.getByRole("link", { name: "Leaderboard" })).toHaveAttribute("href", "/leaderboard");
  await expect(nav.getByRole("link", { name: "Premium Reads" })).toHaveAttribute("href", "/library");
  await expect(nav.getByRole("link", { name: "Challenges" })).toHaveAttribute("href", "/challenges");
  await expect(nav.getByRole("link", { name: "Quiz battles" })).toHaveAttribute("href", "/quiz");
  // The hero: the headline above a film strip of AI course cards (owner, 30 November; the coast print removed).
  await expect(page.locator(".uh-hero-print")).toHaveCount(0);
  await expect(page.locator(".uh-promise")).toHaveText("No tutorial hell. You learn by building.");
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBe(0); // no sideways scroll
  await expect(page.locator(".uh-term")).toHaveCount(0);
  // Start a lab: the lab's real stack packs itself into one container, line by line, then a tick and Start.
  const machine = page.locator("#machine");
  await expect(machine.getByRole("heading", { level: 2 })).toHaveText("One click. Your lab is ready.");
  await machine.scrollIntoViewIfNeeded();
  // The first run starts by itself when the section comes into view (owner, 25 November).
  await expect(machine.locator(".ua-container")).toBeVisible(); // the Docker-style shipping container
  await expect(machine.locator(".ua-box.is-sealed")).toBeVisible({ timeout: 30_000 });
  await expect(machine.locator(".ua-log li.is-piece")).toHaveCount(6); // LangChain: Linux, Python, LangChain, gateway, editor, AI
  await expect(machine.locator(".ua-dock li")).toHaveCount(0); // all of them went in
  await expect(machine.locator(".ua-c-box")).toHaveCount(6); // each one stays inside as a crate, seen through the wall
  await expect(machine.locator(".ua-log li.is-cmd")).toContainText("docker start");
  await expect(machine.locator(".ua-c-plate")).toContainText("RUNNING");
  await expect(machine.getByRole("tab")).toHaveText(["LangChain", "Spring AI", "RAG", "Spring Boot", "Python", "Postgres", "Linux", "FastAPI", "Redis"]);
  await expect(machine.locator(".ua-log li").nth(2)).toContainText("LangChain 1.7"); // the labs' own versions: backend/tests/test_site_words.py
  await expect(machine.locator(".ua-stamp")).toHaveAttribute("aria-label", "Ready");
  await expect(machine.locator(".ua-ready")).toHaveCount(0); // the Start row is off (owner, 1 December)
  await machine.getByRole("tab", { name: "Redis" }).click();
  await expect(machine.locator(".ua-c-plate")).toContainText("TAP TO START"); // a lab change waits for Run or a tap
  await expect(machine.getByText("Try it: tap Run")).toBeVisible();
  await expect(machine.locator(".ua-log li.is-piece")).toHaveCount(0); // a new lab waits for its own click
  await machine.getByRole("button", { name: /Spin up the Redis machine/ }).click();
  await expect(machine.locator(".ua-box.is-sealed")).toBeVisible({ timeout: 30_000 });
  await expect(machine.locator(".ua-log li.is-piece")).toHaveCount(7);
  await expect(machine.locator(".ua-log")).toContainText("Redis replica");
  await expect(machine).not.toContainText("VS Code");
  // The catalog comes from the server: a folding screen, one panel per category, not every lab (owner, 25 November).
  const languages = page.locator("#labs .uh-panel", { hasText: "Languages" });
  await expect(languages).toContainText("Python from zero"); // every lab listed, no count (owner, 1 December)
  await expect(languages).toHaveAttribute("href", "/login?signup=1");
  await expect(page.locator("#labs .u-row")).toHaveCount(0);
  await expect(page.locator("#labs .uh-all a")).toHaveText("See labs →");
  // The AI labs come first, right under the hero, with the Forward Deployed Engineer course in the spotlight
  // (owner, 27 November).
  const ai = page.locator("#ai");
  await expect(ai.locator(".ai-spot h3")).toHaveText("Forward Deployed Engineer");
  await expect(ai.locator(".ai-spot-go")).toHaveAttribute("href", "/courses/forward-deployed-engineer"); // not straight to sign-up
  await expect(ai.locator(".ai-rows")).toHaveCount(0); // "Explore more AI labs" is off (owner, 1 December)
  await expect(ai.locator(".ai-spot-art img")).toBeVisible(); // its big picture (the email demo is off for now)
  await expect(ai.locator(".ai-demo")).toHaveCount(0);
  await expect(ai.locator(".ai-spot-tag")).toHaveText(/^New ?The hottest job in AI\.$/);
  expect(await page.evaluate(() => {
    const hero = document.querySelector("main")!.firstElementChild!;
    return !!hero.nextElementSibling?.matches("#machine, :has(> #machine)"); // the lab machine right after the hero (owner, 1 December)
  })).toBe(true);
  // "AI labs" in the menu jumps to the AI section (owner, 27 November).
  await expect(page.locator(".home-nav").getByRole("link", { name: "AI labs" })).toHaveAttribute("href", "#hero");
  await expect(page.locator("#inside")).toHaveCount(0); // the Inside a lab section is gone (owner, 25 November)
  await expect(page.locator("#labs .uh-panel", { hasText: "DevOps" })).not.toContainText(/\d+ labs?/);
  // The closing panel has no "first win" line.
  await expect(page.locator(".uh-final")).not.toContainText("first win");

  // FAQs sit just above the footer, and the footer itself no longer links to them.
  await page.locator(".h-faq-item summary", { hasText: "Do I need an API key" }).click();
  await expect(page.locator(".h-faq-item[open]")).toContainText("lab requests");
  await expect(page.locator(".home-footer").getByRole("link", { name: "FAQs" })).toHaveCount(0);

  // Get started goes to sign up (it said "Start free" until 1 December: the owner, "I am not giving it for free"): Google and GitHub only (owner, 27 November); a new account then starts onboarding.
  await page.locator(".uh-hero").getByRole("link", { name: "Get started →" }).click();
  await expect(page.getByRole("heading", { name: "Create your account" })).toBeVisible();
  await expect(page.getByLabel("Username")).toHaveCount(0);
  await signIn(page, `home${Date.now() % 1_000_000_000}`, { first: true });
  // No onboarding questions for now (owner, 30 November): a new account lands on its labs.
  await expect(page.getByText("Your labs")).toBeVisible();
  await expect(page).toHaveURL(/\/labs$/);
  // Coming soon is hidden for now (owner, 30 November): no card under the labs.
  await expect(page.getByRole("link", { name: "Coming soon to LabBox" })).toHaveCount(0);

  // Logged in, / is the learner's dashboard (owner's UX review, step 2).
  await page.goto("/");
  await expect(page).toHaveURL(/\/labs$/);
  // The marketing page is still at /?home, and there it offers to continue instead of signing up.
  await page.goto("/?home");
  await expect(page.locator(".home-header").getByRole("link", { name: "Continue learning →" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Log in" })).toHaveCount(0);
  await page.locator(".home-header").getByRole("link", { name: "Continue learning →" }).click();
  await expect(page).toHaveURL(/\/labs$/);

  // An expired login does not lock visitors out of the home page (an old stored one, which the page tries to move into
  // the cookie and the server refuses).
  // Leave the dashboard first: its requests, answered 401 once the cookie is gone, rightly send it to /login.
  await page.goto("about:blank");
  await page.context().clearCookies();
  await page.goto("/faq");
  await page.evaluate(() => localStorage.setItem("labbox.token", "expired-or-garbage"));
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator(".home-header").getByRole("link", { name: "Log in" })).toBeVisible();
  await expect(page.locator(".home-header").getByRole("link", { name: "Get started" })).toHaveCount(0);
  // Chrome drops downloads when Docker adds a lab network on the same computer; the page asks again by itself.
  expect(errors.filter((e) => !e.includes("401") && !e.includes("ERR_NETWORK_CHANGED"))).toEqual([]);
});

test("FAQ, privacy policy and terms are public and linked from the home page", async ({ page }) => {
  await page.goto("/");
  await page.locator("#faq").getByRole("link", { name: "All questions →" }).click(); // from the FAQ section above the footer
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("FAQs");
  await page.getByText("Is it free?").click();
  // One answer in one place: the FAQ names no price of its own and links to the pricing page (25 December).
  const free = page.locator("details.faq", { hasText: "Is it free?" });
  await expect(free).toContainText("The beginning of every course is free");
  await expect(free.getByRole("link", { name: "pricing page" })).toHaveAttribute("href", "/pricing");
  await expect(free).not.toContainText("₹");
  // The API key of the Token Factory is not built yet: it says so wherever it is named.
  await page.getByText("What is the Token Factory?").click();
  await expect(page.locator("details.faq", { hasText: "What is the Token Factory?" })).toContainText("Coming soon.");
  await page.locator(".info-footer").getByRole("link", { name: "Privacy policy" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Privacy policy");
  await expect(page).toHaveTitle("Privacy policy · LabBox by Telusko");
  await page.goto("/login");
  // The login page has the light and dark switch too (owner, 25 November); it must not submit the form.
  const before = await page.evaluate(() => document.documentElement.dataset.theme);
  await page.locator(".auth-top").getByRole("button", { name: /^Switch to (light|dark) theme$/ }).click();
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", before ?? "");
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await page.locator(".auth-legal").getByRole("link", { name: "Terms of Service" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Terms of Service");
});

test("the AI courses' intro pages open for visitors; other courses ask them to log in", async ({ page }) => {
  // Owner, 27 November: the home page's AI rows open "the actual intro page where the skill map is", AI courses only.
  await page.goto("/courses/langchain");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("LangChain");
  await expect(page.getByRole("heading", { name: "Skill map" })).toBeVisible();
  await expect(page.locator(".course-syllabus")).toContainText("Sign up to open its first five scenes");
  await expect(page.locator(".course-go")).toHaveAttribute("href", "/login?signup=1&next=%2Fcourses%2Flangchain");
  await expect(page.locator(".course-syllabus a[href^='/labs/']")).toHaveCount(0); // no way into the lessons
  await expect(page.locator(".course-progress")).toHaveCount(0);
  await page.goto("/courses/python-basics");
  await expect(page).toHaveURL(/\/login\?next=%2Fcourses%2Fpython-basics/);
});

test("pricing: Pro with its prices and a buy section, Teams soon; linked from the home menu and the footer", async ({ page }) => {
  // Owner, 27 November: a pricing page; 1 December: Pro and Teams only; 9 December: paid from launch, Pro Rs 4,999
  // (6 months) or Rs 7,999 (12 months), GST included.
  await page.goto("/");
  await page.locator(".home-nav").getByRole("link", { name: "Pricing" }).click();
  await expect(page).toHaveURL(/\/pricing$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Pricing");
  await expect(page.locator(".plan")).toHaveCount(2);
  await expect(page.locator(".plan.is-now h2")).toHaveText("Pro");
  await expect(page.locator(".plan.is-now .plan-price")).toHaveText("₹4,999");
  await expect(page.locator(".plan.is-soon .plan-price")).toHaveText(["Coming soon"]);
  const buy = page.locator("#get-pro .prowall-plan");
  await expect(buy).toHaveCount(2);
  await expect(buy.first()).toContainText("₹4,999");
  await expect(buy.nth(1)).toContainText("₹7,999");
  await expect(page.locator("#get-pro").getByRole("link", { name: "Log in to get Pro" }).first()).toHaveAttribute("href", /\/login\?next=/);
  await expect(page.locator(".info-footer").getByRole("link", { name: "Pricing" })).toHaveAttribute("href", "/pricing");
  // What is free, in the words of what a learner really gets (the lines themselves: backend/tests/test_site_words.py).
  await expect(page.locator(".info-intro")).toContainText("The first five scenes of every course are free");
  await expect(page.locator("#get-pro").getByRole("link", { name: "What Pro includes" })).toHaveCount(0); // it led to this very page
});

test("the home page promises no API key today", async ({ page }) => {
  await page.goto("/");
  const tools = page.locator("#ai-tools");
  await expect(tools.getByRole("heading", { level: 2 })).toHaveText("AI in your editor. Coming soon: an API key of your own.");
  await expect(tools.locator(".ai2-col", { hasText: "Your own API key" }).locator(".soon-chip")).toHaveText("Coming soon");
});

test("when Jarvis cannot talk, his panel on the home page says why", async ({ page }) => {
  // On a good launch day the button did nothing for visitor 101 of the day (25 December). No real talk begins here.
  const reason = "Jarvis has met many visitors today. Sign up to talk with him in the labs.";
  let open = false; // known when the page loads, or only when a talk is asked for: the same words both times
  await page.route("**/api/jarvis/live/guest", (route) => route.fulfill({ json: { available: open, reason: open ? "" : reason, voice_limit_seconds: 120 } }));
  await page.route("**/api/jarvis/live/guest-ticket", (route) => route.fulfill({ status: 403, json: { detail: reason } }));
  for (open of [false, true]) {
    await page.goto("/");
    const jarvis = page.locator("#jarvis");
    await expect(page.locator(".jl-orb")).toBeVisible({ timeout: 30_000 });
    await jarvis.locator(".hj-talk").click();
    await expect(jarvis.locator(".hj-end strong")).toHaveText(reason, { timeout: 30_000 });
    await expect(jarvis.locator(".hj-end").getByRole("link", { name: /Sign up/ })).toHaveAttribute("href", "/login?signup=1");
  }
});

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("the newest line of Jarvis's sample talk is in sight, above the label", async ({ page }) => {
    await page.goto("/");
    const jarvis = page.locator("#jarvis");
    await jarvis.locator(".hj-panel").scrollIntoViewIfNeeded();
    await expect(jarvis.locator(".hj-line")).toHaveCount(4, { timeout: 30_000 });
    await page.waitForTimeout(600); // it has slid in
    const line = (await jarvis.locator(".hj-line").last().boundingBox())!, label = (await jarvis.locator(".hj-tap").boundingBox())!;
    expect(line.y + line.height).toBeLessThanOrEqual(label.y);
  });
});

test("coming soon is hidden for now: no section, no links, and its page goes home", async ({ page }) => {
  // Owner, 30 November: "remove the coming soon from prod" (SHOW_UPCOMING in components/Upcoming.tsx).
  await page.goto("/");
  await expect(page.locator("#soon")).toHaveCount(0);
  await expect(page.locator(".home-nav").getByRole("link", { name: "Coming soon" })).toHaveCount(0);
  await expect(page.locator(".home-footer").getByRole("link", { name: "Coming soon" })).toHaveCount(0);
  await page.goto("/coming-soon");
  await expect(page).toHaveURL(/\/$/);
});

test("the hero's poster screen: one course open, a click opens another, the open one opens its course", async ({ page }) => {
  // Owner, 30 November: a Netflix-style screen of course posters, names written vertically; 1 December: public-domain
  // prints, a title slip at the top right and a see-through note (logo and promise) at the foot, in the owner's order,
  // Forward Deployed Engineer held a little longer. Now the hero for everyone.
  await page.goto("/");
  await expect(page.locator(".uh-hero.is-screen")).toBeVisible();
  await expect(page.locator(".uh-for")).toHaveText("Only for serious upskillers");
  const screen = page.getByRole("region", { name: "LabBox AI labs" });
  await expect(screen.locator(".uh-poster")).toHaveCount(10);
  await expect(screen.getByRole("button", { name: "Show LangGraph" })).toHaveCount(0);
  const open = screen.locator(".uh-poster.is-open");
  await expect(open.locator(".uh-cart2")).toHaveText("Forward Deployed Engineer");
  await expect(open.locator(".uh-slip")).toContainText("Ship AI inside a real company");
  expect(await open.locator("img").first().getAttribute("src")).toBe("/ukiyo/hero-new/forward-deployed-engineer.webp");
  await page.mouse.move(5, 5);
  await expect(open.locator(".uh-cart2")).toHaveText("Agent security", { timeout: 6000 }); // it moves on by itself, in the owner's order
  await screen.hover();
  await screen.getByRole("button", { name: "Show Coding agents on a real machine" }).click();
  await expect(open.locator(".uh-cart2")).toHaveText("Coding agents");
  await expect(open.locator(".uh-slip-soon")).toHaveText("Coming soon"); // not built yet: said in the note
  expect(await open.evaluate((e) => e.tagName)).toBe("DIV"); // coming soon: nothing to open yet
  await screen.getByRole("button", { name: "Show Spring AI" }).click();
  await open.click();
  await expect(page).toHaveURL(/\/courses\/spring-ai$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBe(0);
});

test("the poster screen is the hero for everyone; the editorial cards stay reachable with ?hero=cards", async ({ page }) => {
  // Owner, 30 November: two heroes, 70 to 30; 1 December: the poster screen for everyone.
  await page.goto("/?hero=cards");
  const cards = page.getByRole("region", { name: "LabBox AI courses" });
  await expect(cards.locator(".uh-rcard.is-front strong")).toHaveText("Forward Deployed Engineer");
  await expect(page.locator(".uh-hero.is-strip .uh-cta")).toBeVisible();
  await page.goto("/"); // no forced choice: every fresh pick is the poster screen
  await expect(page.locator(".uh-hero.is-screen")).toBeVisible();
  const share = await page.evaluate(async () => {
    const { pickHeroVariant } = await import("/src/heroVariant.ts");
    let cards = 0;
    for (let i = 0; i < 500; i++) { localStorage.removeItem("labbox.heroVariant2"); if (pickHeroVariant() === "cards") cards++; }
    return cards;
  });
  expect(share).toBe(0);
});
