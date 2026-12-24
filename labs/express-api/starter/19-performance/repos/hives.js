// The hive data layer: every SQL statement about hives lives here, and nowhere else.
// Routes call these functions and never see SQL; tests and other routes can call them too.
const pool = require("../db");

const COLUMNS = `id, apiary_id AS "apiaryId", name, species, frames, status, honey_kg::float AS "honeyKg"`;

async function list({ status, species, apiaryId, name } = {}) {
  const where = [];
  const values = [];
  const add = (condition, value) => {
    values.push(value);
    where.push(condition.replace("?", `$${values.length}`));
  };
  if (status) add("status = ?", status);
  if (species) add("species = ?", species);
  if (apiaryId) add("apiary_id = ?", apiaryId);
  if (name) add("name ILIKE ?", `${name}%`);
  const sql = `SELECT ${COLUMNS} FROM hives${where.length ? " WHERE " + where.join(" AND ") : ""} ORDER BY id`;
  const { rows } = await pool.query(sql, values);
  return rows;
}

async function findById(id) {
  const { rows } = await pool.query(`SELECT ${COLUMNS} FROM hives WHERE id = $1`, [id]);
  return rows[0] ?? null;
}

async function create({ apiaryId, name, species, frames }) {
  const { rows } = await pool.query(
    `INSERT INTO hives (apiary_id, name, species, frames) VALUES ($1, $2, $3, $4) RETURNING ${COLUMNS}`,
    [apiaryId, name, species, frames],
  );
  return rows[0];
}

// Changes the fields that were sent. The others are undefined, which pg sends as NULL, and coalesce keeps the old value.
async function update(id, { name, species, frames, status }) {
  const { rows } = await pool.query(
    `UPDATE hives SET name = coalesce($2, name), species = coalesce($3, species),
       frames = coalesce($4, frames), status = coalesce($5, status)
     WHERE id = $1 RETURNING ${COLUMNS}`,
    [id, name, species, frames, status],
  );
  return rows[0] ?? null;
}

async function remove(id) {
  const result = await pool.query("DELETE FROM hives WHERE id = $1", [id]);
  return result.rowCount > 0;
}

module.exports = { list, findById, create, update, remove };
