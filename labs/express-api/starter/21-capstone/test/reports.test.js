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

// TODO (task report_tests): two more tests.
//   1. Without a token, GET /reports/season?year=2026 answers 401.
//   2. As a keeper, ?year=2026 gives the whole report: compare res.body with assert.deepEqual, every apiary (Tapola
//      Lakeside too, with 0) and every number. test/data.sql holds the harvests the numbers come from.
