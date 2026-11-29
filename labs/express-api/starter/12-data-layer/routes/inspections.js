// Every route under /inspections: one page at a time, newest first, straight from Postgres.
const express = require("express");
const pool = require("../db");
const { Page, details } = require("../schemas");

const router = express.Router();

router.get("/", async (req, res) => {
  const parsed = Page.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid query", details: details(parsed.error) });
  }
  const { page, perPage } = parsed.data;
  const { rows } = await pool.query(
    `SELECT id, hive_id AS "hiveId", inspected_on::text AS date, brood_frames AS "broodFrames", queen_seen AS "queenSeen"
     FROM inspections ORDER BY inspected_on DESC, id DESC LIMIT $1 OFFSET $2`,
    [perPage, (page - 1) * perPage],
  );
  const count = await pool.query("SELECT count(*)::int AS total FROM inspections");
  const { total } = count.rows[0];
  res.json({ items: rows, page, perPage, total, pages: Math.ceil(total / perPage) });
});

module.exports = router;
