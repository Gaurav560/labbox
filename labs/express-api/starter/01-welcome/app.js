// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
const express = require("express");
const { apiaries, hives } = require("./data");

const app = express();

app.get("/", (req, res) => {
  res.send("Hivelog is running. Try /health and /apiaries");
});

// TODO (task first_run): add a route for GET /health that answers with JSON: { status: "ok", hives: <how many hives> }.
//   Copy the shape of the route above, and use res.json(...) instead of res.send(...).

// TODO (task hello_route): add a route for GET /apiaries that answers with the whole apiaries array, as JSON.

module.exports = app;
