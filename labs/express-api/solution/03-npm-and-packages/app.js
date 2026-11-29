// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
const express = require("express");
const { apiaries, hives } = require("./data");

const app = express();

app.get("/", (req, res) => {
  res.send("Hivelog is running. Try /health and /apiaries");
});

app.get("/health", (req, res) => {
  res.json({ status: "ok", hives: hives.length });
});

app.get("/apiaries", (req, res) => {
  res.json(apiaries);
});

module.exports = app;
