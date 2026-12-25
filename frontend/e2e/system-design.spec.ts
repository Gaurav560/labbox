/* Phase G: a system design lab's design review step. Written answers go to the grader, and the step shows a score and feedback
 * per rubric point, or says that it could not grade. The grader is a paid model, so its answer is fixed here (the grading itself
 * is tested in backend/tests/test_design.py). Read mode: a design review needs no machine. */
import { expect, test, type Page } from "@playwright/test";

const LAB = "rate-limiter", CHAPTER = "02-global-limit";
const ANSWERS = [
  "I would fail open: let requests through while Redis is down, so users are not blocked, with a short timeout.",
  "Each server kept its own count in memory, so two servers allowed twice the limit.",
  "Yes, 10 at the end of one second and 10 at the start of the next. A sliding window or token bucket fixes it.",
];
let login = ""; // one account for the tests of this file

/** The design review of the chapter, its boxes, and the grade that the tests give. */
async function openReview(page: Page) {
  login ||= (await (await page.request.post("/api/auth/signup", { data: { username: `sd${Date.now() % 1_000_000_000}`, password: "secret123" } })).json()).token;
  const headers = { Authorization: `Bearer ${login}` };
  await page.request.put("/api/jarvis/live/preferences", { headers, data: { address_asked: true } });
  await page.addInitScript((t) => { localStorage.setItem("labbox.token", t); localStorage.setItem("labbox.mode", JSON.stringify("read")); }, login);
  const { steps } = await (await page.request.get(`/api/labs/${LAB}/chapters/${CHAPTER}`, { headers })).json();
  const at = steps.findIndex((s: { type: string }) => s.type === "design");
  const questions: { id: string }[] = steps[at].questions;
  const result = { score: 8, max: 10, created_at: "2026-12-25T10:00:00", questions: questions.map((q, i) => ({ id: q.id, score: i ? 3 : 2, max: i ? 3 : 4,
    criteria: [{ id: "why", score: i ? 3 : 2, max: i ? 3 : 4, feedback: `Feedback for question ${i + 1}.` }] })) };
  await page.goto(`/labs/${LAB}?chapter=${CHAPTER}&step=${at}`);
  await expect(page.locator(".step-kind")).toHaveText("Design review", { timeout: 30_000 });
  await expect(page.locator(".design-q")).toHaveCount(3);
  return { at, questions, result, box: (n: number) => page.getByLabel(`Answer to question ${n}`) };
}

test("design review: the answers stay when the learner looks one scene back; then feedback, scores, and the last attempt after a reload", async ({ page }) => {
  const { at, questions, result, box } = await openReview(page);
  const send = page.getByRole("button", { name: "Get feedback" });
  await expect(send).toBeDisabled(); // nothing written yet
  for (const [i, text] of ANSWERS.entries()) await box(i + 1).fill(text);

  await page.getByRole("button", { name: "← Back" }).click(); // the lesson that the questions are about
  await expect(page.locator(".design-q")).toHaveCount(0);
  await page.getByRole("button", { name: "Continue →" }).click();
  for (const [i, text] of ANSWERS.entries()) await expect(box(i + 1)).toHaveValue(text);

  let asked: { step: number; answers: Record<string, string> } | undefined;
  await page.route("**/design", (r) => { asked = r.request().postDataJSON(); return r.fulfill({ json: result }); });
  await send.click();
  await expect(page.locator(".design-score")).toContainText("8 / 10");
  expect(asked).toEqual({ step: at, answers: Object.fromEntries(questions.map((q, i) => [q.id, ANSWERS[i]])) });
  await expect(page.locator(".design-pts")).toHaveText(["2/4", "3/3", "3/3"]);
  await expect(page.locator(".design-feedback li").first()).toContainText("Feedback for question 1.");
  await expect(box(2)).toHaveValue(ANSWERS[1]);

  // After a reload the last attempt comes from the server, and not from what this browser kept until it was graded.
  await page.route(`**/chapters/${CHAPTER}/progress`, async (r) => {
    if (r.request().method() !== "GET") return r.continue();
    const answer = await r.fetch();
    const answers = Object.fromEntries(questions.map((q, i) => [q.id, `${ANSWERS[i]} (as the server has it)`]));
    return r.fulfill({ response: answer, json: { ...(await answer.json()), designs: { [at]: { answers, result } } } });
  });
  await page.reload();
  await expect(page.locator(".design-score")).toContainText("8 / 10", { timeout: 30_000 });
  await expect(box(2)).toHaveValue(/own count in memory.*as the server has it/);
});

test("design review: when it cannot be graded the page says so, and the answers are still there, also after a reload", async ({ page }) => {
  const { box } = await openReview(page);
  for (const [i, text] of ANSWERS.entries()) await box(i + 1).fill(text);
  await page.route("**/design", (r) => r.fulfill({ status: 503, json: { detail: "Could not grade your answers right now. Try again in a minute." } }));
  await page.getByRole("button", { name: "Get feedback" }).click();
  await expect(page.locator(".design-error")).toHaveText("Could not grade your answers right now. Try again in a minute.");
  await expect(page.locator(".design-score")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Get feedback" })).toBeEnabled(); // to try again
  for (const [i, text] of ANSWERS.entries()) await expect(box(i + 1)).toHaveValue(text);
  await page.reload();
  for (const [i, text] of ANSWERS.entries()) await expect(box(i + 1)).toHaveValue(text, { timeout: 30_000 });
});
