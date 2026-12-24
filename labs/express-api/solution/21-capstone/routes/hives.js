// Every route under /hives. The SQL lives in repos/hives.js; routes check input and choose status codes.
const express = require("express");
const hives = require("../repos/hives");
const { HiveInput, HiveUpdate, HivePatch, HiveQuery, details, idFrom } = require("../schemas");
const { requireAuth, requireRole } = require("../auth/middleware");
const { ownApiary, ownHive } = require("../auth/ownership");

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

// Reading is open to everyone; adding and changing a hive need the keeper of its apiary; deleting one needs an admin.
router.post("/", requireAuth, ownApiary((req) => req.body?.apiaryId), async (req, res) => {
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

// Changing a hive: PUT sends all four fields, PATCH only the ones that change.
async function change(schema, req, res) {
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid hive", details: details(parsed.error) });
  }
  const id = idFrom(req.params.id);
  try {
    const hive = id ? await hives.update(id, parsed.data) : null;
    if (!hive) {
      return res.status(404).json({ error: "hive not found" });
    }
    res.json(hive);
  } catch (err) {
    if (err.code === "23505") {
      return res.status(409).json({ error: `a hive called ${parsed.data.name} already exists` });
    }
    throw err;
  }
}

router.put("/:id", requireAuth, ownHive((req) => req.params.id), (req, res) => change(HiveUpdate, req, res));
router.patch("/:id", requireAuth, ownHive((req) => req.params.id), (req, res) => change(HivePatch, req, res));

router.delete("/:id", requireAuth, requireRole("admin"), async (req, res) => {
  const id = idFrom(req.params.id);
  if (!id || !(await hives.remove(id))) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.status(204).end();
});

module.exports = router;
