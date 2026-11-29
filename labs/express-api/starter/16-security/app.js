// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
// app.js only puts the pieces together: middleware first, then one router per resource.
const path = require("node:path");
const express = require("express");
const pool = require("./db");
const logger = require("./middleware/logger");
const requireJson = require("./middleware/requireJson");
const apiariesRouter = require("./routes/apiaries");
const hivesRouter = require("./routes/hives");
const inspectionsRouter = require("./routes/inspections");
const harvestsRouter = require("./routes/harvests");
const loginRouter = require("./routes/login");

const app = express();

app.use(logger);
// TODO (task helmet_cors): add helmet() for the safety headers (it also removes X-Powered-By), and cors() so that
//   browsers may call Hivelog from https://office.hivelog.example and from no other site. helmet's
//   Content-Security-Policy refuses scripts written inside a page: move the <script> of public/index.html into its
//   own file, public/dashboard.js, and load it with <script src="dashboard.js"></script>.
// Files in public/ are sent as they are: GET / gives public/index.html, GET /style.css gives public/style.css.
app.use(express.static(path.join(__dirname, "public")));
app.use(requireJson);
app.use(express.json());


app.get("/health", async (req, res) => {
  const { rows } = await pool.query("SELECT count(*)::int AS hives FROM hives");
  res.json({ status: "ok", hives: rows[0].hives });
});

// TODO (task rate_limit): put a rate limit in front of the login router: at most 5 attempts per 15 minutes from one
//   address (express-rate-limit: windowMs, limit, standardHeaders: "draft-8", legacyHeaders: false), answering
//   429 with {"error":"too many login attempts, try again in 15 minutes"}.
app.use("/login", loginRouter);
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
