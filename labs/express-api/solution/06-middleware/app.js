// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
const express = require("express");
const { apiaries, hives } = require("./data");

const app = express();

// Logs one line per request when its response has been sent: "GET /hives 200 1.3ms".
app.use((req, res, next) => {
  const start = performance.now();
  res.on("finish", () => {
    const ms = (performance.now() - start).toFixed(1);
    console.log(`${req.method} ${req.originalUrl} ${res.statusCode} ${ms}ms`);
  });
  next();
});

// A POST, PUT or PATCH must send JSON; anything else gets 415 before it reaches a route.
function requireJson(req, res, next) {
  if (["POST", "PUT", "PATCH"].includes(req.method) && !req.is("application/json")) {
    return res.status(415).json({ error: "send the body as JSON, with Content-Type: application/json" });
  }
  next();
}
app.use(requireJson);

app.use(express.json()); // reads JSON request bodies into req.body

app.get("/", (req, res) => {
  res.send("Hivelog is running. Try /health, /apiaries and /hives");
});

app.get("/health", (req, res) => {
  res.json({ status: "ok", hives: hives.length });
});

app.get("/apiaries", (req, res) => {
  res.json(apiaries);
});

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
