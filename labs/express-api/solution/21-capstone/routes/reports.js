// GET /reports/season?year=2026: the cooperative's season at a glance, one line per apiary.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { details } = require("../schemas");
const { requireAuth } = require("../auth/middleware");

const router = express.Router();

const SeasonQuery = z.object({
  year: z.coerce.number({ error: "a year such as 2026" }).int().min(2000).max(2100),
});

// Every apiary appears, even one with no harvest that year: the year filter sits in the LEFT JOIN's ON, not in a WHERE.
// count(DISTINCT h.id): joining harvests repeats a hive once per harvest, so a plain count would count it again.
const SEASON = `
  SELECT a.name AS apiary, a.village,
         count(DISTINCT h.id)::int        AS hives,
         count(hv.id)::int                AS harvests,
         coalesce(sum(hv.kg), 0)::float8  AS kg
  FROM apiaries a
  LEFT JOIN hives h ON h.apiary_id = a.id
  LEFT JOIN harvests hv ON hv.hive_id = h.id
                       AND hv.harvested_on >= make_date($1, 1, 1)
                       AND hv.harvested_on <  make_date($1 + 1, 1, 1)
  GROUP BY a.id
  ORDER BY kg DESC, a.name`;

router.get("/season", requireAuth, async (req, res) => {
  const parsed = SeasonQuery.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid query", details: details(parsed.error) });
  }
  const { year } = parsed.data;
  const { rows } = await pool.query(SEASON, [year]);
  const totalKg = Math.round(rows.reduce((sum, r) => sum + r.kg, 0) * 100) / 100;
  res.json({ year, apiaries: rows, totalKg });
});

module.exports = router;
