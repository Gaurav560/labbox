// Every route under /hives, reading and writing Postgres.
const express = require("express");
const pool = require("../db");
const { HiveInput, HiveUpdate, HivePatch, HiveQuery, details, idFrom } = require("../schemas");

const router = express.Router();

// The columns a client sees, with the database's snake_case names turned into the API's camelCase.
const HIVE = `SELECT id, apiary_id AS "apiaryId", name, species, frames, status FROM hives`;

router.get("/", async (req, res) => {
  const parsed = HiveQuery.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid query", details: details(parsed.error) });
  }
  const { status, species, apiaryId, name } = parsed.data;
  // Build the WHERE clause from the filters that were sent. Values never go into the SQL text:
  // each one gets a placeholder ($1, $2, ...) and travels separately, in values.
  const where = [];
  const values = [];
  if (status) {
    values.push(status);
    where.push(`status = $${values.length}`);
  }
  if (species) {
    values.push(species);
    where.push(`species = $${values.length}`);
  }
  if (apiaryId) {
    values.push(apiaryId);
    where.push(`apiary_id = $${values.length}`);
  }
  // TODO (task no_injection): this filter glues the name the client sent into the SQL text. Make it safe, like the
  //   three filters above it. ?name=mr must still find every hive whose name starts with MR.
  if (name) {
    where.push(`name ILIKE '${name}%'`);
  }
  const sql = `${HIVE}${where.length ? " WHERE " + where.join(" AND ") : ""} ORDER BY id`;
  const { rows } = await pool.query(sql, values);
  res.json(rows);
});

// TODO (task pool_query): GET /hives/:id reads one hive from Postgres and sends it with the columns of HIVE (line 9).
//   A hive that is not there, and an id that is not a number (idFrom in schemas.js can tell), get 404 with
//   {"error":"hive not found"}.

router.post("/", async (req, res) => {
  const parsed = HiveInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid hive", details: details(parsed.error) });
  }
  const { name, apiaryId, species, frames } = parsed.data;
  try {
    const { rows } = await pool.query(
      `INSERT INTO hives (apiary_id, name, species, frames) VALUES ($1, $2, $3, $4)
       RETURNING id, apiary_id AS "apiaryId", name, species, frames, status`,
      [apiaryId, name, species, frames],
    );
    res.status(201).location(`/hives/${rows[0].id}`).json(rows[0]);
  } catch (err) {
    if (err.code === "23503") {
      return res.status(400).json({ error: "invalid hive", details: [{ path: "apiaryId", message: `there is no apiary ${apiaryId}` }] });
    }
    if (err.code === "23505") {
      return res.status(409).json({ error: `a hive called ${name} already exists` });
    }
    throw err;
  }
});

// Changing a hive: PUT sends all four fields, PATCH only the ones that change.
async function change(schema, req, res) {
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid hive", details: details(parsed.error) });
  }
  const { name, species, frames, status } = parsed.data;
  try {
    // A field that a PATCH left out is undefined here, and pg sends undefined as NULL. coalesce gives the first of its
    // values that is not NULL, so the column then keeps what it has.
    const { rows } = await pool.query(
      `UPDATE hives SET name = coalesce($2, name), species = coalesce($3, species),
         frames = coalesce($4, frames), status = coalesce($5, status)
       WHERE id = $1
       RETURNING id, apiary_id AS "apiaryId", name, species, frames, status`,
      [idFrom(req.params.id), name, species, frames, status],
    );
    if (rows.length === 0) {
      return res.status(404).json({ error: "hive not found" });
    }
    res.json(rows[0]);
  } catch (err) {
    if (err.code === "23505") {
      return res.status(409).json({ error: `a hive called ${name} already exists` });
    }
    throw err;
  }
}

router.put("/:id", (req, res) => change(HiveUpdate, req, res));
router.patch("/:id", (req, res) => change(HivePatch, req, res));

router.delete("/:id", async (req, res) => {
  const id = idFrom(req.params.id);
  const result = id ? await pool.query("DELETE FROM hives WHERE id = $1", [id]) : { rowCount: 0 };
  if (result.rowCount === 0) {
    return res.status(404).json({ error: "hive not found" });
  }
  res.status(204).end();
});

module.exports = router;
