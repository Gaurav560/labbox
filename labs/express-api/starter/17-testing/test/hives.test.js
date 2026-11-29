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

// TODO (task test_routes): add three tests, like the one above:
//   GET /hives/3 answers 200 with hive MR-03 (check its name and its status, weak);
//   GET /hives/99 answers 404 with {"error":"hive not found"};
//   GET /hives?status=weak answers exactly the hives MR-03 and TL-02, in that order.
