// Applies the SQL files in migrations/ that this database has not seen yet, in name order, each in its own
// transaction, and records each one in schema_migrations. Run it with  npm run migrate  (or node migrate.js).
const fs = require("node:fs");
const path = require("node:path");
const pool = require("./db");

const DIR = path.join(__dirname, "migrations");

async function migrate() {
  await pool.query(`CREATE TABLE IF NOT EXISTS schema_migrations (
    name       text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
  )`);
  const { rows } = await pool.query("SELECT name FROM schema_migrations");
  const done = new Set(rows.map((r) => r.name));
  const files = fs.readdirSync(DIR).filter((f) => f.endsWith(".sql")).sort();

  const applied = [];
  for (const file of files) {
    if (done.has(file)) continue;
    const client = await pool.connect();
    try {
      await client.query("BEGIN");
      await client.query(fs.readFileSync(path.join(DIR, file), "utf8"));
      await client.query("INSERT INTO schema_migrations (name) VALUES ($1)", [file]);
      await client.query("COMMIT");
      applied.push(file);
    } catch (err) {
      await client.query("ROLLBACK");
      throw new Error(`${file} failed: ${err.message}`);
    } finally {
      client.release();
    }
  }
  return applied;
}

module.exports = migrate;

// Run directly (npm run migrate): apply, report, and close the pool so the program can end.
if (require.main === module) {
  migrate()
    .then((applied) => console.log(applied.length ? `applied: ${applied.join(", ")}` : "nothing to apply"))
    .catch((err) => {
      console.error(err.message);
      process.exitCode = 1;
    })
    .finally(() => pool.end());
}
