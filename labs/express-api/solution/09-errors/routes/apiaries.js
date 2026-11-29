// Every route under /apiaries. app.js mounts this router with app.use("/apiaries", apiariesRouter),
// so the paths here are written without the /apiaries prefix.
const express = require("express");
const { apiaries, hives, loadInspections } = require("../data");

const router = express.Router();

router.get("/", (req, res) => {
  res.json(apiaries);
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
