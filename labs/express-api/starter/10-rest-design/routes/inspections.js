// Every route under /inspections.
const express = require("express");
const { z } = require("zod");
const { inspections } = require("../data");
const { details } = require("../schemas");

const router = express.Router();

// TODO (task paginate): GET /inspections answers one page of inspections, newest first (by date, then by id):
//   {"items":[...],"page":2,"perPage":5,"total":24,"pages":5}. ?page= (from 1, default 1) and ?perPage= (1 to 50,
//   default 10) are checked with a zod schema; a bad value is a 400 like chapter 8's.
router.get("/", (req, res) => {
  res.json(inspections);
});

module.exports = router;
