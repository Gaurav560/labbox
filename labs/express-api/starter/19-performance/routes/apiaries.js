// Every route under /apiaries, reading and writing Postgres.
const express = require("express");
const pool = require("../db");
const { ApiaryInput, details, idFrom } = require("../schemas");
const { requireAuth } = require("../auth/middleware");

const router = express.Router();

// TODO (task etag): apiaries change a few times a year, and clients ask for this list all day long. Tell them that
//   they may keep a good answer for 60 seconds.
router.get("/", async (req, res) => {
  const { rows } = await pool.query("SELECT id, name, village FROM apiaries ORDER BY id");
  res.json(rows);
});

// Reading is open to everyone; adding an apiary needs a signed-in keeper.
router.post("/", requireAuth, async (req, res) => {
  const parsed = ApiaryInput.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid apiary", details: details(parsed.error) });
  }
  const { name, village } = parsed.data;
  const taken = await pool.query("SELECT 1 FROM apiaries WHERE lower(name) = lower($1)", [name]);
  if (taken.rowCount > 0) {
    return res.status(409).json({ error: `an apiary called ${name} already exists` });
  }
  // Whoever adds an apiary looks after it: requireAuth has put the caller into req.keeper.
  const { rows } = await pool.query(
    "INSERT INTO apiaries (name, village, keeper_id) VALUES ($1, $2, $3) RETURNING id, name, village",
    [name, village, req.keeper?.id],
  );
  res.status(201).location(`/apiaries/${rows[0].id}`).json(rows[0]);
});

router.get("/:id", async (req, res) => {
  const { rows } = await pool.query("SELECT id, name, village FROM apiaries WHERE id = $1", [idFrom(req.params.id)]);
  if (rows.length === 0) {
    return res.status(404).json({ error: "apiary not found" });
  }
  res.json(rows[0]);
});

router.get("/:id/hives", async (req, res) => {
  const id = idFrom(req.params.id);
  const apiary = await pool.query("SELECT 1 FROM apiaries WHERE id = $1", [id]);
  if (apiary.rowCount === 0) {
    return res.status(404).json({ error: "apiary not found" });
  }
  const { rows } = await pool.query(
    `SELECT id, apiary_id AS "apiaryId", name, species, frames, status FROM hives WHERE apiary_id = $1 ORDER BY id`,
    [id],
  );
  res.json(rows);
});

module.exports = router;
