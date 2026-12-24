// Hivelog: the hive records API of a beekeepers' cooperative near Mahabaleshwar.
// app.js only puts the pieces together: middleware first, then one router per resource.
const path = require("node:path");
const express = require("express");
const helmet = require("helmet");
const cors = require("cors");
const { rateLimit } = require("express-rate-limit");
const pool = require("./db");
const logger = require("./middleware/logger");
const requireJson = require("./middleware/requireJson");
const apiariesRouter = require("./routes/apiaries");
const hivesRouter = require("./routes/hives");
const inspectionsRouter = require("./routes/inspections");
const harvestsRouter = require("./routes/harvests");
const loginRouter = require("./routes/login");
const reportsRouter = require("./routes/reports");

const app = express();

app.use(logger);
// Safety headers on every response, and no X-Powered-By.
app.use(helmet());
// Browsers may call the API from the cooperative's office site, and from nowhere else.
app.use(cors({ origin: "https://office.hivelog.example" }));
// Files in public/ are sent as they are: GET / gives public/index.html, GET /style.css gives public/style.css.
app.use(express.static(path.join(__dirname, "public")));
app.use(requireJson);
app.use(express.json());


app.get("/health", async (req, res) => {
  const { rows } = await pool.query("SELECT count(*)::int AS hives FROM hives");
  res.json({ status: "ok", hives: rows[0].hives });
});

// Liveness: the process is running and answering. Never touches the database.
app.get("/healthz", (req, res) => {
  res.json({ status: "alive" });
});

// Readiness: Hivelog can do real work, so it may be sent traffic. 503 while the database is unreachable.
app.get("/readyz", async (req, res) => {
  try {
    await pool.query("SELECT 1");
    res.json({ ready: true });
  } catch (err) {
    req.log.warn({ err: err.message }, "not ready");
    res.status(503).json({ ready: false });
  }
});

// At most 5 login attempts per 15 minutes from one address: a script gets 480 guesses a day, not millions.
const loginLimit = rateLimit({
  windowMs: 15 * 60 * 1000,
  limit: 5,
  standardHeaders: "draft-8",
  legacyHeaders: false,
  message: { error: "too many login attempts, try again in 15 minutes" },
});
app.use("/login", loginLimit, loginRouter);
app.use("/apiaries", apiariesRouter);
app.use("/hives", hivesRouter);
app.use("/reports", reportsRouter);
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
    req.log.error({ err }, "request failed"); // the whole story, for us, with this request's id
    return res.status(500).json({ error: "something went wrong on our side", requestId: req.id });
  }
  res.status(status).json({ error: err.message });
});

module.exports = app;
