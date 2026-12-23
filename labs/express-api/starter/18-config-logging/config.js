// All of Hivelog's settings, read from environment variables once.
// TODO (task config_env): check the settings with a zod schema of process.env when this file is loaded. NODE_ENV:
//   development, production or test (default development). PORT: a whole number from 1 to 65535 (default 3000).
//   LOG_LEVEL: debug, info, warn or error (default info). HIVELOG_SECRET: at least 32 characters; it may be missing, but
//   not when NODE_ENV is production. A wrong setting stops Hivelog with an error that begins with
//   "Hivelog's settings are wrong:" and lists every problem as "NAME: what is wrong".
module.exports = {
  env: process.env.NODE_ENV || "development",
  port: process.env.PORT || 3000,
  logLevel: process.env.LOG_LEVEL || "info",
  secret: process.env.HIVELOG_SECRET || "dev-only-secret-change-me-dev-only",
};
