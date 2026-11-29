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

app.get("/hives", (req, res) => {
  res.json(hives);
});

// TODO (task get_order): GET /hives/:id answers one hive as JSON. req.params.id is text, so turn it into a number
//   first. When no hive has that id, answer 404 with {"error":"hive not found"}.

// TODO (task create_order): POST /hives creates a hive from the JSON body: name and apiaryId are required, and
//   apiaryId must be a real apiary (otherwise 400 with an "error"). species defaults to "Apis cerana", frames to 0,
//   status is "new", and the id is one more than the highest id so far. Answer 201, with a Location header
//   /hives/<new id>, and the new hive as JSON.

module.exports = app;
