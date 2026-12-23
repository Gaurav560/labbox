// GET /reports/season?year=2026: the cooperative's season at a glance, one line per apiary.
const express = require("express");
const { z } = require("zod");
const pool = require("../db");
const { details } = require("../schemas");
const { requireAuth } = require("../auth/middleware");

const router = express.Router();

// TODO (task season_report): GET /season: the season of one year, one line per apiary, for signed-in keepers only. The
//   rules are in the lesson. An apiary that gave no honey that year must not disappear from the report.

module.exports = router;
