// POST /harvests records honey taken from a hive. Two changes that must happen together:
// a new row in harvests, and the hive's season total in hives.honey_kg.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { details } = require("../schemas");

const router = express.Router();

const HarvestInput = z.object({
  hiveId: z.number().int().positive(),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "a date like 2026-11-28"),
  kg: z.number().positive().max(30),
});

router.post("/", async (req, res) => {
  const parsed = HarvestInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid harvest", details: details(parsed.error) });
  }
  const { hiveId, date, kg } = parsed.data;
  // TODO (task harvest_tx): these two statements must succeed or fail together. Right now, when the INSERT fails
  //   (try the date 2026-02-30), the UPDATE has already added the honey to the hive. Run both on one connection
  //   (const client = await pool.connect()) inside BEGIN ... COMMIT, ROLLBACK when anything fails, and release the
  //   connection in finally. An impossible date (error code 22008) answers 400 {"error":"invalid harvest", ...}.
  const hive = await pool.query("UPDATE hives SET honey_kg = honey_kg + $1 WHERE id = $2", [kg, hiveId]);
  if (hive.rowCount === 0) {
    return res.status(404).json({ error: "hive not found" });
  }
  const { rows } = await pool.query(
    `INSERT INTO harvests (hive_id, harvested_on, kg) VALUES ($1, $2, $3)
     RETURNING id, hive_id AS "hiveId", harvested_on::text AS date, kg::float`,
    [hiveId, date, kg],
  );
  res.status(201).json(rows[0]);
});

module.exports = router;
