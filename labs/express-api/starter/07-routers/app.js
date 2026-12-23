// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
const express = require("express");
const { apiaries, hives } = require("./data");
const logger = require("./middleware/logger");
const requireJson = require("./middleware/requireJson");
const apiariesRouter = require("./routes/apiaries");

const app = express();

app.use(logger);
app.use(requireJson);
app.use(express.json());

app.get("/", (req, res) => {
  res.send("Hivelog is running. Try /health, /apiaries and /hives");
});

app.get("/health", (req, res) => {
  res.json({ status: "ok", hives: hives.length });
});

app.use("/apiaries", apiariesRouter);

// TODO (task mount_router): mount the router of routes/hives.js here, at /hives, as the line above does for the apiaries.
//   The four hive routes below move into that router (task hives_router): none of them stays in this file.
app.get("/hives", (req, res) => {
  const { status, species, apiaryId } = req.query;
  let result = hives;
  if (status) result = result.filter((h) => h.status === status);
  if (species) result = result.filter((h) => h.species === species);
  if (apiaryId) result = result.filter((h) => h.apiaryId === Number(apiaryId));
  res.json(result);
});

app.get("/hives/:id", (req, res) => {
  const id = Number(req.params.id);
  const hive = hives.find((h) => h.id === id);
  if (!hive) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.json(hive);
});

app.post("/hives", (req, res) => {
  const { name, apiaryId, species = "Apis cerana", frames = 0 } = req.body ?? {};
  if (!name || !apiaries.some((a) => a.id === apiaryId)) {
    return res.status(400).json({ error: "name and the id of a real apiary are required" });
  }
  const hive = { id: Math.max(...hives.map((h) => h.id)) + 1, apiaryId, name, species, frames, status: "new" };
  hives.push(hive);
  res.status(201).location(`/hives/${hive.id}`).json(hive);
});

app.delete("/hives/:id", (req, res) => {
  const index = hives.findIndex((h) => h.id === Number(req.params.id));
  if (index === -1) {
    return res.status(404).json({ error: "hive not found" });
  }
  hives.splice(index, 1);
  res.status(204).end();
});

module.exports = app;
