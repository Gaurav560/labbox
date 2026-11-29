// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
const express = require("express");
const { apiaries, hives } = require("./data");

const app = express();
app.use(express.json()); // reads JSON request bodies into req.body (chapter 5 explains it)

app.get("/", (req, res) => {
  res.send("Hivelog is running. Try /health, /apiaries and /hives");
});

app.get("/health", (req, res) => {
  res.json({ status: "ok", hives: hives.length });
});

app.get("/apiaries", (req, res) => {
  res.json(apiaries);
});

// TODO (task read_query): filter the list with the query string. GET /hives?status=weak keeps the weak hives,
//   ?species=Apis%20mellifera keeps that species, ?apiaryId=1 keeps one apiary's hives (req.query values are text),
//   and the filters combine. With no query, every hive comes back.
app.get("/hives", (req, res) => {
  res.json(hives);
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

// TODO (task set_status): DELETE /hives/:id removes the hive and answers 204 No Content (no body at all).
//   A hive that does not exist answers 404 with {"error":"hive not found"}.

module.exports = app;
