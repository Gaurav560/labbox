// Every route under /hives. app.js mounts this router with app.use("/hives", hivesRouter).
const express = require("express");
const { apiaries, hives } = require("../data");
const { HiveInput, HiveQuery, details } = require("../schemas");

const router = express.Router();

// TODO (task validate_query): a query that breaks a rule of HiveQuery (schemas.js) gets 400 with
//   {"error":"invalid query","details":[...]}. Every other query filters as before, with the checked values.
router.get("/", (req, res) => {
  const { status, species, apiaryId } = req.query;
  let result = hives;
  if (status) result = result.filter((h) => h.status === status);
  if (species) result = result.filter((h) => h.species === species);
  if (apiaryId) result = result.filter((h) => h.apiaryId === Number(apiaryId));
  res.json(result);
});

router.get("/:id", (req, res) => {
  const hive = hives.find((h) => h.id === Number(req.params.id));
  if (!hive) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.json(hive);
});

// TODO (task validate_hive): a body that breaks a rule of HiveInput (schemas.js) gets 400 with
//   {"error":"invalid hive","details":[...]}. The new hive is built from the checked value only, and an apiary that
//   does not exist still gets a 400.
router.post("/", (req, res) => {
  const { name, apiaryId, species = "Apis cerana", frames = 0 } = req.body ?? {};
  if (!name || !apiaries.some((a) => a.id === apiaryId)) {
    return res.status(400).json({ error: "name and the id of a real apiary are required" });
  }
  const hive = { id: Math.max(...hives.map((h) => h.id)) + 1, apiaryId, name, species, frames, status: "new" };
  hives.push(hive);
  res.status(201).location(`/hives/${hive.id}`).json(hive);
});

router.delete("/:id", (req, res) => {
  const index = hives.findIndex((h) => h.id === Number(req.params.id));
  if (index === -1) {
    return res.status(404).json({ error: "hive not found" });
  }
  hives.splice(index, 1);
  res.status(204).end();
});

module.exports = router;
