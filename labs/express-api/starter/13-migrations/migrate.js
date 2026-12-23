// Applies the SQL files in migrations/ that this database has not seen yet, in name order, each in its own
// transaction, and records each one in schema_migrations. Run it with  npm run migrate  (or node migrate.js).
const fs = require("node:fs");
const path = require("node:path");
const pool = require("./db");

const DIR = path.join(__dirname, "migrations");

// TODO (task first_migration): write the runner.
//   - It keeps a record in the table schema_migrations (name, applied_at), and makes that table when it is missing.
//   - It applies every .sql file in DIR that is not in the record yet, in the order of the names.
//   - Each file and the record of its name go into one transaction: both or neither.
//   - A file that fails is undone, and stops the runner with an error that starts with the file's name.
//   - It gives back the names it applied this time, as an array.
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
