// Tests for who may change hives. Run them with  npm test.
const { authAs } = require("./helpers"); // first: it points the app at the test database
const { test } = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");
const app = require("../app");

test("POST /hives without a token is 401", async () => {
  const res = await request(app).post("/hives").send({ name: "MR-04", apiaryId: 1 });
  assert.equal(res.status, 401);
});

test("POST /apiaries without a token is 401", async () => {
  const res = await request(app).post("/apiaries").send({ name: "Hiker was here", village: "Nowhere" });
  assert.equal(res.status, 401);
});

// TODO (task test_errors): add three tests. authAs("keeper") gives the Authorization header of a signed-in keeper:
//   POST /hives as a keeper answers 201 (name the hive MR-05, so it does not clash);
//   POST /hives as a keeper with frames: 12 answers 400;
//   DELETE /hives/1 as a keeper answers 403 (only admins may delete).
