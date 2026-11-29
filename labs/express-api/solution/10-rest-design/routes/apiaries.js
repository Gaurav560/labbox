// Every route under /apiaries. app.js mounts this router with app.use("/apiaries", apiariesRouter),
// so the paths here are written without the /apiaries prefix.
const express = require("express");
const { z } = require("zod");
const { apiaries, hives, loadInspections } = require("../data");
const { details } = require("../schemas");

const ApiaryInput = z.object({
  name: z.string().trim().min(3).max(40),
  village: z.string().trim().min(2).max(40),
});

const router = express.Router();

router.get("/", (req, res) => {
  res.json(apiaries);
});

router.post("/", (req, res) => {
  const parsed = ApiaryInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid apiary", details: details(parsed.error) });
  }
  const { name, village } = parsed.data;
  if (apiaries.some((a) => a.name.toLowerCase() === name.toLowerCase())) {
    return res.status(409).json({ error: `an apiary called ${name} already exists` });
  }
  const apiary = { id: Math.max(...apiaries.map((a) => a.id)) + 1, name, village };
  apiaries.push(apiary);
  res.status(201).location(`/apiaries/${apiary.id}`).json(apiary);
});

router.get("/:id", (req, res) => {
  const apiary = apiaries.find((a) => a.id === Number(req.params.id));
  if (!apiary) {
    return res.status(404).json({ error: "apiary not found" });
  }
  res.json(apiary);
});

router.get("/:id/hives", (req, res) => {
  const id = Number(req.params.id);
  if (!apiaries.some((a) => a.id === id)) {
    return res.status(404).json({ error: "apiary not found" });
  }
  res.json(hives.filter((h) => h.apiaryId === id));
});

router.get("/:id/inspections", async (req, res) => {
  const id = Number(req.params.id);
  if (!apiaries.some((a) => a.id === id)) {
    return res.status(404).json({ error: "apiary not found" });
  }
  const found = await loadInspections(id);
  res.json(found);
});

module.exports = router;
