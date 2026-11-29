// Every route under /hives. The SQL lives in repos/hives.js; routes check input and choose status codes.
const express = require("express");
const hives = require("../repos/hives");
const { HiveInput, HiveQuery, details, idFrom } = require("../schemas");
const { requireAuth, requireRole } = require("../auth/middleware");

const router = express.Router();

router.get("/", async (req, res) => {
  const parsed = HiveQuery.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid query", details: details(parsed.error) });
  }
  res.json(await hives.list(parsed.data));
});

router.get("/:id", async (req, res) => {
  const id = idFrom(req.params.id);
  const hive = id ? await hives.findById(id) : null;
  if (!hive) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.json(hive);
});

// Reading is open to everyone; adding a hive needs a signed-in keeper; deleting one needs an admin.
router.post("/", requireAuth, async (req, res) => {
  const parsed = HiveInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid hive", details: details(parsed.error) });
  }
  try {
    const hive = await hives.create(parsed.data);
    res.status(201).location(`/hives/${hive.id}`).json(hive);
  } catch (err) {
    if (err.code === "23503") {
      return res.status(400).json({ error: "invalid hive", details: [{ path: "apiaryId", message: `there is no apiary ${parsed.data.apiaryId}` }] });
    }
    if (err.code === "23505") {
      return res.status(409).json({ error: `a hive called ${parsed.data.name} already exists` });
    }
    throw err;
  }
});

router.delete("/:id", requireAuth, requireRole("admin"), async (req, res) => {
  const id = idFrom(req.params.id);
  if (!id || !(await hives.remove(id))) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.status(204).end();
});

module.exports = router;
