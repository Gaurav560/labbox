// Shared by every test file. Require it FIRST, before app.js: it points the pool at a database of the tests' own,
// hivelog_test, and fills it with the same records every time, so tests never touch your data and always start alike.
process.env.PGDATABASE = process.env.PGDATABASE_TEST || "hivelog_test";

const fs = require("node:fs");
const path = require("node:path");
const { before, after } = require("node:test");
const { Client } = require("pg");

before(async () => {
  const admin = new Client({ database: "postgres" });
  await admin.connect();
  const exists = await admin.query("SELECT 1 FROM pg_database WHERE datname = $1", [process.env.PGDATABASE]);
  if (exists.rowCount === 0) await admin.query(`CREATE DATABASE ${process.env.PGDATABASE}`);
  await admin.end();
  const db = new Client();
  await db.connect();
  await db.query(fs.readFileSync(path.join(__dirname, "data.sql"), "utf8"));
  await db.end();
});

// Close the app's pool when a file's tests end; its open connections would otherwise keep the process waiting.
after(() => require("../db").end());

// An Authorization header for a keeper (sub 2, Ravi) or an admin (sub 1, Asha), signed like a real login.
function authAs(role) {
  const { sign } = require("../auth/tokens");
  const sub = role === "admin" ? 1 : 2;
  return { Authorization: `Bearer ${sign({ sub, role })}` };
}

module.exports = { authAs };
