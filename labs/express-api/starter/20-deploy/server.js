// Starts Hivelog: run it with  node server.js  (stop it with Ctrl + C).
const config = require("./config");
const log = require("./log");
const pool = require("./db");
const app = require("./app");

// TODO (task graceful_shutdown): keep the server that app.listen gives back (const server = app.listen(...)), and on
//   SIGTERM and SIGINT shut down gracefully: log it, server.close(...) so no new connections are accepted and the
//   requests in progress can finish, then in close's callback await pool.end() and process.exit(0). Add a 10-second
//   timer (with .unref()) that exits with 1 if requests never finish.
app.listen(config.port, (error) => {
  if (error) throw error; // for example, another Hivelog is already using the port
  log.info({ port: config.port, env: config.env }, "Hivelog listening");
});
