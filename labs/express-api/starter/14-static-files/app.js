// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
// app.js only puts the pieces together: middleware first, then one router per resource.
const express = require("express");
const pool = require("./db");
const logger = require("./middleware/logger");
const requireJson = require("./middleware/requireJson");
const apiariesRouter = require("./routes/apiaries");
const hivesRouter = require("./routes/hives");
const inspectionsRouter = require("./routes/inspections");
const harvestsRouter = require("./routes/harvests");

const app = express();

app.use(logger);
app.use(requireJson);
app.use(express.json());

app.get("/", (req, res) => {
  res.send("Hivelog is running. Try /health, /apiaries and /hives");
});

// TODO (task serve_static): serve the files in public/ with express.static, so GET / gives public/index.html (the
//   dashboard) and GET /style.css gives the style sheet. Use an absolute folder, path.join(__dirname, "public"), put
//   it right after app.use(logger), and remove the GET / route above: index.html takes its place.

app.get("/health", async (req, res) => {
  const { rows } = await pool.query("SELECT count(*)::int AS hives FROM hives");
  res.json({ status: "ok", hives: rows[0].hives });
});

app.use("/apiaries", apiariesRouter);
app.use("/hives", hivesRouter);
app.use("/inspections", inspectionsRouter);
app.use("/harvests", harvestsRouter);

// No route answered: a JSON 404 instead of Express's HTML page.
app.use((req, res) => {
  res.status(404).json({ error: `no route for ${req.method} ${req.path}` });
});

// Every error ends here: thrown in a route, a rejected promise, or bad JSON from express.json().
// Four arguments tell Express this is an error handler.
app.use((err, req, res, next) => {
  if (err.type === "entity.parse.failed") {
    return res.status(400).json({ error: "the body is not valid JSON" });
  }
  const status = err.status >= 400 && err.status < 500 ? err.status : 500;
  if (status === 500) {
    console.error(err); // the whole story, for us, in the server's log
    return res.status(500).json({ error: "something went wrong on our side" });
  }
  res.status(status).json({ error: err.message });
});

module.exports = app;
