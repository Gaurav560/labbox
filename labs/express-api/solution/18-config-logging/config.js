// All of Hivelog's settings, read from environment variables once, checked, and given defaults.
// A wrong or missing setting stops Hivelog at start-up with a clear message, not hours later in some request.
const { z } = require("zod");

const Config = z
  .object({
    NODE_ENV: z.enum(["development", "production", "test"]).default("development"),
    PORT: z.coerce.number().int().min(1).max(65535).default(3000),
    LOG_LEVEL: z.enum(["debug", "info", "warn", "error"]).default("info"),
    HIVELOG_SECRET: z.string().min(32).optional(),
  })
  .refine((c) => c.NODE_ENV !== "production" || c.HIVELOG_SECRET, {
    message: "HIVELOG_SECRET is required in production (at least 32 characters)",
    path: ["HIVELOG_SECRET"],
  });

const parsed = Config.safeParse(process.env);
if (!parsed.success) {
  const problems = parsed.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ");
  throw new Error(`Hivelog's settings are wrong: ${problems}`);
}

const env = parsed.data;
module.exports = {
  env: env.NODE_ENV,
  port: env.PORT,
  logLevel: env.LOG_LEVEL,
  secret: env.HIVELOG_SECRET ?? "dev-only-secret-change-me-dev-only",
};
