// Tests for reading hives. Run them with  npm test  (Hivelog does not need to be running).
require("./helpers"); // first: it points the app at the test database
const { test } = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");
const app = require("../app");

test("GET /health counts the hives", async () => {
  const res = await request(app).get("/health");
  assert.equal(res.status, 200);
  assert.deepEqual(res.body, { status: "ok", hives: 7 });
});

test("GET /hives/:id gives one hive", async () => {
  const res = await request(app).get("/hives/3");
  assert.equal(res.status, 200);
  assert.equal(res.body.name, "MR-03");
  assert.equal(res.body.status, "weak");
});

test("GET /hives/:id answers 404 for a hive that does not exist", async () => {
  const res = await request(app).get("/hives/99");
  assert.equal(res.status, 404);
  assert.deepEqual(res.body, { error: "hive not found" });
});

test("GET /hives?status=weak keeps only the weak hives", async () => {
  const res = await request(app).get("/hives?status=weak");
  assert.equal(res.status, 200);
  assert.deepEqual(res.body.map((h) => h.name), ["MR-03", "TL-02"]);
});
