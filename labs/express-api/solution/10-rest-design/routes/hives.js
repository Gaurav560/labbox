// Every route under /hives. app.js mounts this router with app.use("/hives", hivesRouter).
const express = require("express");
const { apiaries, hives } = require("../data");
const { HiveInput, HiveUpdate, HivePatch, HiveQuery, details } = require("../schemas");

const router = express.Router();

router.get("/", (req, res) => {
  const parsed = HiveQuery.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid query", details: details(parsed.error) });
  }
  const { status, species, apiaryId } = parsed.data;
  let result = hives;
  if (status) result = result.filter((h) => h.status === status);
  if (species) result = result.filter((h) => h.species === species);
  if (apiaryId) result = result.filter((h) => h.apiaryId === apiaryId);
  res.json(result);
});

router.get("/:id", (req, res) => {
  const hive = hives.find((h) => h.id === Number(req.params.id));
  if (!hive) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.json(hive);
});

router.post("/", (req, res) => {
  const parsed = HiveInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid hive", details: details(parsed.error) });
  }
  const { name, apiaryId, species, frames } = parsed.data;
  if (!apiaries.some((a) => a.id === apiaryId)) {
    return res.status(400).json({ error: "invalid hive", details: [{ path: "apiaryId", message: `there is no apiary ${apiaryId}` }] });
  }
  const hive = { id: Math.max(...hives.map((h) => h.id)) + 1, apiaryId, name, species, frames, status: "new" };
  hives.push(hive);
  res.status(201).location(`/hives/${hive.id}`).json(hive);
});

// Changing a hive: the same work for both methods, only the schema differs.
function change(schema, req, res) {
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid hive", details: details(parsed.error) });
  }
  const hive = hives.find((h) => h.id === Number(req.params.id));
  if (!hive) {
    return res.status(404).json({ error: "hive not found" });
  }
  Object.assign(hive, parsed.data); // copies every field of the checked body onto the hive, and leaves the others
  res.json(hive);
}

router.put("/:id", (req, res) => change(HiveUpdate, req, res));
router.patch("/:id", (req, res) => change(HivePatch, req, res));

router.delete("/:id", (req, res) => {
  const index = hives.findIndex((h) => h.id === Number(req.params.id));
  if (index === -1) {
    return res.status(404).json({ error: "hive not found" });
  }
  hives.splice(index, 1);
  res.status(204).end();
});

module.exports = router;
