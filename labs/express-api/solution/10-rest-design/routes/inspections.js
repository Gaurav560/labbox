// Every route under /inspections.
const express = require("express");
const { z } = require("zod");
const { inspections } = require("../data");
const { details } = require("../schemas");

const router = express.Router();

const Page = z.object({
  page: z.coerce.number().int().min(1).default(1),
  perPage: z.coerce.number().int().min(1).max(50).default(10),
});

router.get("/", (req, res) => {
  const parsed = Page.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid query", details: details(parsed.error) });
  }
  const { page, perPage } = parsed.data;
  const newestFirst = [...inspections].sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id);
  const start = (page - 1) * perPage;
  res.json({
    items: newestFirst.slice(start, start + perPage),
    page,
    perPage,
    total: inspections.length,
    pages: Math.ceil(inspections.length / perPage),
  });
});

module.exports = router;
