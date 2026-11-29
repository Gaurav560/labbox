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

test("GET /reports/season needs a signed-in keeper", async () => {
  const res = await request(app).get("/reports/season?year=2026");
  assert.equal(res.status, 401);
});

test("GET /reports/season gives every apiary of 2026, the best first", async () => {
  const res = await request(app).get("/reports/season?year=2026").set(authAs("keeper"));
  assert.equal(res.status, 200);
  assert.deepEqual(res.body, {
    year: 2026,
    apiaries: [
      { apiary: "Bhilar Orchard", village: "Bhilar", hives: 2, harvests: 3, kg: 29.75 },
      { apiary: "Manghar Ridge", village: "Manghar", hives: 3, harvests: 4, kg: 23.75 },
      { apiary: "Tapola Lakeside", village: "Tapola", hives: 2, harvests: 0, kg: 0 },
    ],
    totalKg: 53.5,
  });
});
