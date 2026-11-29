// Every route under /apiaries. app.js mounts this router with app.use("/apiaries", apiariesRouter),
// so the paths here are written without the /apiaries prefix.
const express = require("express");
const { apiaries, hives } = require("../data");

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

// TODO (task mount_router): GET /apiaries/:id/hives answers the hives of one apiary (404 with
//   {"error":"apiary not found"} when there is no such apiary). Write it here, as a route of this router.

module.exports = router;
