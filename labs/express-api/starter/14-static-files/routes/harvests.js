// POST /harvests records honey taken from a hive. Two changes that must happen together:
// a new row in harvests, and the hive's season total in hives.honey_kg.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { MAX_ID, details } = require("../schemas");

const router = express.Router();

const HarvestInput = z.object({
  hiveId: z.number().int().positive().max(MAX_ID),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "a date like 2026-11-28"),
  kg: z.number().positive().max(30),
});

router.post("/", async (req, res) => {
  const parsed = HarvestInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid harvest", details: details(parsed.error) });
  }
  const { hiveId, date, kg } = parsed.data;
  const client = await pool.connect(); // one connection for the whole transaction
  try {
    await client.query("BEGIN");
    const hive = await client.query("UPDATE hives SET honey_kg = honey_kg + $1 WHERE id = $2", [kg, hiveId]);
    if (hive.rowCount === 0) {
      await client.query("ROLLBACK");
      return res.status(404).json({ error: "hive not found" });
    }
    const { rows } = await client.query(
      `INSERT INTO harvests (hive_id, harvested_on, kg) VALUES ($1, $2, $3)
       RETURNING id, hive_id AS "hiveId", harvested_on::text AS date, kg::float`,
      [hiveId, date, kg],
    );
    await client.query("COMMIT");
    res.status(201).json(rows[0]);
  } catch (err) {
    await client.query("ROLLBACK");
    if (err.code === "22008") {
      return res.status(400).json({ error: "invalid harvest", details: [{ path: "date", message: `${date} is not a real date` }] });
    }
    throw err;
  } finally {
    client.release(); // always give the connection back to the pool
  }
});

// TODO (task csv_export): GET /harvests/export.csv sends every harvest as a CSV file for a spreadsheet: the line
//   id,hive,apiary,date,kg, then one line per harvest, the oldest first, with the names of the hive and its apiary.
//   A value with a comma, a double quote or a line break in it is quoted by the rules of RFC 4180. The browser saves
//   the answer as harvests.csv.

module.exports = router;
