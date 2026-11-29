// Starts Hivelog: run it with  node server.js  (stop it with Ctrl + C).
const config = require("./config");
const log = require("./log");
const app = require("./app");

app.listen(config.port, (error) => {
  if (error) throw error; // for example, another Hivelog is already using the port
  log.info({ port: config.port, env: config.env }, "Hivelog listening");
});
