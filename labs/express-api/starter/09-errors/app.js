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

// TODO (task not_found): after the routers, a middleware that answers every request no route answered:
//   404 with {"error":"no route for <METHOD> <path>"}, for example {"error":"no route for GET /queens"}.

// TODO (task error_handler): the last middleware, an error handler (four arguments: err, req, res, next).
//   Bad JSON (err.type === "entity.parse.failed") gets 400 {"error":"the body is not valid JSON"}. An error with a
//   4xx err.status gets that status and {"error": err.message}. Anything else: log it with console.error(err) and
//   answer 500 {"error":"something went wrong on our side"}, never the error's own message.

module.exports = app;
