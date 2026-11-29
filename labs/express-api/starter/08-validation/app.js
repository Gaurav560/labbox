// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
// app.js only puts the pieces together: middleware first, then one router per resource.
const express = require("express");
const { hives } = require("./data");
const logger = require("./middleware/logger");
const requireJson = require("./middleware/requireJson");
const apiariesRouter = require("./routes/apiaries");
const hivesRouter = require("./routes/hives");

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
app.use("/hives", hivesRouter);

module.exports = app;
