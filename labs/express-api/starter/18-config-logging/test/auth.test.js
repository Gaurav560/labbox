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

test("POST /hives as a keeper is 201", async () => {
  const res = await request(app).post("/hives").set(authAs("keeper")).send({ name: "MR-05", apiaryId: 1 });
  assert.equal(res.status, 201);
  assert.equal(res.body.name, "MR-05");
});

test("POST /hives with 12 frames is 400", async () => {
  const res = await request(app).post("/hives").set(authAs("keeper")).send({ name: "MR-06", apiaryId: 1, frames: 12 });
  assert.equal(res.status, 400);
});

test("DELETE /hives/:id as a keeper is 403", async () => {
  const res = await request(app).delete("/hives/1").set(authAs("keeper"));
  assert.equal(res.status, 403);
});
