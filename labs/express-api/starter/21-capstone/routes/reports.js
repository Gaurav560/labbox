// GET /reports/season?year=2026: the cooperative's season at a glance, one line per apiary.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { details } = require("../schemas");
const { requireAuth } = require("../auth/middleware");

const router = express.Router();

// TODO (task season_report): GET /season, for signed-in keepers only (requireAuth).
//   1. Check req.query with a zod schema: year is a whole number from 2000 to 2100 (coerced, it arrives as text);
//      answer 400 {"error":"invalid query","details":[...]} otherwise, like GET /hives does.
//   2. One SQL query, one row per apiary, EVERY apiary even with no harvest that year:
//      apiary (its name), village, hives (how many it has), harvests (how many that year), kg (their total, 0 if none),
//      the most kg first, then by name.
//   3. Answer {"year":2026,"apiaries":[...],"totalKg":53.5}, with numbers as numbers.

module.exports = router;
