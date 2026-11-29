// All of Hivelog's settings, read from environment variables once.
// TODO (task config_env): check the settings with a zod schema of process.env, and stop with a clear error when one is
//   wrong: NODE_ENV one of development, production, test (default development); PORT a whole number from 1 to 65535
//   (coerced, default 3000); LOG_LEVEL one of debug, info, warn, error (default info); HIVELOG_SECRET at least 32
//   characters, optional, but required when NODE_ENV is production (.refine). On failure:
//   throw new Error(`Hivelog's settings are wrong: ...`) listing each problem as "PATH: message".
module.exports = {
  env: process.env.NODE_ENV || "development",
  port: process.env.PORT || 3000,
  logLevel: process.env.LOG_LEVEL || "info",
  secret: process.env.HIVELOG_SECRET || "dev-only-secret-change-me-dev-only",
};
