/* Signing a test account in (owner, 27 November: the login page has only Google and GitHub, which cannot run in a
   test). Accounts are made through the API (PASSWORD_LOGIN is on for development only), and the login token goes where
   the app keeps it. A new account then lands where a real new learner would: onboarding. */
import type { APIRequestContext, Page } from "@playwright/test";

/** The login of this browser: the HttpOnly cookie (owner, 5 December), which a test can read through its browser
 * context though the page cannot. Tests use it for API calls with an Authorization header. */
export async function loginToken(page: Page): Promise<string> {
  const c = (await page.context().cookies()).find((k) => k.name === "labbox_session" || k.name === "__Host-labbox_session");
  return c?.value ?? "";
}

export async function signIn(page: Page, username: string, opts: { first?: boolean } = {}): Promise<string> {
  const path = opts.first ? "/api/auth/signup" : "/api/auth/login";
  const r = await page.request.post(path, { data: { username, password: "secret123" } });
  if (!r.ok()) throw new Error(`${path} failed: ${r.status()} ${await r.text()}`);
  const { token } = (await r.json()) as { token: string };
  await page.goto("/login");
  await page.evaluate((t) => localStorage.setItem("labbox.token", t), token);
  await page.goto("/labs");
  return token;
}

/** Jarvis off for a test account (owner, 29 November): an admin or Pro account would otherwise be greeted on sign-in,
 * a real, paid call, and his panel would cover the corner of the page the test clicks in. */
export async function quietJarvis(page: Page, token: string): Promise<void> {
  await page.request.put("/api/jarvis/settings", { headers: { Authorization: `Bearer ${token}` }, data: { mode: "off" } });
}

/** Jarvis asks a new learner once how to address them (owner, 2 December), in a card over the page's lower corner. Tests
 * that are not about that question answer it "Not now" first, so the card cannot cover what they click. */
export async function skipAddressQuestion(request: APIRequestContext, token: string): Promise<void> {
  await request.put("/api/jarvis/live/preferences", { headers: { Authorization: `Bearer ${token}` }, data: { address_asked: true } });
}
