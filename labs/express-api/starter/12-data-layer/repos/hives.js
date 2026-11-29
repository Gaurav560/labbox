// The hive data layer: every SQL statement about hives lives here, and nowhere else.
// Routes call these functions and never see SQL; tests and other routes can call them too.
const pool = require("../db");

const COLUMNS = `id, apiary_id AS "apiaryId", name, species, frames, status, honey_kg::float AS "honeyKg"`;

// An example to copy: one hive by its id, or null.
async function findById(id) {
  const { rows } = await pool.query(`SELECT ${COLUMNS} FROM hives WHERE id = $1`, [id]);
  return rows[0] ?? null;
}

// TODO (task repository): move the rest of the hive SQL here from routes/hives.js, as three more functions:
//   list(filters) gives the hives that match { status, species, apiaryId, name } (each optional), ordered by id;
//   create({ apiaryId, name, species, frames }) inserts a hive and gives back the new one (RETURNING ${COLUMNS});
//   remove(id) deletes one and gives back true, or false when there was no such hive.
//   Then make routes/hives.js call them (const hives = require("../repos/hives")), so it has no pool.query left.

module.exports = { findById };
