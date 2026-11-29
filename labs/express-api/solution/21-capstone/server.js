// Starts Hivelog: run it with  node server.js  (stop it with Ctrl + C).
// On SIGTERM (what servers, Docker and Kubernetes send to stop a program) or Ctrl + C (SIGINT), it shuts down
// gracefully: no new connections, the requests already in progress finish, then the database pool closes.
const config = require("./config");
const log = require("./log");
const pool = require("./db");
const app = require("./app");

const server = app.listen(config.port, (error) => {
  if (error) throw error; // for example, another Hivelog is already using the port
  log.info({ port: config.port, env: config.env }, "Hivelog listening");
});

let stopping = false;
function shutdown(signal) {
  if (stopping) return;
  stopping = true;
  log.info({ signal }, "shutting down: finishing the requests in progress");
  server.close(async () => {
    await pool.end();
    log.info("stopped cleanly");
    process.exit(0);
  });
  // A request that never ends must not keep Hivelog half-alive for ever.
  setTimeout(() => {
    log.error("requests still running after 10 s: stopping anyway");
    process.exit(1);
  }, 10_000).unref();
}

process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
