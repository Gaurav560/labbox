// Starts Hivelog: run it with  node server.js  (stop it with Ctrl + C).
const config = require("./config");
const log = require("./log");
const pool = require("./db");
const app = require("./app");

// TODO (task graceful_shutdown): a platform stops Hivelog with SIGTERM, and you stop it with Ctrl + C (SIGINT). Both cut
//   every request in progress. Let Hivelog stop politely instead: finish them first, then end.
app.listen(config.port, (error) => {
  if (error) throw error; // for example, another Hivelog is already using the port
  log.info({ port: config.port, env: config.env }, "Hivelog listening");
});
