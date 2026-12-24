// The hive data layer: every SQL statement about hives lives here, and nowhere else.
// Routes call these functions and never see SQL; tests and other routes can call them too.
const pool = require("../db");

const COLUMNS = `id, apiary_id AS "apiaryId", name, species, frames, status, honey_kg::float AS "honeyKg"`;

// An example: one hive by its id, or null.
async function findById(id) {
  const { rows } = await pool.query(`SELECT ${COLUMNS} FROM hives WHERE id = $1`, [id]);
  return rows[0] ?? null;
}

// Another: changes a hive, and gives back the changed one, or null. A field that was not sent is undefined; pg sends it as
// NULL, and coalesce (the first value that is not NULL) keeps what the column has.
async function update(id, { name, species, frames, status }) {
  const { rows } = await pool.query(
    `UPDATE hives SET name = coalesce($2, name), species = coalesce($3, species),
       frames = coalesce($4, frames), status = coalesce($5, status)
     WHERE id = $1 RETURNING ${COLUMNS}`,
    [id, name, species, frames, status],
  );
  return rows[0] ?? null;
}

// TODO (task repository): move the rest of the hive SQL here from routes/hives.js, as three more functions:
//   list(filters) gives the hives that match { status, species, apiaryId, name } (each optional), ordered by id;
//   create({ apiaryId, name, species, frames }) inserts a hive and gives back the new one, with the same columns;
//   remove(id) deletes one and gives back true, or false when there was no such hive.
//   Then routes/hives.js calls these functions, and has no SQL of its own left.

module.exports = { findById, update };
