// Tests for the season report. Run them with  npm test  (Hivelog does not need to be running).
require("./helpers"); // first: it points the app at the test database
const { test } = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");
const app = require("../app");
const { authAs } = require("./helpers");

test("GET /reports/season refuses a year that is not a number", async () => {
  const res = await request(app).get("/reports/season?year=abc").set(authAs("keeper"));
  assert.equal(res.status, 400);
});

// TODO (task report_tests): two more tests: one for a stranger without a token, and one that compares the whole report of
//   2026, every apiary and every number, with what you worked out by hand.
