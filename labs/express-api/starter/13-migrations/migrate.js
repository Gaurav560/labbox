// Applies the SQL files in migrations/ that this database has not seen yet, in name order, each in its own
// transaction, and records each one in schema_migrations. Run it with  npm run migrate  (or node migrate.js).
const fs = require("node:fs");
const path = require("node:path");
const pool = require("./db");

const DIR = path.join(__dirname, "migrations");

// TODO (task first_migration): write the runner.
//   1. CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())
//   2. Read the names already applied (SELECT name FROM schema_migrations) into a Set.
//   3. List the .sql files in DIR, sorted by name (fs.readdirSync(DIR)).
//   4. For each file not in the Set: on one connection, BEGIN, run the file's SQL, INSERT its name into
//      schema_migrations, COMMIT; ROLLBACK and throw if it fails; release in finally.
//   5. Give back the names applied this time, as an array.
async function migrate() {
  return [];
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
