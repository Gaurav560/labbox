// POST /harvests records honey taken from a hive. Two changes that must happen together:
// a new row in harvests, and the hive's season total in hives.honey_kg.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { MAX_ID, details } = require("../schemas");
const { requireAuth } = require("../auth/middleware");
const { ownHive } = require("../auth/ownership");

const router = express.Router();

const HarvestInput = z.object({
  hiveId: z.number().int().positive().max(MAX_ID),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "a date like 2026-11-28"),
  kg: z.number().positive().max(30),
});

router.post("/", requireAuth, ownHive((req) => req.body?.hiveId), async (req, res) => {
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

// A CSV value: quoted when it holds a comma, a quote or a line break, with any quote doubled (RFC 4180).
function csvValue(value) {
  const text = String(value);
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

// GET /harvests/export.csv: every harvest of the season as a spreadsheet file, oldest first.
router.get("/export.csv", async (req, res) => {
  const { rows } = await pool.query(
    `SELECT h.id, hv.name AS hive, a.name AS apiary, h.harvested_on::text AS date, h.kg::float AS kg
     FROM harvests h JOIN hives hv ON hv.id = h.hive_id JOIN apiaries a ON a.id = hv.apiary_id
     ORDER BY h.harvested_on, h.id`,
  );
  const lines = ["id,hive,apiary,date,kg", ...rows.map((r) => [r.id, r.hive, r.apiary, r.date, r.kg].map(csvValue).join(","))];
  res.type("text/csv").attachment("harvests.csv").send(lines.join("\r\n") + "\r\n");
});

module.exports = router;
